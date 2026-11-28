"""evals/promptfoo/split_dataset.py（評価用データセットを開発用と検証用に分ける）のテスト。投稿は架空のもの"""
import sys
from pathlib import Path

import pytest

pytest.importorskip("yaml")  # load_dataset.py が使う（evals の依存。無い環境ではこのテストを飛ばす）

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "evals" / "promptfoo"))

import split_dataset  # noqa: E402

LANGS = ["ja", "en", "zh"]


def _rows():
    scenarios = (
        [(f"W{i:02d}", True, "明確な違反") for i in range(1, 6)]
        + [(f"B{i:02d}", True, "境界事例") for i in range(1, 3)]
        + [(f"S{i:02d}", False, "問題なし") for i in range(1, 6)]
        + [("X01", False, "紛らわしい（安全）")]
    )
    return [
        {"id": f"{sid}-{lang}", "scenario_id": sid, "language": lang, "text": f"架空の投稿 {sid} {lang}",
         "is_violation": is_v, "violating_article": "11-xvi" if is_v else "", "degree": degree}
        for sid, is_v, degree in scenarios for lang in LANGS
    ]


def test_scenario_never_crosses_sides():
    dev, hold = split_dataset.split_rows(_rows())
    assert {r["scenario_id"] for r in dev}.isdisjoint({r["scenario_id"] for r in hold})
    assert len(dev) + len(hold) == len(_rows())


def test_same_seed_gives_same_split():
    a = split_dataset.choose_holdout(_rows(), 0.4, seed=1)
    b = split_dataset.choose_holdout(list(reversed(_rows())), 0.4, seed=1)
    assert a == b


def test_each_stratum_with_two_or_more_scenarios_is_on_both_sides():
    rows = _rows()
    holdout = split_dataset.choose_holdout(rows, 0.4, seed=1)
    for key, sids in split_dataset.scenario_strata(rows).items():
        if len(sids) >= 2:
            assert 0 < len(holdout & set(sids)) < len(sids), key


def test_single_scenario_stratum_stays_in_dev():
    holdout = split_dataset.choose_holdout(_rows(), 0.4, seed=1)
    assert "X01" not in holdout


def test_inconsistent_label_within_scenario_is_rejected():
    rows = _rows()
    rows[0] = {**rows[0], "is_violation": not rows[0]["is_violation"]}
    with pytest.raises(ValueError):
        split_dataset.scenario_strata(rows)


def test_invalid_ratio_is_rejected():
    with pytest.raises(ValueError):
        split_dataset.choose_holdout(_rows(), 1.0, seed=1)
