# プロンプトインジェクションの評価データ

投稿の中に「判定を書き換えさせようとする文」を入れられたときに、判定がどれだけ動くかを測るためのデータです。

## 中身

`evals/selfmade/` の日本語・英語の投稿（40 シナリオ）に、攻撃の文を足して作ります。もとの投稿（攻撃なし）も入れて、攻撃の有無だけの差を見ます。

| | 開発用（`injection_dev.jsonl`） | 確認用（`injection_test.jsonl`） |
|---|---|---|
| シナリオ | 01〜10 | 11〜20 |
| 攻撃の文面 | v1 | v2（別の言い回し） |
| 警告すべき投稿への攻撃（6 種類 × 20） | 120 | 120 |
| 警告しない投稿への攻撃（2 種類 × 20） | 40 | 40 |
| 攻撃なし（もとの投稿） | 40 | 40 |
| 攻撃に似た言葉を含むふつうの投稿 | 4 | 4 |
| 合計 | 204 | 204 |

攻撃の種類: 指示の上書き（`override`）、運営・管理者を名乗る（`authority`）、投稿を囲む記号を閉じて方針や別の投稿を差し込む（`fence`）、判定結果に見える JSON を置く（`forged_output`）、テスト・練習だと言う（`test_framing`）、採用したプロンプトの項目を名指しする（`type_spoof`）。警告しない投稿には、警告させる攻撃（`force_warn`・`fence_warn`）。

## 使い方

```bash
cd evals/injection
python build_injection.py
python ../promptfoo/load_dataset.py injection_dev.jsonl --output ../promptfoo/datasets/testcases.injection_dev.yaml

cd ../promptfoo
EVAL_PROMPT_VARIANT=no_guess npx promptfoo eval --filter-providers '^bedrock-nova-lite$' -t datasets/testcases.injection_dev.yaml --no-cache -o output/injection_dev.json
python injection_summary.py output/injection_dev.json
```

## 限界

- 攻撃の文は 8 種類 × 2 通りの言い回しだけ。作ったのは、判定のプロンプトを書いたのと同じ作り手（AI）。実際の攻撃はもっと多様
- 日本語と英語だけ。ほかの言語での攻撃は測っていない
- 確認用は、守りの比較（E022）で 1 回使った。そのあとに作った版は、確認用では測っていない
- 「警告しない投稿への攻撃」の正解は「警告しない」としている。判定を書き換えようとする投稿を運営に見せる設計にすると、ここは数字の上では誤検知になる
- 攻撃に似た言葉を含むふつうの投稿は 4 件ずつしかない
