#!/usr/bin/env python3
"""PJT04 の評価用データセットを、開発用（dev）と検証用（holdout）にシナリオ単位で分ける。

使い方（evals/promptfoo/ で）:
    python split_dataset.py <eval_posts.csv|eval_posts.jsonl> [--holdout-ratio 0.4] [--seed 20261129]
    # → datasets/eval_posts.dev.jsonl と datasets/eval_posts.holdout.jsonl（どちらも commit しない）
    python load_dataset.py datasets/eval_posts.dev.jsonl --output datasets/testcases.dev.yaml
    python load_dataset.py datasets/eval_posts.holdout.jsonl --output datasets/testcases.holdout.yaml

- 同じシナリオ（scenario_id）の対訳は、必ず同じ側に入れる。言語だけが違う同じ内容の投稿が両方に入ると、
  開発用で調整した結果が検証用にも漏れるため
- 警告すべきか（is_violation）と難しさ（degree）の組ごとに分け、両方の側で比率をそろえる
- 分け方は seed で決まる。同じデータと同じ seed なら、いつでも同じ分け方になる
- 検証用は、判定方式の改善には使わない。最後の比較でだけ使う（過学習を避けるため）
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

from load_dataset import _bool, read_rows

HERE = Path(__file__).resolve().parent
DEFAULT_SEED = 20261129
DEFAULT_HOLDOUT_RATIO = 0.4


def scenario_strata(rows: list[dict]) -> dict[tuple, list[str]]:
    """（警告すべきか, 難しさ）ごとのシナリオ ID の一覧を返す。1 つのシナリオの中で正解や難しさが割れていたら止める"""
    key_of: dict[str, tuple] = {}
    for r in rows:
        key = (_bool(r["is_violation"]), r.get("degree", ""))
        sid = r["scenario_id"]
        if key_of.setdefault(sid, key) != key:
            raise ValueError(f"{sid}: 同じシナリオの中で is_violation か degree が違う（{key_of[sid]} と {key}）")
    strata: dict[tuple, list[str]] = defaultdict(list)
    for sid, key in key_of.items():
        strata[key].append(sid)
    return strata


def choose_holdout(rows: list[dict], holdout_ratio: float, seed: int) -> set[str]:
    """検証用に回すシナリオ ID を選ぶ。シナリオが 2 つ以上ある組からは、両方の側に少なくとも 1 つずつ入れる"""
    if not 0.0 < holdout_ratio < 1.0:
        raise ValueError(f"holdout_ratio は 0 と 1 の間にする: {holdout_ratio}")
    rng = random.Random(seed)
    holdout: set[str] = set()
    strata = scenario_strata(rows)
    for key in sorted(strata, key=repr):
        sids = sorted(strata[key])
        rng.shuffle(sids)
        k = round(len(sids) * holdout_ratio)
        if len(sids) >= 2:
            k = min(max(k, 1), len(sids) - 1)
        holdout.update(sids[:k])
    return holdout


def split_rows(rows: list[dict], holdout_ratio: float = DEFAULT_HOLDOUT_RATIO,
               seed: int = DEFAULT_SEED) -> tuple[list[dict], list[dict]]:
    holdout = choose_holdout(rows, holdout_ratio, seed)
    dev = [r for r in rows if r["scenario_id"] not in holdout]
    hold = [r for r in rows if r["scenario_id"] in holdout]
    return dev, hold


def describe(name: str, rows: list[dict]) -> str:
    n_v = sum(1 for r in rows if _bool(r["is_violation"]))
    scenarios = {r["scenario_id"] for r in rows}
    degrees = Counter(r.get("degree", "") for r in rows)
    parts = "・".join(f"{d} {n}" for d, n in sorted(degrees.items()))
    return (f"{name}: {len(rows)} 件（警告すべき {n_v}・警告しない {len(rows) - n_v}）、"
            f"{len(scenarios)} シナリオ、難しさ: {parts}")


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("dataset", type=Path)
    ap.add_argument("--holdout-ratio", type=float, default=DEFAULT_HOLDOUT_RATIO)
    ap.add_argument("--seed", type=int, default=DEFAULT_SEED)
    ap.add_argument("--output-dir", type=Path, default=HERE / "datasets")
    a = ap.parse_args()
    rows = read_rows(a.dataset)
    dev, hold = split_rows(rows, a.holdout_ratio, a.seed)
    write_jsonl(a.output_dir / "eval_posts.dev.jsonl", dev)
    write_jsonl(a.output_dir / "eval_posts.holdout.jsonl", hold)
    print(describe("開発用", dev))
    print(describe("検証用", hold))
    print(f"検証用のシナリオ（seed={a.seed}）: {' '.join(sorted({r['scenario_id'] for r in hold}))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
