"""evals/promptfoo/summarize.py の、投稿を絞る集計（--ids-from・--aggregate-only）のテスト。投稿は架空のもの"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "evals" / "promptfoo"))

import summarize  # noqa: E402


def _result(pid, expected, got):
    scenario, lang = pid.split("-")
    return {
        "vars": {"id": pid, "scenario_id": scenario, "language": lang, "expected_is_violation": expected,
                 "expected_article": "11-xvi" if expected else ""},
        "response": {"output": {"error": None, "is_violation": got, "article_id": "11-xvi" if got else None,
                                "method": "Bedrock", "latency_sec": 1.0, "cost_usd": 0.0001, "calls": []}},
    }


def _write(tmp_path):
    results = tmp_path / "results.json"
    results.write_text(json.dumps({"results": {"results": [
        _result("W01-ja", True, True), _result("W02-ja", True, False), _result("S01-ja", False, True),
    ]}}), encoding="utf-8")
    ids = tmp_path / "testcases.dev.yaml"
    ids.write_text("- description: x\n  vars:\n    id: W01-ja\n    scenario_id: W01\n"
                   "- description: y\n  vars:\n    id: 'S01-ja'\n", encoding="utf-8")
    return results, ids


def test_load_ids_from_yaml_and_jsonl(tmp_path):
    _, ids = _write(tmp_path)
    assert summarize.load_ids(ids) == {"W01-ja", "S01-ja"}
    jsonl = tmp_path / "posts.jsonl"
    jsonl.write_text('{"id": "W02-ja"}\n\n{"id": "S01-ja"}\n', encoding="utf-8")
    assert summarize.load_ids(jsonl) == {"W02-ja", "S01-ja"}


def test_ids_from_limits_the_summary(tmp_path, monkeypatch, capsys):
    results, ids = _write(tmp_path)
    monkeypatch.setattr(sys, "argv", ["summarize.py", str(results), "--ids-from", str(ids)])
    assert summarize.main() == 0
    out = capsys.readouterr().out
    assert "| 全体 | 2 | 0 | 1 |" in out  # W02-ja（取りこぼし）は対象外
    assert "S01-ja" in out


# 検証用を含む集計では、間違えた投稿の id を出さない
def test_aggregate_only_hides_post_ids(tmp_path, monkeypatch, capsys):
    results, _ = _write(tmp_path)
    monkeypatch.setattr(sys, "argv", ["summarize.py", str(results), "--aggregate-only"])
    assert summarize.main() == 0
    out = capsys.readouterr().out
    assert "| 全体 | 3 | 1 | 1 |" in out
    assert "W02-ja" not in out and "S01-ja" not in out
    assert "区分ごと" not in out
