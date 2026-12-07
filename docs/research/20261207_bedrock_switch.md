# 判定を Amazon Bedrock に切り替える手順（2026-12-07）

`DETECTION_MODE=bedrock` にすると、`app_inspect`（投稿の監視）と `app_batch`（過去ログの一括判定）が、OpenAI の代わりに Amazon Bedrock（Converse API）で判定します。判定の流れは経路B（`luna`）と同じ 2 段です。既定は今までどおり OpenAI（`auto`）で、パラメータを変えない限り動きは変わりません。

## CDK のパラメータ

| パラメータ | 環境変数 | 既定 | 内容 |
|---|---|---|---|
| `DetectionMode` | `DETECTION_MODE` | `auto` | `bedrock` を選ぶと Bedrock で判定する |
| `BedrockModelId` | `BEDROCK_MODEL_ID` | `us.amazon.nova-lite-v1:0` | モデル ID か推論プロファイルの ID |
| `BedrockRegion` | `BEDROCK_REGION` | `us-east-1` | Bedrock を呼ぶリージョン |
| `JudgePromptVariant` | `JUDGE_PROMPT_VARIANT` | 空（既定のプロンプト） | 1 段目のプロンプトの版。評価で最良だったのは `no_guess`（`docs/experiments/README.md`） |

評価で測った組み合わせにするとき:

```bash
npx aws-cdk@2 deploy --parameters DetectionMode=bedrock --parameters BedrockModelId=us.amazon.nova-lite-v1:0 \
  --parameters BedrockRegion=us-east-1 --parameters JudgePromptVariant=no_guess
```

## 変わること

- 認証は Lambda の実行ロール。`bedrock` のときは OpenAI の API キー（SSM）を読まない
- 実行ロールに `bedrock:InvokeModel` を足した。対象は、このアカウントの推論プロファイルと、Amazon Nova の基盤モデル（推論プロファイルは複数のリージョンに振り分けるので、リージョンは絞っていない）
- 1 回の呼び出しは 10 秒で打ち切り、SDK の試行は 3 回まで（`lambda/common/bedrock_chat.py`）
- 判定できなかった投稿は、管理者チャンネルに通知する（`docs/requirements/issues.md` の ISS-01）

## 確かめたこと・確かめていないこと

- 確かめた: 単体テスト（`tests/unit/test_bedrock_wiring.py`。`bedrock` のときに Bedrock のクライアント・モデルが使われ、OpenAI の API キーを読まない）、`cdk synth`（環境変数と権限がテンプレートに出る）
- **確かめていない: AWS へのデプロイと、Slack からの実際の投稿での動作。** 判定の精度・費用・時間は、評価用の harness（`evals/promptfoo/`）で、本番と同じ `ViolationDetector` を呼んで測った値
- Bedrock のモデルの利用が、デプロイ先のアカウントとリージョンで有効になっているかは、デプロイの前に確かめること
