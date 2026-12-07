"""common.bedrock_chat の単体テスト。Bedrock は呼ばず、converse の応答を差し替える"""
import json
from unittest.mock import MagicMock

import pytest

from app_inspect.services.violation_detector import ViolationDetector
from common.bedrock_chat import BedrockChatClient, BedrockSchemaError

MODEL = "us.amazon.nova-micro-v1:0"

DECISION_FORMAT = {
    "type": "json_schema",
    "json_schema": {
        "name": "warn_decision_cands",
        "strict": True,
        "schema": {
            "type": "object",
            "properties": {
                "decision": {"type": "string", "enum": ["warn", "safe"]},
                "candidates": {"type": "array", "items": {"type": "string", "enum": ["11-v", "11-xvi"]}},
                "reason": {"type": "string"},
            },
            "required": ["decision", "candidates", "reason"],
            "additionalProperties": False,
        },
    },
}


def _tool_response(tool_input, name="warn_decision_cands", in_tokens=100, out_tokens=20, stop="tool_use"):
    return {
        "output": {"message": {"role": "assistant", "content": [
            {"toolUse": {"toolUseId": "t1", "name": name, "input": tool_input}}
        ]}},
        "stopReason": stop,
        "usage": {"inputTokens": in_tokens, "outputTokens": out_tokens, "totalTokens": in_tokens + out_tokens},
    }


def _text_response(text, in_tokens=100, out_tokens=20, stop="end_turn"):
    return {
        "output": {"message": {"role": "assistant", "content": [{"text": text}]}},
        "stopReason": stop,
        "usage": {"inputTokens": in_tokens, "outputTokens": out_tokens, "totalTokens": in_tokens + out_tokens},
    }


def _client(*responses, **kw):
    runtime = MagicMock()
    runtime.converse.side_effect = list(responses)
    return BedrockChatClient(bedrock_runtime=runtime, **kw), runtime


def _create(client, response_format=DECISION_FORMAT, messages=None):
    return client.chat.completions.create(
        model=MODEL,
        messages=messages or [{"role": "user", "content": "判定して"}],
        response_format=response_format,
    )


# スキーマ付き: ツールの呼び出しを強制し、ツールの入力を JSON の文字列で返す
def test_json_schema_is_sent_as_forced_tool_and_result_is_json_string():
    answer = {"decision": "warn", "candidates": ["11-v"], "reason": "勧誘"}
    client, runtime = _client(_tool_response(answer))

    resp = _create(client)

    assert json.loads(resp.choices[0].message.content) == answer
    assert (resp.usage.prompt_tokens, resp.usage.completion_tokens) == (100, 20)
    assert resp.usage.prompt_tokens_details.cached_tokens == 0
    assert resp.attempts == 1

    req = runtime.converse.call_args.kwargs
    assert req["modelId"] == MODEL
    assert req["messages"] == [{"role": "user", "content": [{"text": "判定して"}]}]
    assert req["inferenceConfig"]["temperature"] == 0.0
    assert req["toolConfig"]["toolChoice"] == {"tool": {"name": "warn_decision_cands"}}
    spec = req["toolConfig"]["tools"][0]["toolSpec"]
    assert spec["name"] == "warn_decision_cands"
    # Nova が受け付ける最上位のキーだけを送る（enum は properties の中に残る）
    assert set(spec["inputSchema"]["json"]) == {"type", "properties", "required"}
    assert spec["inputSchema"]["json"]["properties"]["decision"]["enum"] == ["warn", "safe"]


# スキーマに合わない出力（enum の外・必須の欠落・余分なキー）は、やり直す。トークン数は合算する
@pytest.mark.parametrize(
    "bad",
    [
        {"decision": "maybe", "candidates": [], "reason": ""},
        {"decision": "warn", "candidates": ["99-zz"], "reason": ""},
        {"decision": "warn", "reason": ""},
        {"decision": "warn", "candidates": [], "reason": "", "extra": 1},
        {"decision": "warn", "candidates": "11-v", "reason": ""},
    ],
)
def test_schema_violation_is_retried(bad):
    good = {"decision": "safe", "candidates": [], "reason": "問題なし"}
    client, runtime = _client(_tool_response(bad), _tool_response(good))

    resp = _create(client)

    assert json.loads(resp.choices[0].message.content) == good
    assert runtime.converse.call_count == 2
    assert resp.attempts == 2
    assert (resp.usage.prompt_tokens, resp.usage.completion_tokens) == (200, 40)


# やり直しても合わなければ例外。「違反なし」に見える値は返さない
def test_schema_violation_after_retries_raises():
    bad = {"decision": "maybe", "candidates": [], "reason": ""}
    client, runtime = _client(*[_tool_response(bad)] * 3, schema_retries=2)

    with pytest.raises(BedrockSchemaError):
        _create(client)
    assert runtime.converse.call_count == 3


# ツールを呼ばずに本文で JSON を返したときは、本文から取り出して検証する
def test_json_in_text_is_accepted_when_tool_is_not_called():
    answer = {"decision": "safe", "candidates": [], "reason": "ok"}
    client, _ = _client(_text_response("結果です。\n```json\n" + json.dumps(answer) + "\n```"))

    assert json.loads(_create(client).choices[0].message.content) == answer


# 出力が途中で打ち切られたら、中身が合って見えても採用しない
def test_max_tokens_stop_is_retried():
    answer = {"decision": "warn", "candidates": [], "reason": "途中"}
    client, runtime = _client(_tool_response(answer, stop="max_tokens"), _tool_response(answer))

    assert _create(client).attempts == 2
    assert runtime.converse.call_count == 2


# json_object: ツールは使わず、本文から JSON のオブジェクトを取り出す
def test_json_object_format_uses_text_without_tool():
    client, runtime = _client(_text_response('{"violation_score": 80}'))

    resp = _create(client, response_format={"type": "json_object"})

    assert json.loads(resp.choices[0].message.content) == {"violation_score": 80}
    assert "toolConfig" not in runtime.converse.call_args.kwargs


# system のメッセージは Converse の system に分ける
def test_system_message_is_separated():
    client, runtime = _client(_text_response("こんにちは"))

    resp = _create(client, response_format=None, messages=[
        {"role": "system", "content": "あなたは審査員です"},
        {"role": "user", "content": "やあ"},
    ])

    assert resp.choices[0].message.content == "こんにちは"
    req = runtime.converse.call_args.kwargs
    assert req["system"] == [{"text": "あなたは審査員です"}]
    assert req["messages"] == [{"role": "user", "content": [{"text": "やあ"}]}]


def test_unsupported_response_format_raises():
    client, runtime = _client()
    with pytest.raises(ValueError):
        _create(client, response_format={"type": "xml"})
    runtime.converse.assert_not_called()


# Bedrock の例外（スロットリングなど）は握りつぶさずに外へ出す
def test_runtime_exception_propagates():
    runtime = MagicMock()
    runtime.converse.side_effect = RuntimeError("ThrottlingException")
    client = BedrockChatClient(bedrock_runtime=runtime)
    with pytest.raises(RuntimeError):
        _create(client)


# ---- ViolationDetector と組み合わせる（DETECTION_MODE=bedrock。経路B と同じ 2 段の判定） ----

def _detector(runtime, tmp_path, mode="bedrock"):
    articles = {"articles": [
        {"id": "11-v", "article": "第11条(v)", "content": "宗教・マルチ商法等の勧誘行為", "category": "勧誘行為"},
        {"id": "11-xvi", "article": "第11条(xvi)", "content": "その他不適切な行為", "category": "不適切行為"},
    ]}
    path = tmp_path / "articles.json"
    path.write_text(json.dumps(articles, ensure_ascii=False), encoding="utf-8")
    return ViolationDetector(
        openai_client=BedrockChatClient(bedrock_runtime=runtime),
        judge_model=MODEL,
        articles_path=str(path),
        detection_mode=mode,
    )


def test_detector_warn_runs_two_stages_on_bedrock(tmp_path):
    runtime = MagicMock()
    runtime.converse.side_effect = [
        _tool_response({"decision": "warn", "candidates": ["11-v", "11-xvi"], "reason": "勧誘"}),
        _tool_response({"article_id": "11-v", "reason": "マルチ商法の勧誘"}, name="article_choice"),
    ]

    result = _detector(runtime, tmp_path).detect("絶対もうかるので参加しませんか")

    assert result.is_violation is True
    assert result.article_id == "11-v"
    assert result.category == "勧誘行為"
    assert result.method == "Bedrock"
    assert "[bedrock] マルチ商法の勧誘" in result.reason
    assert runtime.converse.call_count == 2
    # 2 段目の条文の選択は、1 段目の候補だけを enum にする
    stage2 = runtime.converse.call_args_list[1].kwargs["toolConfig"]["tools"][0]["toolSpec"]
    assert stage2["name"] == "article_choice"
    assert stage2["inputSchema"]["json"]["properties"]["article_id"]["enum"] == ["11-v", "11-xvi"]


def test_detector_safe_runs_one_stage_on_bedrock(tmp_path):
    runtime = MagicMock()
    runtime.converse.side_effect = [_tool_response({"decision": "safe", "candidates": [], "reason": "雑談"})]

    result = _detector(runtime, tmp_path).detect("今日の講義よかったです")

    assert result.is_violation is False
    assert result.article_id is None
    assert runtime.converse.call_count == 1


# スキーマに合わないままなら、判定の失敗として扱われる（理由が「LLM判定エラー」で始まる。ISS-01 の経路）
def test_detector_reports_judge_error_when_schema_never_matches(tmp_path):
    runtime = MagicMock()
    runtime.converse.side_effect = [_tool_response({"decision": "unknown", "candidates": [], "reason": ""})] * 3

    result = _detector(runtime, tmp_path).detect("あいまいな投稿")

    assert result.reason.startswith("LLM判定エラー")


# 既存の luna の経路にこのクライアントを渡しても動く（判定の中身は同じ。method と理由の印だけが違う）
def test_detector_luna_mode_also_works_with_bedrock_client(tmp_path):
    runtime = MagicMock()
    runtime.converse.side_effect = [_tool_response({"decision": "safe", "candidates": [], "reason": "雑談"})]

    result = _detector(runtime, tmp_path, mode="luna").detect("今日の講義よかったです")

    assert result.method == "Luna"
    assert result.reason == "[luna] 雑談"
