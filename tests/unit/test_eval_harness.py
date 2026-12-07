"""evals/promptfoo/harness.py の Bedrock 対応（呼び出しの記録・単価・費用）のテスト。Bedrock は呼ばない"""
import json
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "evals" / "promptfoo"))

import harness  # noqa: E402
from common.bedrock_chat import BedrockChatClient  # noqa: E402

MICRO = "us.amazon.nova-micro-v1:0"


def _tool_response(tool_input, name, in_tokens, out_tokens):
    return {
        "output": {"message": {"role": "assistant", "content": [
            {"toolUse": {"toolUseId": "t1", "name": name, "input": tool_input}}
        ]}},
        "stopReason": "tool_use",
        "usage": {"inputTokens": in_tokens, "outputTokens": out_tokens},
    }


@pytest.fixture
def bedrock(monkeypatch):
    """harness が作る Bedrock のクライアントを、応答を差し替えたものにする"""
    runtime = MagicMock()
    client = harness.BedrockRecordingClient(BedrockChatClient(bedrock_runtime=runtime), "us-east-1")
    monkeypatch.setattr(harness, "get_bedrock_client", lambda region=None, prompts_from_head=False: client)
    return runtime


@pytest.mark.parametrize(
    "model,expected",
    [
        ("us.amazon.nova-micro-v1:0", "amazon.nova-micro-v1:0"),
        ("global.amazon.nova-2-lite-v1:0", "amazon.nova-2-lite-v1:0"),
        ("amazon.nova-lite-v1:0", "amazon.nova-lite-v1:0"),
    ],
)
def test_bedrock_base_model(model, expected):
    assert harness.bedrock_base_model(model) == expected


# 単価はリージョンで違う。推論プロファイルの ID でも同じ単価を引く
def test_cost_of_bedrock_uses_region_price():
    call = {"api": "bedrock", "model": MICRO, "in": 1_000_000, "cached": 0, "out": 1_000_000}
    assert harness.cost_of([{**call, "region": "us-east-1"}]) == pytest.approx(0.035 + 0.14)
    assert harness.cost_of([{**call, "region": "ap-northeast-1"}]) == pytest.approx(0.042 + 0.168)


# OpenAI の方式の費用の計算は変えていない
def test_cost_of_openai_chat_is_unchanged():
    call = {"api": "chat", "model": "gpt-6-luna", "in": 1_000_000, "cached": 0, "out": 1_000_000}
    assert harness.cost_of([call]) == pytest.approx(0.10 + 0.50)


def test_bedrock_region_default_and_env(monkeypatch):
    monkeypatch.delenv("BEDROCK_REGION", raising=False)
    assert harness.bedrock_region() == "us-east-1"
    monkeypatch.setenv("BEDROCK_REGION", "ap-northeast-1")
    assert harness.bedrock_region() == "ap-northeast-1"
    assert harness.bedrock_region("us-west-2") == "us-west-2"


# 警告: 2 段とも記録され、トークン数から費用が出る
def test_detect_bedrock_records_calls_and_cost(bedrock):
    bedrock.converse.side_effect = [
        _tool_response({"decision": "warn", "candidates": ["11-v"], "reason": "勧誘"}, "warn_decision_cands", 3000, 100),
        _tool_response({"article_id": "11-v", "reason": "勧誘"}, "article_choice", 800, 50),
    ]

    out = harness.detect("架空の投稿", mode="bedrock", model=MICRO)

    assert out["error"] is None
    assert out["is_violation"] is True
    assert out["article_id"] == "11-v"
    assert out["method"] == "Bedrock"
    assert out["reason"].endswith("[bedrock] 勧誘")
    assert [c["api"] for c in out["calls"]] == ["bedrock", "bedrock"]
    assert [(c["in"], c["out"], c["region"], c["schema_attempts"]) for c in out["calls"]] == [
        (3000, 100, "us-east-1", 1), (800, 50, "us-east-1", 1)]
    assert out["cost_usd"] == pytest.approx((3800 * 0.035 + 150 * 0.14) / 1e6, abs=1e-7)
    json.dumps(out)  # promptfoo に返すので JSON にできること


# スキーマに合わないままの判定は「判定の失敗」。違反なしとは数えない。失敗した呼び出しも記録に残る
def test_detect_bedrock_schema_failure_is_error(bedrock):
    bedrock.converse.return_value = _tool_response(
        {"decision": "unknown", "candidates": [], "reason": ""}, "warn_decision_cands", 3000, 10)

    out = harness.detect("架空の投稿", mode="bedrock", model=MICRO, retries=1)

    assert out["error"].startswith(harness.ERROR_PREFIX)
    assert out["is_violation"] is None
    assert out["attempts"] == 2
    assert out["calls"][-1]["error"] == "BedrockSchemaError"


# 単価の無いモデルは、費用が 0 と記録される前に止める
def test_detect_bedrock_unknown_price_raises(bedrock):
    with pytest.raises(ValueError):
        harness.detect("架空の投稿", mode="bedrock", model="us.example.unknown-v1:0")
    bedrock.converse.assert_not_called()


# 無い版を指定したら、既定に戻さずに止める（別の版の結果と取り違えないため）
def test_unknown_prompt_variant_stops_the_eval():
    with pytest.raises(ValueError):
        harness.detect("こんにちは", mode="bedrock", model=MICRO, prompt_variant="no_such_variant")
