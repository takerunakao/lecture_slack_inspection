#!/usr/bin/env python3
"""評価の結果が、決めた上限を超えていないかを確かめる（CI 用）。

使い方（evals/promptfoo/ で）:
    python check_gate.py output/ci.json --gate ../ci/gate.json [--summary $GITHUB_STEP_SUMMARY]

- 取りこぼし・誤検知・判定の失敗の件数を、上限（gate.json）と比べる
- どれか 1 つでも上限を超えたら、終了コード 1 で終わる（CI が失敗になる）
- 結果が複数回分あるときは、いちばん悪い回の値で比べる
- 出すのは件数だけで、投稿の本文や id は出さない
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from summarize import confusion, load_runs

CHECKS = [
    ("取りこぼし", "fn", "max_missed"),
    ("誤検知", "fp", "max_false_alarms"),
    ("判定の失敗", "err", "max_failures"),
]


def evaluate(runs: list[dict], gate: dict) -> tuple[bool, list[dict]]:
    """上限と比べる。戻り値は (すべて上限以下か, 行のリスト)"""
    if not runs or not any(runs):
        raise ValueError("結果が 1 件もない")
    totals = [confusion(run)["全体"] for run in runs]
    rows = []
    for label, key, gate_key in CHECKS:
        if gate_key not in gate:
            raise ValueError(f"上限に {gate_key} が無い")
        worst = max(int(t.get(key, 0)) for t in totals)
        rows.append({"label": label, "value": worst, "limit": int(gate[gate_key]), "ok": worst <= int(gate[gate_key])})
    return all(r["ok"] for r in rows), rows


def to_markdown(rows: list[dict], n_posts: int, n_runs: int) -> str:
    lines = [
        f"### 評価の結果（{n_posts} 件 × {n_runs} 回）",
        "",
        "| 指標 | 件数 | 上限 | 判定 |",
        "|---|---|---|---|",
    ]
    for r in rows:
        lines.append(f"| {r['label']} | {r['value']} | {r['limit']} | {'OK' if r['ok'] else '**上限を超えた**'} |")
    return "\n".join(lines) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("results", nargs="+", type=Path)
    ap.add_argument("--gate", type=Path, required=True)
    ap.add_argument("--summary", type=Path, help="結果の表を追記するファイル（GitHub Actions の $GITHUB_STEP_SUMMARY）")
    a = ap.parse_args()
    runs = load_runs(a.results)
    ok, rows = evaluate(runs, json.loads(a.gate.read_text(encoding="utf-8")))
    md = to_markdown(rows, len(runs[0]), len(runs))
    print(md)
    if a.summary:
        with open(a.summary, "a", encoding="utf-8") as f:
            f.write(md)
    if not ok:
        print("上限を超えた指標がある。判定の変更で精度が下がっていないかを確かめること", file=sys.stderr)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
