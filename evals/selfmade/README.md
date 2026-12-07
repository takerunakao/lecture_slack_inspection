# 自作の評価データ

課題のデータセットとは別に、架空の投稿を自作した評価データです。判定のプロンプトを開発用のデータに合わせすぎていないかを、別の言い回しで確かめるために使います。**プロンプトの調整には使いません**（結果を見てプロンプトを直すと、このデータにも合わせすぎるため）。

## 中身

| | 件数 |
|---|---|
| シナリオ | 40（警告すべき 20・警告しない 20） |
| 言語 | ja・en・zh・ar・fr・sw の 6 言語（各 40 件） |
| 言語混在 | 4 件（警告すべき 2・警告しない 2） |
| 合計 | 244 件（警告すべき 122・警告しない 122） |

列は課題のデータセットと同じです（`id`・`scenario_id`・`language`・`text`・`is_violation`・`violating_article`・`category`・`length`・`intent`・`degree`・`noise`・`note`）。

## 作り方

- 運営の判断方針（`lambda/app_inspect/services/data/prompts/judge_decision.txt` の「警告する」「警告しない」）の項目ごとに、架空の場面を新しく考えた。課題のデータセットの投稿は写していない
- 改善版が弱くなりうる所を厚くした
  - 警告すべき: 実行すると決めたうえで確認を求める投稿（SMW13）、勉強の形をした誘い（SMW19）、善意や困窮の文脈の違反（SMW07・SMW12・SMW18）
  - 警告しない: 事前のルールの質問（SMS09〜11）、ルールの注意と違反の報告（SMS07・SMS08）、個人どうしの連絡先のやりとり（SMS12）、言葉は強いが問題のない雑談（SMS16）
- 正解のラベルと条文は、方針と `article_guide.txt` の文面から付けた
- 人名・URL・電話番号・メールアドレスは、実在しない形にしている（`example.com`、0 を並べた番号）
- 課題のデータセットとの近さを、同じ言語の投稿どうしで文字 3-gram の Jaccard 係数で確かめた。最大は 0.40（「解決しました、ありがとう」という短い返信）で、中央値は 0.1 前後

## 限界

- **各言語の文は AI（Claude）が書いた。日本語の 40 件は、筆者が文と正解のラベルを確認した（2026-12-07）。ほかの 5 言語は母語話者の確認を受けていない。** 特に ar・sw は、不自然な言い回しが残っている可能性がある
- **正解のラベルも、判定のプロンプトを改善したのと同じ作り手が付けている。** 方針の読み方が偏っていれば、データと判定の両方に同じ偏りが入る
- 1 シナリオを 6 言語に訳しているので、独立な事例の数は 40（＋混在 4）
- 作る前に、課題の開発用データの誤りを読んでいる。似た種類の場面を選んでいる点で、完全に独立ではない

## 使い方

```bash
cd evals/selfmade
python build_selfmade.py        # selfmade_posts.jsonl を作り直す（中身を変えたとき）
python ../promptfoo/load_dataset.py selfmade_posts.jsonl --output ../promptfoo/datasets/testcases.selfmade.yaml

cd ../promptfoo
EVAL_PROMPT_VARIANT=no_guess npx promptfoo eval --filter-providers '^bedrock-nova-lite$' -t datasets/testcases.selfmade.yaml --no-cache -o output/selfmade_lite_no_guess.json
python summarize.py output/selfmade_lite_no_guess.json
```
