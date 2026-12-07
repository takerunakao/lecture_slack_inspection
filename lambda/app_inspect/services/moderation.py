from typing import Any, Callable, Optional
from openai import OpenAI
from .models import ModerationResult, normalize_result
from .violation_detector import ViolationDetector



def _confidence_to_severity(confidence: float) -> str:
    """確信度をseverityレベルに変換"""
    if confidence >= 0.8:
        return "high"
    if confidence >= 0.5:
        return "medium"
    return "low"


DEFAULT_BEDROCK_MODEL_ID = "us.amazon.nova-lite-v1:0"


def is_bedrock_mode(cfg: Any) -> bool:
    return getattr(cfg, "detection_mode", "") == "bedrock"


def build_judge_client(cfg: Any, openai_factory: Callable[..., Any] = OpenAI) -> tuple[Any, str]:
    """判定に使うクライアントとモデルを、設定（DETECTION_MODE）から決める。

    bedrock のときは Amazon Bedrock（認証は Lambda の実行ロール。OpenAI の API キーは使わない）。
    それ以外は、これまでどおり OpenAI。
    """
    if is_bedrock_mode(cfg):
        from common.bedrock_chat import BedrockChatClient

        region = getattr(cfg, "bedrock_region", "") or None
        model = getattr(cfg, "bedrock_model_id", "") or DEFAULT_BEDROCK_MODEL_ID
        return BedrockChatClient(region_name=region), model
    return openai_factory(api_key=cfg.openai_api_key), cfg.openai_model


def run_moderation(
    client: OpenAI,
    model: str,
    message_text: str,
    extra_articles: Optional[list] = None,
    detection_mode: Optional[str] = None,
) -> ModerationResult:
    """違反検出: 全条文 (articles.json + extra_articles) を LLM に渡して判定。

    extra_articles は WS ローカルルール条文 (Notion 条文マスタ DB の workspace 列で
    紐付いた条文) を想定。
    """
    try:
        # 方式が指定されたときだけ渡す（指定が無ければ、検出器が環境変数 DETECTION_MODE を読む）
        extra = {"detection_mode": detection_mode} if detection_mode else {}
        detector = ViolationDetector(
            openai_client=client,
            judge_model=model,
            **extra,
        )
        result = detector.detect(message_text, extra_articles=extra_articles)

        return normalize_result({
            "is_violation": result.is_violation,
            "severity": _confidence_to_severity(result.confidence),
            "categories": [result.category] if result.category else [],
            "rationale": result.reason,
            "recommended_reply": "",
            "confidence": result.confidence,
            "article_id": result.article_id,
            "method": result.method,
            "judge_failed": bool(getattr(result, "failed", False)),
        })
    except Exception as e:
        print(f"Detection error: {e}")
        return normalize_result({
            "is_violation": False,
            "rationale": f"Error: {e}",
            "method": None,
            "judge_failed": True,
        })
