"""evals/promptfoo/check_gate.py と load_dataset.py の言語の絞り込みの単体テスト"""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "evals" / "promptfoo"))

import check_gate  # noqa: E402

GATE = {"max_missed": 1, "max_false_alarms": 2, "max_failures": 0}


def _rec(i, expected, got=None, error=None):
    out = {"error": error} if error else {"is_violation": got, "article_id": None}
    return {"vars": {"id": f"P{i}", "language": "ja", "expected_is_violation": expected, "expected_article": ""}, "out": out}


def _run(fn=0, fp=0, err=0, ok=3):
    items = ([(True, False, None)] * fn + [(False, True, None)] * fp
             + [(True, None, "boom")] * err + [(True, True, None)] * ok)
    return {f"P{i}": _rec(i, e, g, x) for i, (e, g, x) in enumerate(items)}


def test_gate_passes_at_the_limits():
    ok, rows = check_gate.evaluate([_run(fn=1, fp=2)], GATE)
    assert ok is True
    assert [(r["label"], r["value"], r["limit"]) for r in rows] == [("取りこぼし", 1, 1), ("誤検知", 2, 2), ("判定の失敗", 0, 0)]


@pytest.mark.parametrize("kw,label", [({"fn": 2}, "取りこぼし"), ({"fp": 3}, "誤検知"), ({"err": 1}, "判定の失敗")])
def test_gate_fails_when_one_metric_exceeds(kw, label):
    ok, rows = check_gate.evaluate([_run(**kw)], GATE)
    assert ok is False
    assert [r["label"] for r in rows if not r["ok"]] == [label]


# 判定の失敗は取りこぼしに混ぜない（別に数えて、別の上限で止める）
def test_failure_is_not_counted_as_missed():
    _, rows = check_gate.evaluate([_run(err=1)], GATE)
    assert rows[0]["value"] == 0


# 複数回の結果は、いちばん悪い回で比べる
def test_gate_uses_the_worst_run():
    ok, rows = check_gate.evaluate([_run(fn=0), _run(fn=2)], GATE)
    assert ok is False
    assert rows[0]["value"] == 2


def test_gate_rejects_empty_results_and_missing_limits():
    with pytest.raises(ValueError):
        check_gate.evaluate([], GATE)
    with pytest.raises(ValueError):
        check_gate.evaluate([_run()], {"max_missed": 1})


def test_markdown_has_no_post_ids():
    _, rows = check_gate.evaluate([_run(fn=2)], GATE)
    md = check_gate.to_markdown(rows, 5, 1)
    assert "上限を超えた" in md
    assert "P0" not in md


def test_main_exit_code_and_summary(tmp_path, monkeypatch):
    def _item(i, expected, got):
        return {"vars": {"id": f"P{i}", "language": "ja", "expected_is_violation": expected, "expected_article": ""},
                "response": {"output": {"is_violation": got, "article_id": None}}}
    res = tmp_path / "r.json"
    res.write_text(json.dumps({"results": {"results": [_item(0, True, False), _item(1, True, False), _item(2, False, False)]}}), encoding="utf-8")
    gate = tmp_path / "gate.json"
    gate.write_text(json.dumps(GATE), encoding="utf-8")
    summary = tmp_path / "summary.md"

    monkeypatch.setattr(sys, "argv", ["check_gate.py", str(res), "--gate", str(gate), "--summary", str(summary)])
    assert check_gate.main() == 1
    assert "取りこぼし | 2 | 1" in summary.read_text(encoding="utf-8")

    gate.write_text(json.dumps({**GATE, "max_missed": 2}), encoding="utf-8")
    assert check_gate.main() == 0


# load_dataset.py は PyYAML を使う。入っていない環境では、このテストだけを飛ばす
def test_filter_languages_keeps_only_requested():
    pytest.importorskip("yaml")
    import load_dataset

    rows = [{"id": "a", "language": "ja"}, {"id": "b", "language": "fr"}, {"id": "c", "language": "mixed"}]
    assert [r["id"] for r in load_dataset.filter_languages(rows, ["ja", " mixed "])] == ["a", "c"]


# リポジトリの上限のファイルは、決めた 3 つのキーを持つ
def test_repo_gate_file_is_valid():
    gate = json.loads((Path(__file__).resolve().parents[2] / "evals" / "ci" / "gate.json").read_text(encoding="utf-8"))
    assert set(gate) == {"max_missed", "max_false_alarms", "max_failures"}
    assert gate["max_failures"] == 0
