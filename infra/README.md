# Infra（AWS CDK / Python）

このディレクトリは、AWS CDK（Python）でインフラを定義します。  
チーム内で CDK CLI のバージョン差異によるトラブルを避けるため、コマンドは **`npx aws-cdk@2`** に統一します。

---

## 前提（共通）

- **Python**（推奨: 3.11 以上）
- **Node.js**（`npx` を使うため）
<!--
- **AWS 認証情報**（`deploy` や `diff` をする人のみ）
  - 例：AWS SSO / IAMユーザーのアクセスキー / Assume Role など
-->

---

## セットアップ（共通の流れ）

1. 仮想環境 `.venv` を作る
2. `.venv` を有効化（activate）
3. 依存関係をインストール
4. `synth`（テンプレ生成）で動作確認

---

## セットアップ（Windows / PowerShell）

```powershell
cd infra

python -m venv .venv
.venv\Scripts\activate

python -m pip install -U pip
python -m pip install -r requirements.txt

# Synth（テンプレ生成）
npx aws-cdk@2 synth
```


## セットアップ（macOS / Linux）

```bash
cd infra

python3 -m venv .venv
source .venv/bin/activate

python -m pip install -U pip
python -m pip install -r requirements.txt

# Synth（テンプレ生成）
npx aws-cdk@2 synth
```
---

## 検証用の環境へのデプロイ（最終課題で確かめた手順）

講座の検証用の AWS 環境（us-east-1）に、検証用の Slack ワークスペースと Notion をつないで、投稿から運営の対応までを通して動かした（2026-12-08）。そのときの手順と、分かったこと。

### デプロイ

```bash
cd infra
# 初回だけ
npx aws-cdk@2 bootstrap aws://<アカウント ID>/us-east-1

# Apple シリコンの Mac では、Lambda（x86_64）に合わせてイメージを作る
export DOCKER_DEFAULT_PLATFORM=linux/amd64 BUILDX_NO_DEFAULT_ATTESTATIONS=1
npx aws-cdk@2 deploy --all --require-approval never \
  -c createGasCallerUser=false \
  --parameters NotionDbId=<違反ログのデータベース ID> \
  --parameters DetectionMode=bedrock \
  --parameters JudgePromptVariant=no_guess
```

- `-c createGasCallerUser=false`: IAM ユーザーを作れないアカウントでは、これが無いとデプロイが失敗する（GAS 用のユーザーとアクセスキーを作らない）
- `DetectionMode=bedrock` のときは、OpenAI の API キー（`/openai/api/key`）は要らない

### SSM パラメータストアに入れる値（すべて SecureString）

| 名前 | 中身 |
|---|---|
| `/slack/signing/secret` | Slack アプリの Signing Secret |
| `/slack/client/id` | Slack アプリの Client ID（`数字.数字` の形） |
| `/slack/client/secret` | Slack アプリの Client Secret |
| `/slack/oauth/state` | 乱数（`openssl rand -hex 32`） |
| `/slack/oauth/allowed_team_ids` | インストールを許すワークスペースの ID（`T…`） |
| `/notion/api/key` | Notion の内部コネクト（API トークン）のトークン |

zsh では、オプションを変数にまとめて `$P` のように渡すと 1 つの引数になってしまう。`aws ssm put-parameter` はオプションを毎回書く。

### Slack アプリ

- マニフェストで作ると早い。権限（bot）は `chat:write`・`channels:read`・`channels:history`・`users:read`・`team:read`、Redirect URL は `…/prod/slack/oauth/callback`、Interactivity の Request URL は `…/prod/slack/interactions`
- Event Subscriptions（`…/prod/slack/events`、イベント `message.channels`）は、Signing Secret を SSM に入れたあとで設定する。URL の確認が、Lambda の起動待ちで 3 秒を過ぎて失敗することがある。もう一度押せば通る
- インストールは、`…/prod/slack/oauth/start?team=<T…>&channel=<通知先の C…>` から行う。Slack の設定画面からインストールすると、ボットのトークンと通知先が SSM に保存されない
- ボットを、監視するチャンネルと通知先のチャンネルの両方に招待する。ボットがいるチャンネルはすべて監視される

### Notion の違反ログのデータベース

`docs/notion_db_schema.md` は、コードが実際に読み書きする列と食い違っている（ステータスの値が英語、列の名前が違う、など）。コードが使う列は次のとおり。

| 列 | 種類 | 値 |
|---|---|---|
| 投稿内容 | タイトル | |
| 対応ステータス | セレクト | 未対応・警告済み・対応不要・期限超過・再警告済み・対応終了 |
| 判定結果 | セレクト | Violation・Safe |
| 検出方法 | セレクト | Bedrock・Luna・LLM など |
| 重大度 | セレクト | low・medium・high |
| 違反カテゴリ | マルチセレクト | |
| 信頼度 | 数値 | |
| 投稿リンク | URL | |
| 検出日時・警告送信日時・再警告送信日時 | 日付 | |
| 違反理由・投稿者・チャンネル・ワークスペース・Message_TS・team_id・通知チャンネルID・通知メッセージTS・初回警告対応者・再警告対応者 | テキスト | |

テンプレート・条文・ヘルスチェック・ワークスペース一覧のデータベース（`NotionTemplateDbId` など）は、無くても動く（テンプレートは既定の文を使う）。「初回警告対応者」「再警告対応者」には、ボタンを押した人の Slack のユーザー名が入る。

### 通しで確かめたこと

| 操作 | 結果 |
|---|---|
| ふつうの投稿 | 通知なし、記録なし |
| 外部グループへの誘い（日本語・スワヒリ語） | 通知（条文 11-xiii、判定理由は日本語）、Notion に「未対応」で記録 |
| 「警告を送る」 | 元の投稿のスレッドに警告。Notion は「警告済み」 |
| 「対応不要」 | 警告は送らない。Notion は「対応不要」 |

- 起動済みなら、投稿から通知まで約 2 秒。起動直後の 1 件目は 4〜7 秒かかり、Slack が同じイベントを送り直すが、送り直し（`retry_num`）は処理を飛ばすので、通知は 1 件だけ
- 途中で見つけて直した上流の不具合: テンプレートのデータベースが無いと通知が送れない（PR #43）、通知の投稿内容でリンクが Slack の内部の書き方のまま出る（PR #44）

### 使わない間の止め方

5 分ごとにリマインドの Lambda が動く。講座の環境では `events:DisableRule` が許可されていないので、ルールの無効化は再デプロイで行う。

```bash
npx aws-cdk@2 deploy --all --require-approval never -c createGasCallerUser=false -c remindScheduleEnabled=false （パラメータは上と同じ）
```

戻すときは `-c remindScheduleEnabled=false` を外して再デプロイする。API の URL は変わらない。ほかの Lambda と API Gateway は、呼ばれない限り費用がかからない。

### 片付け

```bash
npx aws-cdk@2 destroy --all
# ブートストラップ（CDKToolkit スタック）は、S3 バケットと ECR リポジトリを空にしてから消す
```

SSM のパラメータ（`/slack/*`・`/notion/*`）は、スタックとは別に消す。
