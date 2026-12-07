"""本番の経路（app_inspect・app_batch）が、DETECTION_MODE=bedrock のときに Bedrock で判定することのテスト"""
from unittest.mock import MagicMock

from app_batch import handler as batch_handler
from app_batch.services import config as batch_config
from app_inspect.handler import _build_moderation_executor
from app_inspect.services import config as inspect_config
from app_inspect.services.moderation import DEFAULT_BEDROCK_MODEL_ID, build_judge_client
from common.bedrock_chat import BedrockChatClient
from common.observability import build_context


def _cfg(mode="bedrock", model="us.amazon.nova-lite-v1:0", region="us-east-1"):
    cfg = MagicMock()
    cfg.use_mock_openai = False
    cfg.detection_mode = mode
    cfg.bedrock_model_id = model
    cfg.bedrock_region = region
    cfg.openai_api_key = "sk-test"
    cfg.openai_model = "gpt-6-luna"
    return cfg


def test_bedrock_mode_builds_bedrock_client_without_openai(mocker):
    boto3_client = mocker.patch("boto3.client")
    openai_factory = MagicMock()

    client, model = build_judge_client(_cfg(), openai_factory)

    assert isinstance(client, BedrockChatClient)
    assert model == "us.amazon.nova-lite-v1:0"
    assert boto3_client.call_args.args == ("bedrock-runtime",)
    assert boto3_client.call_args.kwargs["region_name"] == "us-east-1"
    openai_factory.assert_not_called()


def test_bedrock_mode_falls_back_to_default_model_and_lambda_region(mocker):
    boto3_client = mocker.patch("boto3.client")

    _, model = build_judge_client(_cfg(model="", region=""), MagicMock())

    assert model == DEFAULT_BEDROCK_MODEL_ID
    assert boto3_client.call_args.kwargs["region_name"] is None  # Lambda のリージョンに任せる


def test_other_modes_keep_using_openai():
    openai_factory = MagicMock()

    client, model = build_judge_client(_cfg(mode="decisions"), openai_factory)

    openai_factory.assert_called_once_with(api_key="sk-test")
    assert client is openai_factory.return_value
    assert model == "gpt-6-luna"


# app_inspect: ハンドラが作る判定の関数が、Bedrock のクライアント・モデル・方式を渡す
def test_inspect_executor_passes_bedrock_client_model_and_mode(mocker):
    mocker.patch("boto3.client")
    run = mocker.patch("app_inspect.handler.run_moderation")
    notion = MagicMock()
    notion.query_workspace_page_id.return_value = None

    moderate = _build_moderation_executor(build_context({}, None, "app_inspect"), _cfg(), notion, team_id="T1")
    moderate("こんにちは")

    args, kwargs = run.call_args
    assert isinstance(args[0], BedrockChatClient)
    assert args[1] == "us.amazon.nova-lite-v1:0"
    assert kwargs["detection_mode"] == "bedrock"


# app_batch も同じ
def test_batch_moderate_passes_bedrock_mode(mocker):
    run = mocker.patch.object(batch_handler, "run_moderation")
    client = MagicMock()

    batch_handler._moderate(_cfg(), client, "本文", "us.amazon.nova-lite-v1:0")

    args, kwargs = run.call_args
    assert args[:2] == (client, "us.amazon.nova-lite-v1:0")
    assert kwargs["detection_mode"] == "bedrock"


# 設定: bedrock のときは OpenAI の API キーを読みに行かない
def test_configs_skip_openai_key_in_bedrock_mode(mocker, monkeypatch):
    monkeypatch.setenv("DETECTION_MODE", "bedrock")
    monkeypatch.setenv("BEDROCK_MODEL_ID", "us.amazon.nova-lite-v1:0")
    monkeypatch.setenv("BEDROCK_REGION", "us-east-1")
    for mod in (inspect_config, batch_config):
        get_secret = mocker.patch.object(mod, "get_secret", return_value="secret")
        mocker.patch.object(mod, "get_parameter_by_name", return_value="dummy")

        cfg = mod.load_config("T1")

        assert cfg.detection_mode == "bedrock"
        assert cfg.bedrock_model_id == "us.amazon.nova-lite-v1:0"
        assert cfg.openai_api_key == ""
        assert "OPENAI_API_KEY_PARAM_NAME" not in [c.args[0] for c in get_secret.call_args_list]


def test_configs_read_openai_key_in_other_modes(mocker, monkeypatch):
    monkeypatch.setenv("DETECTION_MODE", "decisions")
    for mod in (inspect_config, batch_config):
        get_secret = mocker.patch.object(mod, "get_secret", return_value="secret")
        mocker.patch.object(mod, "get_parameter_by_name", return_value="dummy")

        cfg = mod.load_config("T1")

        assert cfg.openai_api_key == "secret"
        assert "OPENAI_API_KEY_PARAM_NAME" in [c.args[0] for c in get_secret.call_args_list]
