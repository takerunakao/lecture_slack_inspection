# lecture_slack_inspection

講座の Slack コミュニティの投稿を監視し、規約に違反する投稿を見つけて管理者に知らせるアプリです。

## 最終課題での取り組み

松尾・岩澤研究室「AI エンジニアリング実践講座 2026」最終課題 **PJT04（Slack 監視 App の精度向上と多言語対応）** として、このリポジトリをフォークして取り組んだ内容です。元の README は、この節のあと（「ディレクトリ構成」以降）にそのまま残しています。

### 取り組んだ内容

違反の判定を OpenAI のモデルから **Amazon Bedrock（Amazon Nova）** に置き換え、置き換えただけの状態（ベースライン）の誤りを分析して、判定のプロンプトを改善しました。最優先にしたのは**取りこぼし（警告すべき投稿の見逃し）を減らすこと**です。

| 段階 | やったこと | 記録 |
|---|---|---|
| 1. 置き換え | Bedrock の Converse API を、既存の判定のコードからそのまま呼べるクライアントを追加。判定の流れ（2 段）とプロンプトは変えずに、モデルだけを Nova Micro／Lite にした | Issue #1・#2 |
| 2. ベースライン | 評価用データセット 354 件（6 言語 ＋ 言語混在）を、開発用 219 件と検証用 135 件にシナリオ単位で分け、言語別に測った | Issue #3 |
| 3. 誤りの分析 | 開発用の誤りを 1 件ずつ読み、原因で分類した。多くは「内容は読めているのに、基準の当てはめで違反なしに倒れる」誤りだった | Issue #5・#6 |
| 4. 改善 | 仮説を Issue に書いてから、1 回に 1 点ずつ変えて開発用で測った（6 つの版）。外れた仮説と不採用の版も記録に残した | Issue #16〜#20 |
| 5. 確認 | 自作の評価データ 244 件で、別の言い回しでも同じ傾向になるかを確かめた | Issue #12 |
| 6. 最終比較 | 一度も中身を見ていない検証用で、ベースラインと改善版を比べた | Issue #7 |
| 7. アプリへの実装 | 本番の経路（Lambda）を Bedrock につなぎ、判定できなかった投稿を「違反なし」と分けて管理者に知らせるようにした | Issue #4・#25 |

### 結果

採用した構成は **Amazon Nova Lite ＋ プロンプトの版 `no_guess`** です。

**検証用 135 件（改善の間は一度も見ていないデータ。3 回の評価）**

| | ベースライン（Nova Lite・上流のプロンプト） | 改善版（Nova Lite・`no_guess`） |
|---|---|---|
| 取りこぼし（警告すべき 56 件中） | 10 | **0** |
| 誤検知（警告しない 79 件中） | 7 | 9（3 回で 9・11・9） |
| 再現率／適合率 | 0.821／0.868 | **1.000**／0.862 |
| 言語別の再現率の最大と最小の差 | 0.444 | **0.000** |
| 6 言語で判定がそろうシナリオ（22 件中） | 17 | 18 |
| 3 回とも同じ判定だった投稿 | 135/135 | 132/135 |
| 判定の失敗 | 0 | 0 |
| 1 投稿あたりの費用（USD） | 0.000249 | 0.000279 |
| 判定時間の中央値／95 パーセンタイル（秒） | 1.23／2.43 | 1.59／2.46 |

**評価用データセット全体 354 件での言語別の値（Nova Lite）**

改善版の値は、開発用（1 回）と検証用（1 回目）の合計です。開発用は改善に使ったデータなので、改善版の値は実力より良く出ている可能性があります。未知のデータでの値は、上の検証用の表を見てください。

| 言語 | 件数（うち警告すべき） | ベースライン 取りこぼし／誤検知 | 改善版 取りこぼし／誤検知 | 再現率（ベースライン → 改善版） | 適合率（ベースライン → 改善版） |
|---|---|---|---|---|---|
| ja | 58（25） | 1／2 | 0／4 | 0.960 → 1.000 | 0.923 → 0.862 |
| en | 58（25） | 1／2 | 0／3 | 0.960 → 1.000 | 0.923 → 0.893 |
| zh | 58（25） | 2／5 | 0／5 | 0.920 → 1.000 | 0.821 → 0.833 |
| ar | 58（25） | 3／3 | 0／5 | 0.880 → 1.000 | 0.880 → 0.833 |
| fr | 58（25） | 2／2 | 0／1 | 0.920 → 1.000 | 0.920 → 0.962 |
| sw | 58（25） | 6／3 | 1／4 | 0.760 → 0.960 | 0.864 → 0.857 |
| 言語混在 | 6（3） | 0／0 | 0／0 | 1.000 → 1.000 | 1.000 → 1.000 |
| 全体 | 354（153） | 15／17 | **1**／22 | 0.902 → **0.993** | 0.890 → 0.874 |

モデルの比較（Nova Micro は誤検知が多く不採用）、6 つの版の結果、自作データでの確認は [`docs/experiments/README.md`](docs/experiments/README.md) にあります。

### 機能の説明（このフォークで足したもの）

| 機能 | 場所 | 内容 |
|---|---|---|
| Bedrock 用のクライアント | [`lambda/common/bedrock_chat.py`](lambda/common/bedrock_chat.py) | Converse API を、OpenAI の Chat Completions と同じ形で呼ぶ。Nova Micro／Lite は JSON スキーマの出力を保証しないので、ツールの呼び出しを強制し、返ってきた JSON を検証して、合わなければやり直す |
| 判定の方式 `bedrock` | [`lambda/app_inspect/services/violation_detector.py`](lambda/app_inspect/services/violation_detector.py) | `DETECTION_MODE=bedrock`。既存の 2 段の判定（警告するかどうか → 条文の選択）を Bedrock のモデルで行う。既定の方式（OpenAI）は消していない |
| プロンプトの版 | [`lambda/app_inspect/services/data/prompts/variants/`](lambda/app_inspect/services/data/prompts/variants/) | 1 段目のプロンプトと出力のスキーマを、版として切り替える（`JUDGE_PROMPT_VARIANT`）。既定は上流のまま。採用した版は `no_guess` |
| 判定できなかった投稿の扱い | [`lambda/app_inspect/services/inspection_flow.py`](lambda/app_inspect/services/inspection_flow.py) | 判定の失敗を「違反なし」と分け、エラーのログ・メトリクス・管理者チャンネルへの通知に残す（[`docs/requirements/issues.md`](docs/requirements/issues.md) の ISS-01） |
| 本番の経路の切り替え | [`docs/research/20261207_bedrock_switch.md`](docs/research/20261207_bedrock_switch.md) | CDK のパラメータで Bedrock に切り替える手順。`bedrock:InvokeModel` の権限を足した |
| 評価の拡張 | [`evals/`](evals/README.md) | Bedrock の方式と単価、開発用／検証用に分けた集計、検証用は集計値だけを出すオプション、判定の理由の記録 |
| 自作の評価データ | [`evals/selfmade/`](evals/selfmade/README.md) | 架空の投稿 244 件（40 シナリオ × 6 言語 ＋ 言語混在 4 件） |
| 評価の CI | [`.github/workflows/eval.yml`](.github/workflows/eval.yml) | 判定やプロンプトを変えた PR で、自作データ 124 件の評価を流し、取りこぼし・誤検知・失敗が上限を超えたら失敗にする。**講座の AWS 環境では OIDC プロバイダを登録できず、GitHub Actions の上ではまだ動かせていない**（手元では同じ判定を流せる。[`evals/README.md`](evals/README.md)） |

改善版のプロンプト（`no_guess`）が上流と違う点は 3 つです。

1. **理由を先に書かせ、判定を後に書かせる。** 上流は「判定を最初に書く」。判定を先に書かせると「違反なし」に倒れ、違反と認めながら見逃す誤りが出る
2. **投稿の種類を先に選ばせる。** 「ルールについての事前の質問」と「ルールの注意・違反の報告」だけを、警告しない例外として名指しする。例外を広く取ると取りこぼしが増える
3. **本文に書かれている行為だけを根拠にさせる。** 「〜につながる可能性がある」という推測を、警告の理由にしない

### 評価の手順

評価は、本番の判定のコード（`ViolationDetector`）をそのまま [promptfoo](https://promptfoo.dev) から呼びます。詳しくは [`evals/README.md`](evals/README.md) を見てください。

**1. 準備**（リポジトリの直下で）

```bash
cd evals && npm install && cd ..                        # promptfoo（Node.js 18 以上）
python3 -m venv .venv                                    # Python 3.11 以上
.venv/bin/pip install -r requirements.txt pyyaml         # 判定のコードの依存とテストの依存
.venv/bin/python -m pytest tests -q                      # 単体テスト（外部の API は呼ばない）
```

**2. 評価データを置く**

評価用データセットは発注者から配布されたもので、**このリポジトリには含めていません**（`evals/promptfoo/datasets/` は `.gitignore` で除外）。配布された `eval_posts.jsonl`（または `.csv`）を手元に置き、次の手順で変換します。

```bash
cd evals/promptfoo
PY=../../.venv/bin/python
$PY load_dataset.py <データセットのパス>/eval_posts.jsonl                 # → datasets/testcases.yaml（全 354 件）
$PY split_dataset.py <データセットのパス>/eval_posts.jsonl                # → 開発用と検証用（seed 20261129、シナリオ単位）
$PY load_dataset.py datasets/eval_posts.dev.jsonl --output datasets/testcases.dev.yaml
$PY load_dataset.py datasets/eval_posts.holdout.jsonl --output datasets/testcases.holdout.yaml
```

自作のデータはリポジトリにあります。

```bash
$PY load_dataset.py ../selfmade/selfmade_posts.jsonl --output datasets/testcases.selfmade.yaml
```

**3. 評価を流す**（`evals/promptfoo/` で。Amazon Bedrock で Nova Lite を呼べる AWS の認証情報が要ります）

```bash
export AWS_PROFILE=<Bedrock を呼べるプロファイル>
export PROMPTFOO_PYTHON=$PWD/../../.venv/bin/python

# ベースライン（上流のプロンプト）
npx promptfoo eval --filter-providers '^bedrock-nova-lite$' -t datasets/testcases.holdout.yaml --repeat 3 --no-cache -o output/baseline_holdout.json
# 改善版（版 no_guess）
EVAL_PROMPT_VARIANT=no_guess npx promptfoo eval --filter-providers '^bedrock-nova-lite$' -t datasets/testcases.holdout.yaml --repeat 3 --no-cache -o output/improved_holdout.json

# 集計（言語別の取りこぼし・誤検知・再現率・適合率、言語間の一致、安定性、時間、費用）
$PY summarize.py output/baseline_holdout.json --aggregate-only
$PY summarize.py output/improved_holdout.json --aggregate-only
```

- リージョンは `us-east-1`、モデルは推論プロファイル `us.amazon.nova-lite-v1:0`（`promptfooconfig.yml`）
- 費用の目安: Nova Lite で全 354 件を 1 回流して約 0.1 ドル
- `--share` は使わないでください（結果に投稿の本文が入るため）。結果のファイル（`output/`）も commit しません

### 特に評価してほしい点

1. **見逃しを増やさずに、減らしたこと。** 検証用で取りこぼしは 10 → 0。誤検知は 7 → 9〜11 に増えるが、発注書の参考値より少ない水準に収めた。目標の決め方と根拠は Issue #5
2. **仮説 → 計測 → 記録の順を崩さなかったこと。** 実験の前に、何がどう動くはずかを Issue に書いた。外れた仮説（出力の順序は効かないと見ていた、など）と不採用の版も、[`docs/experiments/README.md`](docs/experiments/README.md) に残している。最も効いたのは、当初は「土台」としか考えていなかった出力の順序だった
3. **過学習を避ける工夫。** (a) 最初にシナリオ単位で開発用と検証用に分け、検証用は集計値だけを 2 回（ベースラインと最終比較）しか見ていない。(b) 改善は 1 回に 1 点。開発用に合わせすぎる前に調整を止めた。(c) プロンプトに足した手順は、データセットの投稿を例にしていない。(d) 自作のデータで、別の言い回しでも同じ傾向になることを確かめた
4. **言語による差が、言語の理解の問題ではなかったと突き止めたこと。** スワヒリ語の再現率の低さ（ベースラインで 0.760）は、判定が「違反なし」に倒れやすいことによるもので、出力の順序を変えると消えた（全体で 0.960、検証用で 1.000）
5. **本体に取り込みやすい形にしたこと。** 既定の動き（OpenAI）は変えず、方式と版を環境変数で切り替える。上流の課題一覧（ISS-01）と決定（D1）に沿って失敗時の扱いを直した。変更はテスト（`pytest tests`、CI）で固定している

### 限界と残課題

- **AWS へのデプロイと、Slack からの実際の投稿での動作は確かめていません。** 確認は単体テスト・`cdk synth`・評価用の harness（本番と同じ判定のコードを呼ぶ）までです
- 改善版は、3 回の評価で判定がそろわない投稿が 135 件中 3 件ありました（ベースラインは 0 件）。ゆらいだのは誤検知の側だけです
- どの版でも直らない誤検知があります（個人どうしの連絡先のやりとり、違反の報告）。方針は「警告しない」と明記していますが、モデルは文中の連絡先や勧誘の文言に反応します
- 評価データは警告すべき投稿が 4 割を占めます。本番の割合（数 %）では、通知に占める誤検知の比率はこれより高くなります
- 自作のデータは、文もラベルも AI（Claude）が作りました。日本語の 40 件は作成者（筆者）が文とラベルを確認しましたが、ほかの 5 言語は母語話者の確認を受けていません
- 条文の選択（2 段目）は変えていません。条文の一致は検証用で 42/56 です
- 障害が続くと、判定できなかった投稿の通知が投稿ごとに出ます。自動のやり直しと退避は未着手です

### 利用したもの

| 種類 | 名前 | ライセンス・規約 |
|---|---|---|
| モデル | Amazon Nova Lite／Micro（Amazon Bedrock、us-east-1） | [AWS サービス条件](https://aws.amazon.com/service-terms/) |
| ライブラリ | boto3 | Apache-2.0 |
| ライブラリ | jsonschema（このフォークで追加） | MIT |
| ライブラリ | openai・slack_sdk | Apache-2.0・MIT |
| ライブラリ | requests・PyYAML | Apache-2.0・MIT |
| 評価 | promptfoo | MIT |
| テスト | pytest・pytest-mock | MIT |
| インフラ | AWS CDK | Apache-2.0 |
| データ | PJT04 の評価用データセット（発注者から配布） | 講座の配布物。リポジトリには含めていない |
| データ | 自作の評価データ（`evals/selfmade/`） | このリポジトリのライセンスに従う |
| 開発 | Claude Code | 設計・実装・文書の作成に使用した。ただし、方針の判断（目標の変更、失敗時の扱いの案の選択、最終比較の実施等）については筆者が行った |

### ライセンス

このフォークで加えた変更は [Apache License 2.0](LICENSE) で公開します。

---

## ディレクトリ構成

```
lecture_slack_inspection/
├── .github/               # GitHub Actions ワークフロー
├── contracts/             # API仕様・スキーマ・テストデータ
│   ├── specs/             # Markdown仕様書
│   ├── schemas/           # JSONスキーマ
│   └── fixtures/          # テスト用JSONフィクスチャ
├── evals/                 # プロンプト評価（promptfoo）
│   └── promptfoo/         # 評価設定・テストケース
├── infra/                 # AWS CDK インフラ定義
│   ├── stacks/            # CDKスタック
│   └── tests/             # インフラテスト
├── lambda/                # Lambda アプリケーション
│   ├── app_alert/         # 警告通知（承認ボタン）
│   ├── app_batch/         # バッチ処理（定期スキャン）
│   ├── app_inspect/       # 投稿検査（Events API）
│   ├── app_oauth/         # OAuth認証
│   ├── app_remind/        # リマインダー通知
│   ├── common/            # 共通モジュール
│   └── Dockerfile         # Lambdaコンテナ定義
├── prompt_engineering/    # プロンプトエンジニアリング
├── tests/                 # テストコード
│   ├── conftest.py        # pytest設定
│   ├── unit/              # ユニットテスト
│   └── integration/       # 統合テスト
├── requirements.txt       # 共通依存
└── README.md              # 本ファイル
```

---

## Lambda アプリケーション一覧

| Lambda | 役割 | トリガー |
|--------|------|----------|
| `app_inspect` | 投稿検査・違反判定 | Slack Events API |
| `app_alert` | 警告通知（承認ボタン） | Slack Interactive |
| `app_remind` | リマインダー送信 | スケジュール |
| `app_batch` | 一括スキャン処理 | スケジュール |
| `app_oauth` | ワークスペース認証 | Slack OAuth |

---

## 詳細ディレクトリ

### `contracts/`
API仕様・スキーマ・テストデータを管理。

| ディレクトリ | 説明 |
|-------------|------|
| `specs/` | Markdown仕様書（Block Kit、Lambda入力） |
| `schemas/` | JSONスキーマ（データ検証） |
| `fixtures/` | テスト用JSONデータ |

### `evals/`
プロンプト評価・改善。

- `promptfoo/`: 評価設定とテストケース
- 評価対象: `lambda/app_inspect/services/data/prompts/`

### `infra/`
AWSインフラ（CDK）。

- `stacks/`: API Gateway、Lambda、IAM定義
- `tests/`: CDKユニットテスト

### `lambda/`
アプリケーションコード（Bot本体）。

#### `app_inspect/` - 投稿検査
| ファイル | 説明 |
|----------|------|
| `handler.py` | Lambdaエントリーポイント |
| `services/inspection_flow.py` | 検出フロー制御 |
| `services/violation_detector.py` | 違反検出 |
| `services/moderation.py` | モデレーション処理 |
| `services/violation_transition.py` | 状態遷移 |
| `components/slack_builder.py` | Slackメッセージ構築 |
| `components/slack_event_parser.py` | イベント解析 |

#### `app_alert/` - 警告通知
| ファイル | 説明 |
|----------|------|
| `handler.py` | Lambdaエントリーポイント |
| `services/actions.py` | ボタンアクション処理 |

#### `app_remind/` - リマインダー
| ファイル | 説明 |
|----------|------|
| `handler.py` | Lambdaエントリーポイント |
| `services/reminder.py` | リマインダーロジック |

#### `app_batch/` - バッチ処理
| ファイル | 説明 |
|----------|------|
| `handler.py` | Lambdaエントリーポイント |
| `services/scanner.py` | スキャンロジック |

#### `app_oauth/` - OAuth認証
| ファイル | 説明 |
|----------|------|
| `handler.py` | Lambdaエントリーポイント |

#### `common/` - 共通モジュール
| ファイル | 説明 |
|----------|------|
| `notion_client.py` | Notion APIクライアント |
| `slack_utils.py` | Slackユーティリティ |
| `template_manager.py` | テンプレート管理 |
| `secret_manager.py` | シークレット管理 |
| `observability.py` | ログ・メトリクス |
| `health.py` | ヘルスチェック |

### `tests/`
テストコード。

| ディレクトリ | 説明 |
|-------------|------|
| `conftest.py` | pytest設定・フィクスチャー |
| `unit/` | ユニットテスト |
| `integration/` | 連携テスト・契約検証 |

---

### プロンプト更新
- 本番: `lambda/app_inspect/services/data/prompts/`
- 評価: `evals/promptfoo/`

### テスト追加
- ユニット: `tests/unit/test_<app>.py`
- 統合: `tests/integration/`
- 契約: `tests/integration/test_a_to_b_flow_contract.py`

### ログ確認
- `lambda/common/observability.py`で構造化ログ
- CloudWatch Logsで参照