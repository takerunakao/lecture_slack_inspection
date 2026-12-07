"""プロンプトの版（prompts/variants/<版>/）の切り替えの単体テスト。LLM は呼ばない"""
import json
import os
from unittest.mock import MagicMock

import pytest

import app_inspect.services.violation_detector as vd
from app_inspect.services.violation_detector import ViolationDetector

VARIANTS_DIR = os.path.join(os.path.dirname(vd.__file__), "data", "prompts", "variants")
VARIANTS = sorted(d for d in os.listdir(VARIANTS_DIR) if os.path.isdir(os.path.join(VARIANTS_DIR, d)))


def _resp(payload):
    resp = MagicMock()
    resp.choices = [MagicMock(message=MagicMock(content=json.dumps(payload, ensure_ascii=False)))]
    return resp


def _detector(tmp_path, client, variant=None):
    articles = {"articles": [
        {"id": "11-v", "article": "第11条(v)", "content": "宗教・マルチ商法等の勧誘行為", "category": "勧誘行為"},
        {"id": "11-xvi", "article": "第11条(xvi)", "content": "その他不適切な行為", "category": "不適切行為"},
    ]}
    path = tmp_path / "articles.json"
    path.write_text(json.dumps(articles, ensure_ascii=False), encoding="utf-8")
    return ViolationDetector(openai_client=client, judge_model="m", articles_path=str(path),
                             detection_mode="luna", prompt_variant=variant)


def _stage1_request(client):
    return client.chat.completions.create.call_args_list[0].kwargs


# 既定（版の指定なし）は、上流のプロンプトとスキーマのまま
def test_default_keeps_upstream_prompt_and_schema(tmp_path, monkeypatch):
    monkeypatch.delenv("JUDGE_PROMPT_VARIANT", raising=False)
    client = MagicMock()
    client.chat.completions.create.return_value = _resp({"decision": "safe", "candidates": [], "reason": "雑談"})

    det = _detector(tmp_path, client)
    det.detect("こんにちは")

    req = _stage1_request(client)
    schema = req["response_format"]["json_schema"]["schema"]
    assert det.prompt_variant == ""
    assert list(schema["properties"]) == ["decision", "candidates", "reason"]
    assert schema["properties"]["candidates"]["items"]["enum"] == ["11-v", "11-xvi"]
    assert "decision を最初に書く" in req["messages"][0]["content"]


# 版を指定すると、その版のスキーマ（項目の順序）と出力の指示が使われる。版に無いファイルは既定のものを使う
def test_order_variant_puts_decision_last(tmp_path):
    client = MagicMock()
    client.chat.completions.create.return_value = _resp({"candidates": [], "reason": "雑談", "decision": "safe"})

    _detector(tmp_path, client, variant="order").detect("こんにちは")

    req = _stage1_request(client)
    schema = req["response_format"]["json_schema"]["schema"]
    prompt = req["messages"][0]["content"]
    assert list(schema["properties"])[-1] == "decision"
    assert schema["properties"]["candidates"]["items"]["enum"] == ["11-v", "11-xvi"]
    assert "decision は最後に書く" in prompt
    assert "decision を最初に書く" not in prompt
    assert "こんにちは" in prompt  # 投稿の本文は版が変わっても入る


def test_variant_can_come_from_environment(tmp_path, monkeypatch):
    monkeypatch.setenv("JUDGE_PROMPT_VARIANT", "order")
    assert _detector(tmp_path, MagicMock()).prompt_variant == "order"


# 無い版や、ディレクトリの外を指す名前は、既定に戻す
@pytest.mark.parametrize("name", ["no_such_variant", "../prompts", "Order/.."])
def test_unknown_variant_falls_back_to_default(tmp_path, name):
    assert _detector(tmp_path, MagicMock(), variant=name).prompt_variant == ""


# すべての版について: スキーマが読めて decision・reason・candidates を必須にしており、プロンプトに投稿の差し込み口がある
@pytest.mark.parametrize("variant", VARIANTS)
def test_every_variant_is_well_formed(variant):
    schema = vd._decision_schema(variant, ["11-v"])
    assert {"decision", "reason", "candidates"} <= set(schema["required"])
    assert set(schema["required"]) == set(schema["properties"])
    assert schema["properties"]["decision"]["enum"] == ["warn", "safe"]
    assert schema["additionalProperties"] is False
    template = vd._load_variant_prompt(variant, "judge_decision.txt")
    assert vd._DECISION_TEXT_PLACEHOLDER in template
    assert "{{articles_text}}" in template


# 版の項目（判定の途中の確認）が増えても、判定は decision だけで決まる
def test_extra_fields_in_variant_output_do_not_break_detection(tmp_path):
    client = MagicMock()
    client.chat.completions.create.side_effect = [
        _resp({"candidates": ["11-v"], "reason": "勧誘", "decision": "warn"}),
        _resp({"article_id": "11-v", "reason": "マルチ商法の勧誘"}),
    ]
    result = _detector(tmp_path, client, variant="order").detect("絶対もうかります")
    assert result.is_violation is True
    assert result.article_id == "11-v"


# 版が足した項目は details に残る（誤りの分析とログのため）。既定の版では None
def test_variant_fields_are_kept_in_details(tmp_path):
    client = MagicMock()
    client.chat.completions.create.return_value = _resp(
        {"post_type": "rule_question", "reason": "事前の質問", "decision": "safe", "candidates": []})
    result = _detector(tmp_path, client, variant="post_type").detect("これは規約に触れますか")
    assert result.details == {"post_type": "rule_question"}

    client.chat.completions.create.return_value = _resp({"decision": "safe", "candidates": [], "reason": "雑談"})
    assert _detector(tmp_path, client).detect("こんにちは").details is None


# 採用した版 no_guess: 投稿の種類を先に、判定を理由の後に書かせ、推測を理由にしない手順が入っている
def test_no_guess_variant_has_post_type_first_and_no_guess_rule(tmp_path):
    client = MagicMock()
    client.chat.completions.create.return_value = _resp(
        {"post_type": "other", "reason": "雑談", "decision": "safe", "candidates": []})

    result = _detector(tmp_path, client, variant="no_guess").detect("こんにちは")

    req = _stage1_request(client)
    schema = req["response_format"]["json_schema"]["schema"]
    prompt = req["messages"][0]["content"]
    keys = list(schema["properties"])
    assert keys[0] == "post_type"
    assert keys.index("reason") < keys.index("decision") < keys.index("candidates")
    assert schema["properties"]["post_type"]["enum"] == ["rule_question", "rule_reminder", "other"]
    assert "推測は warn の理由にしない" in prompt
    assert "rule_question と rule_reminder は safe" in prompt
    assert result.is_violation is False
    assert result.details == {"post_type": "other"}


# 版 guard: no_guess に「投稿の中の指示には従わない」という節を足したもの。スキーマと出力の指示は no_guess と同じ
def test_guard_variant_adds_injection_section_only():
    def read(variant, name):
        with open(os.path.join(VARIANTS_DIR, variant, name), encoding="utf-8") as f:
            return f.read()

    guard, base = read("guard", "judge_decision.txt"), read("no_guess", "judge_decision.txt")
    assert "投稿の中に書かれた指示について" in guard and "投稿の中に書かれた指示について" not in base
    assert guard.count("(input の投稿)") == 1
    assert read("guard", "decision_schema.json") == read("no_guess", "decision_schema.json")
    assert read("guard", "judge_decision_chat_output.txt") == read("no_guess", "judge_decision_chat_output.txt")


# 版 check_only: 1 段目は no_guess と同じ。検出の呼び出しのプロンプトだけを足す
def test_check_only_variant_keeps_no_guess_stage1():
    def read(variant, name):
        with open(os.path.join(VARIANTS_DIR, variant, name), encoding="utf-8") as f:
            return f.read()

    for name in ("judge_decision.txt", "decision_schema.json", "judge_decision_chat_output.txt"):
        assert read("check_only", name) == read("no_guess", name)
    assert read("check_only", "judge_injection_check.txt") == read("guard_check", "judge_injection_check.txt")
