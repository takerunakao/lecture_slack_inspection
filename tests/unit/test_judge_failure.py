"""判定できなかった投稿の扱い（ISS-01、最終課題の Issue #4）の単体テスト。

方針: 判定の失敗は「違反なし」と混ぜない。エラーのログ・メトリクスに残し、管理者チャンネルに
「判定できなかった投稿」として知らせる。Notion への記録と状態の変更はしない（人が目で確かめる）。
"""
import json
from unittest.mock import MagicMock

from app_batch import handler as batch_handler
from app_inspect.services.inspection_flow import handle_edited_message, handle_new_message
from app_inspect.services.models import InspectEvent, ModerationResult, normalize_result
from app_inspect.services.moderation import run_moderation
from app_inspect.services.violation_detector import ViolationDetector
from common.bedrock_chat import BedrockChatClient
from common.observability import build_context


def _failed_result() -> ModerationResult:
    return normalize_result({"is_violation": False, "rationale": "LLM判定エラー: throttled", "judge_failed": True})


def _event(kind="new_message") -> InspectEvent:
    return InspectEvent(kind=kind, team_id="T1", channel_id="C1", user_id="U1", message_ts="1700000000.0001",
                        text="判定できなかった投稿の本文", previous_text="前の本文")


def _deps():
    cfg = MagicMock()
    cfg.alert_private_channel_id = "C_ADMIN"
    cfg.min_severity_to_alert = "medium"
    slack = MagicMock()
    slack.chat_getPermalink.return_value = {"permalink": "https://slack.example/p1"}
    return build_context({}, None, "app_inspect"), cfg, slack, MagicMock()


# 既定では judge_failed は False（これまでの結果の形と互換）
def test_normalize_result_defaults_to_not_failed():
    assert normalize_result({"is_violation": True}).judge_failed is False


# 新しい投稿: 管理者チャンネルに「判定できなかった投稿」を知らせる。違反としては記録しない
def test_new_message_judge_failure_notifies_admin_and_records_nothing():
    ctx, cfg, slack, notion = _deps()

    resp = handle_new_message(context=ctx, cfg=cfg, inspect_event=_event(), slack_client=slack, notion=notion,
                              moderate_text=lambda _t: _failed_result())

    assert resp == {"statusCode": 200, "body": "judge_failed"}
    slack.chat_postMessage.assert_called_once()
    kw = slack.chat_postMessage.call_args.kwargs
    assert kw["channel"] == "C_ADMIN"
    assert "判定できなかった投稿" in kw["text"]
    assert "目で確認してください" in kw["text"]
    assert "https://slack.example/p1" in kw["text"]
    assert "判定できなかった投稿の本文" in kw["text"]
    assert "blocks" not in kw  # 違反の通知（警告のボタン付き）とは別の文面
    notion.create_violation_log.assert_not_called()


# 編集された投稿: 対応中の違反があっても、状態を動かさない（「違反なし」と読むと、編集で解消済みにしてしまう）
def test_edited_message_judge_failure_does_not_close_active_violation():
    ctx, cfg, slack, notion = _deps()
    notion.find_violation_by_message_ts.return_value = {
        "id": "page-1", "properties": {"対応ステータス": {"select": {"name": "警告済み"}}}}

    resp = handle_edited_message(context=ctx, cfg=cfg, inspect_event=_event("edited_message"), slack_client=slack,
                                 notion=notion, moderate_text=lambda _t: _failed_result())

    assert resp["body"] == "judge_failed"
    notion.mark_closed_by_edit.assert_not_called()
    notion.find_violation_by_message_ts.assert_not_called()
    assert "判定できなかった編集された投稿" in slack.chat_postMessage.call_args.kwargs["text"]


# 通知そのものが失敗しても、例外を外に出さない（ログとメトリクスには残っている）
def test_judge_failure_alert_error_is_swallowed():
    ctx, cfg, slack, notion = _deps()
    slack.chat_getPermalink.side_effect = RuntimeError("slack down")
    slack.chat_postMessage.side_effect = RuntimeError("slack down")

    resp = handle_new_message(context=ctx, cfg=cfg, inspect_event=_event(), slack_client=slack, notion=notion,
                              moderate_text=lambda _t: _failed_result())

    assert resp == {"statusCode": 200, "body": "judge_failed"}


# 判定できた「違反なし」は、これまでどおり何も通知しない
def test_safe_result_is_not_notified():
    ctx, cfg, slack, notion = _deps()
    safe = normalize_result({"is_violation": False, "rationale": "雑談"})

    resp = handle_new_message(context=ctx, cfg=cfg, inspect_event=_event(), slack_client=slack, notion=notion,
                              moderate_text=lambda _t: safe)

    assert resp["body"] == "ok"
    slack.chat_postMessage.assert_not_called()


# Bedrock: スキーマに合わない出力が続いたら、failed=True が run_moderation まで伝わる
def test_bedrock_schema_failure_reaches_moderation_result(tmp_path, monkeypatch):
    monkeypatch.setenv("DETECTION_MODE", "bedrock")
    runtime = MagicMock()
    runtime.converse.return_value = {
        "output": {"message": {"role": "assistant", "content": [
            {"toolUse": {"toolUseId": "t", "name": "warn_decision_cands", "input": {"decision": "unknown"}}}]}},
        "stopReason": "tool_use", "usage": {"inputTokens": 1, "outputTokens": 1},
    }

    result = run_moderation(BedrockChatClient(bedrock_runtime=runtime), "us.amazon.nova-lite-v1:0", "あいまいな投稿")

    assert result.judge_failed is True
    assert result.is_violation is False
    assert runtime.converse.call_count == 3  # 最初の 1 回 ＋ やり直し 2 回


# Bedrock: 2 段目（条文の選択）だけの失敗は、違反の判定を保つ（判定の失敗にしない）
def test_bedrock_stage2_failure_keeps_violation(tmp_path):
    articles = {"articles": [{"id": "11-v", "article": "第11条(v)", "content": "勧誘", "category": "勧誘行為"}]}
    path = tmp_path / "articles.json"
    path.write_text(json.dumps(articles, ensure_ascii=False), encoding="utf-8")
    runtime = MagicMock()
    runtime.converse.side_effect = [
        {"output": {"message": {"role": "assistant", "content": [{"toolUse": {
            "toolUseId": "t", "name": "warn_decision_cands",
            "input": {"decision": "warn", "candidates": ["11-v"], "reason": "勧誘"}}}]}},
         "stopReason": "tool_use", "usage": {"inputTokens": 1, "outputTokens": 1}},
        RuntimeError("ThrottlingException"),
    ]
    det = ViolationDetector(openai_client=BedrockChatClient(bedrock_runtime=runtime),
                            judge_model="us.amazon.nova-lite-v1:0", articles_path=str(path), detection_mode="bedrock")

    result = det.detect("絶対もうかります")

    assert result.is_violation is True
    assert result.failed is False
    assert result.article_id == "11-v"


# Bedrock のクライアントの既定値は、Lambda の上限（30 秒）に収まる長さにする
def test_bedrock_client_defaults_fit_lambda_timeout(mocker):
    boto3_client = mocker.patch("boto3.client")

    BedrockChatClient(region_name="us-east-1")

    cfg = boto3_client.call_args.kwargs["config"]
    assert cfg.read_timeout == 10
    assert cfg.connect_timeout == 5
    assert cfg.retries["max_attempts"] == 3
    # 最悪でも 1 段あたり (10 + 5) 秒 × 3 回は超えうるので、Lambda が先に切れる場合がある（その扱いは ISS-02 の範囲）


# 過去ログの一括判定（app_batch）: 判定できなかった投稿は数えて返す。違反なしとして黙って飛ばさない
def test_batch_counts_judge_failures(mocker):
    cfg = MagicMock()
    cfg.use_mock_openai = False
    cfg.max_messages_per_invoke = 10
    cfg.sleep_ms = 0
    mocker.patch.object(batch_handler, "run_moderation", return_value=_failed_result())

    assert batch_handler._moderate(cfg, MagicMock(), "本文").judge_failed is True
