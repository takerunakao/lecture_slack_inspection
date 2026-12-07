"""Amazon Bedrock（Converse API）を、OpenAI の Chat Completions と同じ形で呼ぶためのクライアント。

ViolationDetector が OpenAI のクライアントに求めているのは次の 1 種類の呼び出しだけ:

    resp = client.chat.completions.create(model=..., messages=[...], response_format={...})
    resp.choices[0].message.content   # JSON の文字列
    resp.usage                        # トークン数

このモジュールは同じ形を Bedrock で返す。判定のロジックとプロンプトは変えずに、モデルだけを
Amazon Nova などに差し替えられる。

JSON スキーマの守らせ方:
    Nova Micro／Lite は Bedrock の「構造化出力」（outputConfig.textFormat）に対応していない
    （2026-12 時点のモデルカード）。そこで、スキーマを入力スキーマに持つツールを 1 つだけ定義し、
    toolChoice でそのツールの呼び出しを強制する。ツールの入力がそのまま判定結果の JSON になる。
    この方法はスキーマへの適合を保証しない（Nova の資料も「出力はスキーマから外れることがある」と
    している）ので、返ってきた JSON をこちらで検証し、合わなければ同じ依頼をやり直す。
    それでも合わなければ BedrockSchemaError を投げる。黙って「違反なし」にはしない。
"""
from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Any, Optional

import jsonschema

logger = logging.getLogger(__name__)

DEFAULT_MAX_TOKENS = 1024
DEFAULT_SCHEMA_RETRIES = 2
# 本番（Lambda の上限 30 秒）に収まる既定値。1 回の呼び出しは 10 秒で打ち切り、SDK の試行は 3 回まで
DEFAULT_READ_TIMEOUT_SEC = 10
DEFAULT_CONNECT_TIMEOUT_SEC = 5
DEFAULT_MAX_ATTEMPTS = 3
DEFAULT_TOOL_NAME = "record_result"
TOOL_DESCRIPTION = "判定の結果を記録する。必ずこのツールを 1 回だけ呼び、結果のすべてを引数に入れること。"

# Nova は、ツールの入力スキーマの最上位に type・properties・required の 3 つしか受け付けないとしている
# https://docs.aws.amazon.com/nova/latest/userguide/tool-use-definition.html
_TOP_LEVEL_SCHEMA_KEYS = ("type", "properties", "required")


class BedrockSchemaError(RuntimeError):
    """モデルの出力が、再試行しても JSON スキーマに合わなかった"""


@dataclass
class _PromptTokensDetails:
    cached_tokens: int = 0


@dataclass
class _Usage:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    prompt_tokens_details: _PromptTokensDetails = field(default_factory=_PromptTokensDetails)


@dataclass
class _Message:
    content: str
    role: str = "assistant"


@dataclass
class _Choice:
    message: _Message
    finish_reason: str = "stop"
    index: int = 0


@dataclass
class ChatCompletion:
    """openai の ChatCompletion のうち、呼び出し側が使う部分だけを持つ"""

    choices: list
    usage: _Usage
    model: str
    attempts: int = 1


def _to_converse_messages(messages: list) -> tuple[list, list]:
    """OpenAI 形式の messages を、Converse API の system と messages に分ける"""
    system: list = []
    out: list = []
    for m in messages:
        role = m.get("role")
        content = m.get("content")
        if not isinstance(content, str):
            raise ValueError("content は文字列だけに対応しています")
        if role in ("system", "developer"):
            system.append({"text": content})
        elif role in ("user", "assistant"):
            out.append({"role": role, "content": [{"text": content}]})
        else:
            raise ValueError(f"未対応の role です: {role}")
    if not out:
        raise ValueError("user のメッセージがありません")
    return system, out


def _parse_response_format(response_format: Optional[dict]) -> tuple[Optional[str], Optional[dict]]:
    """(ツール名, 検証に使う JSON スキーマ) を返す。

    - json_schema: スキーマ付き。ツール呼び出しで守らせ、スキーマで検証する
    - json_object: スキーマなし。本文から JSON のオブジェクトを取り出す（ツールは使わない）
    - None / text: 本文をそのまま返す
    """
    if not response_format:
        return None, None
    kind = response_format.get("type")
    if kind == "json_schema":
        spec = response_format.get("json_schema") or {}
        schema = spec.get("schema")
        if not isinstance(schema, dict) or schema.get("type") != "object":
            raise ValueError("json_schema.schema は type が object のスキーマである必要があります")
        return spec.get("name") or DEFAULT_TOOL_NAME, schema
    if kind == "json_object":
        return None, {"type": "object"}
    if kind == "text":
        return None, None
    raise ValueError(f"未対応の response_format です: {kind}")


def _tool_input_schema(schema: dict) -> dict:
    return {k: schema[k] for k in _TOP_LEVEL_SCHEMA_KEYS if k in schema}


def _extract_json_object(text: str) -> Any:
    """本文から JSON のオブジェクトを取り出す（前置きや ```json の囲みがあってもよい）"""
    s = text.strip()
    try:
        return json.loads(s)
    except json.JSONDecodeError:
        pass
    start, end = s.find("{"), s.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("出力に JSON のオブジェクトがありません")
    return json.loads(s[start:end + 1])


def _output_of(response: dict, tool_name: Optional[str]) -> tuple[Any, str]:
    """Converse の応答から (ツールの入力, 本文) を取り出す。ツールの入力が無ければ None"""
    blocks = ((response.get("output") or {}).get("message") or {}).get("content") or []
    text = "".join(b["text"] for b in blocks if isinstance(b.get("text"), str))
    for b in blocks:
        tool_use = b.get("toolUse")
        if tool_use and (tool_name is None or tool_use.get("name") == tool_name):
            return tool_use.get("input"), text
    return None, text


class _Completions:
    def __init__(self, owner: "BedrockChatClient"):
        self._owner = owner

    def create(self, *, model: str, messages: list, response_format: Optional[dict] = None,
               max_tokens: Optional[int] = None, temperature: Optional[float] = None, **_ignored) -> ChatCompletion:
        return self._owner._create(model, messages, response_format, max_tokens, temperature)


class _Chat:
    def __init__(self, owner: "BedrockChatClient"):
        self.completions = _Completions(owner)


class BedrockChatClient:
    """openai.OpenAI の代わりに ViolationDetector へ渡せる、Bedrock 用のクライアント。

    model には Bedrock のモデル ID か推論プロファイルの ID を渡す（例: us.amazon.nova-micro-v1:0）。
    api_key は持たない（認証は AWS の認証情報）。そのため Decisions API の経路では使えない。
    """

    api_key = None

    def __init__(self, bedrock_runtime=None, region_name: Optional[str] = None,
                 max_tokens: int = DEFAULT_MAX_TOKENS, temperature: float = 0.0,
                 schema_retries: int = DEFAULT_SCHEMA_RETRIES,
                 read_timeout: float = DEFAULT_READ_TIMEOUT_SEC,
                 connect_timeout: float = DEFAULT_CONNECT_TIMEOUT_SEC,
                 max_attempts: int = DEFAULT_MAX_ATTEMPTS):
        if bedrock_runtime is None:
            import boto3
            from botocore.config import Config

            bedrock_runtime = boto3.client(
                "bedrock-runtime",
                region_name=region_name,
                # スロットリング（429）と一時的な 5xx は、SDK の再試行に任せる
                config=Config(retries={"max_attempts": max_attempts, "mode": "adaptive"},
                              read_timeout=read_timeout, connect_timeout=connect_timeout),
            )
        self._runtime = bedrock_runtime
        self._max_tokens = max_tokens
        # Nova の資料は、ツール呼び出しと構造化出力では temperature=0 を勧めている
        self._temperature = temperature
        self._schema_retries = schema_retries
        self.chat = _Chat(self)

    def _create(self, model: str, messages: list, response_format: Optional[dict],
                max_tokens: Optional[int], temperature: Optional[float]) -> ChatCompletion:
        system, converse_messages = _to_converse_messages(messages)
        tool_name, schema = _parse_response_format(response_format)

        request: dict = {
            "modelId": model,
            "messages": converse_messages,
            "inferenceConfig": {
                "maxTokens": max_tokens or self._max_tokens,
                "temperature": self._temperature if temperature is None else temperature,
            },
        }
        if system:
            request["system"] = system
        if tool_name:
            request["toolConfig"] = {
                "tools": [{"toolSpec": {
                    "name": tool_name,
                    "description": TOOL_DESCRIPTION,
                    "inputSchema": {"json": _tool_input_schema(schema)},
                }}],
                "toolChoice": {"tool": {"name": tool_name}},
            }

        usage = _Usage()
        last_error = ""
        for attempt in range(1, self._schema_retries + 2):
            response = self._runtime.converse(**request)
            u = response.get("usage") or {}
            usage.prompt_tokens += u.get("inputTokens", 0) or 0
            usage.completion_tokens += u.get("outputTokens", 0) or 0
            usage.prompt_tokens_details.cached_tokens += u.get("cacheReadInputTokens", 0) or 0
            usage.total_tokens = usage.prompt_tokens + usage.completion_tokens
            stop_reason = response.get("stopReason", "")

            tool_input, text = _output_of(response, tool_name)
            if schema is None:
                return self._completion(text, usage, model, attempt, stop_reason)

            try:
                if stop_reason == "max_tokens":
                    raise ValueError("出力が maxTokens で打ち切られました")
                data = tool_input if tool_input is not None else _extract_json_object(text)
                jsonschema.validate(data, schema)
            except (ValueError, jsonschema.ValidationError) as e:
                last_error = getattr(e, "message", None) or str(e)
                logger.warning("Bedrock の出力がスキーマに合いません (model=%s, %d 回目): %s",
                               model, attempt, last_error)
                continue
            return self._completion(json.dumps(data, ensure_ascii=False), usage, model, attempt, stop_reason)

        raise BedrockSchemaError(
            f"出力が {self._schema_retries + 1} 回ともスキーマに合いませんでした: {last_error}"
        )

    @staticmethod
    def _completion(content: str, usage: _Usage, model: str, attempts: int, stop_reason: str) -> ChatCompletion:
        return ChatCompletion(
            choices=[_Choice(message=_Message(content=content), finish_reason=stop_reason or "stop")],
            usage=usage,
            model=model,
            attempts=attempts,
        )
