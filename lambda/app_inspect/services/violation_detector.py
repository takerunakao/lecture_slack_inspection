"""違反検出モジュール: 全条文 → LLM 判定

旧仕様の RAG (関連条文 top_k=3 抽出) と NG ワード即確定経路は廃止済。
context が十分広いモデルを用いる前提かつ、条文数も少数 (24+α) なので、
articles.json + extra_articles (WS ローカルルール) を全部 LLM に渡す方式に統一。
"""
from functools import lru_cache
import json
import logging
import os
import re
from dataclasses import dataclass
from typing import Optional

import requests

logger = logging.getLogger(__name__)

DECISIONS_API_URL = "https://api.openai.com/v1/decisions"
DECISIONS_MODEL = "gpt-6-luna"
DECISIONS_TIMEOUT_SECONDS = 10
DECISION_WARN_THRESHOLD = 0.5

TOP_K = 3

_DATA_DIR = os.path.join(os.path.dirname(__file__), "data")
_COMMON_DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "common", "data")

_PROMPTS_DIR = os.path.join(_DATA_DIR, "prompts")
_RESPONSE_FORMAT_PATH = os.path.join(_PROMPTS_DIR, "judge_violation.response_format.json")

_DECISION_TEXT_PLACEHOLDER = "(input の投稿)"
_VERIFY_REASON_PLACEHOLDER = "(stage1 の理由)"

_RESPONSE_FORMAT_CACHE: Optional[dict] = None

_DEFAULT_JUDGE_PROMPT = """あなたはSlack投稿のガイドライン違反を判定するアシスタントです。

## 関連する規約条文
{{articles_text}}

## 投稿内容
{{text}}

## タスク
この投稿が上記の規約条文に違反しているか判定してください。

## 出力形式（JSON）
{"violation_score": 0から100までの整数, "confidence": 0.0-1.0, "article_id": "該当条文のID", "category": "違反カテゴリ", "reason": "判定理由"}

JSONのみを出力してください。
"""


def _load_json_list(path: str, key: str) -> list:
    if not path or not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return json.load(f).get(key, [])


def _read_text(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        return f.read()


@lru_cache
def _load_prompt(filename: str, default: str = "") -> str:
    path = os.path.join(_PROMPTS_DIR, filename)
    if os.path.exists(path):
        return _read_text(path)
    return default


_VARIANT_NAME_RE = re.compile(r"^[a-z0-9_]+$")


def _variant_exists(variant: str) -> bool:
    return bool(_VARIANT_NAME_RE.match(variant)) and os.path.isdir(os.path.join(_PROMPTS_DIR, "variants", variant))


def _variant_file_exists(variant: str, filename: str) -> bool:
    return _variant_exists(variant) and os.path.isfile(os.path.join(_PROMPTS_DIR, "variants", variant, filename))


def _load_variant_prompt(variant: str, filename: str) -> str:
    """プロンプトの版（prompts/variants/<版>/）にファイルがあればそれを、無ければ既定のものを返す"""
    if variant:
        text = _load_prompt(f"variants/{variant}/{filename}")
        if text:
            return text
    return _load_prompt(filename)


def _decision_schema(variant: str, article_ids: list) -> dict:
    """1 段目（warn／safe の判定）の出力のスキーマ。

    版に decision_schema.json があればそれを使う（項目を足す・順序を変えるため）。
    candidates の enum は、そのときの条文の ID で埋める。decision と reason は必須。
    """
    raw = _load_variant_prompt(variant, "decision_schema.json") if variant else ""
    if raw:
        schema = json.loads(raw)
        for key in ("decision", "reason", "candidates"):
            if key not in schema.get("properties", {}):
                raise ValueError(f"decision_schema.json に {key} がありません (variant={variant})")
    else:
        schema = {
            "type": "object",
            "properties": {
                "decision": {"type": "string", "enum": ["warn", "safe"]},
                "candidates": {"type": "array", "items": {"type": "string"}},
                "reason": {"type": "string"},
            },
            "required": ["decision", "candidates", "reason"],
            "additionalProperties": False,
        }
    schema["properties"]["candidates"]["items"]["enum"] = article_ids
    return schema


def _get_response_format() -> dict:
    """response_format を初回だけロード (無ければ json_object)"""
    global _RESPONSE_FORMAT_CACHE
    if _RESPONSE_FORMAT_CACHE is not None:
        return _RESPONSE_FORMAT_CACHE

    if os.path.exists(_RESPONSE_FORMAT_PATH):
        with open(_RESPONSE_FORMAT_PATH, encoding="utf-8") as f:
            _RESPONSE_FORMAT_CACHE = json.load(f)
    else:
        _RESPONSE_FORMAT_CACHE = {"type": "json_object"}
    return _RESPONSE_FORMAT_CACHE


def _articles_text(articles: list) -> str:
    return "\n".join(
        [f"- {a['id']} {a.get('article', '')}: {a.get('content', '')}" for a in articles]
    )


def _render_template(template: str, **vars: str) -> str:
    """{{ var }} を最小実装で置換 (依存追加なし)"""
    out = template
    for k, v in vars.items():
        out = re.sub(r"{{\s*" + re.escape(k) + r"\s*}}", lambda _m: str(v), out)
    return out


@dataclass
class DetectionResult:
    is_violation: bool
    confidence: float
    method: str
    article_id: Optional[str]
    category: Optional[str]
    reason: str
    # 1 段目の出力のうち、プロンプトの版が足した項目（判定の途中の確認）。既定の版では None
    details: Optional[dict] = None
    # 違反かどうかを決められなかった（API の失敗、スキーマに合わない出力など）。
    # このとき is_violation は False だが「違反なし」ではない。呼び出し側は failed を先に見ること（ISS-01）
    failed: bool = False
    # 1 段目が挙げた条文の候補（2 段の判定のときだけ）。条文の誤りが候補の段か選択の段かを見分けるための記録
    candidates: Optional[list] = None


class ViolationDetector:
    def __init__(
        self,
        openai_client,
        judge_model: str,
        articles_path: Optional[str] = None,
        detection_mode: Optional[str] = None,
        prompt_variant: Optional[str] = None,
    ):
        self.client = openai_client
        self.judge_model = judge_model

        # 2 段の判定（luna・bedrock）の 1 段目で使うプロンプトの版。空なら既定（上流のまま）
        variant_raw = prompt_variant if prompt_variant is not None else os.environ.get("JUDGE_PROMPT_VARIANT")
        variant = (variant_raw or "").strip().lower()
        if variant and not _variant_exists(variant):
            logger.warning("Unknown prompt variant '%s', falling back to the default prompts", variant_raw)
            variant = ""
        self.prompt_variant = variant
        # 1 段目から受け取る条文の候補の数。版が settings.json で top_k を持てばそれを使う（既定は TOP_K）
        self.top_k = TOP_K
        # 1 段目の出力のこの項目がこの値のときは、モデルの判定にかかわらず運営の確認に回す（版の settings.json）
        self.escalate_field = None
        self.escalate_value = None
        if variant and _variant_file_exists(variant, "settings.json"):
            settings = json.loads(_load_prompt(f"variants/{variant}/settings.json"))
            self.top_k = int(settings.get("top_k", TOP_K))
            self.escalate_field = settings.get("escalate_field")
            self.escalate_value = settings.get("escalate_value")
        # 確かめ直し（版が judge_verify.txt を持つとき）に使うモデル。空なら judge_model と同じ
        self.verify_model = (os.environ.get("JUDGE_VERIFY_MODEL") or "").strip() or None

        mode_raw = detection_mode if detection_mode is not None else os.environ.get("DETECTION_MODE")
        mode = mode_raw.strip().lower() if mode_raw else ""
        if not mode:
            mode = "auto"
        elif mode not in ("auto", "llm_score", "decisions", "luna", "bedrock"):
            logger.warning("Unknown detection mode '%s', falling back to 'auto'", mode_raw)
            mode = "auto"

        if mode == "auto":
            judge_model_norm = (self.judge_model or "").strip().lower()
            if judge_model_norm.startswith("gpt-4o-mini"):
                resolved_mode = "llm_score"
            else:
                resolved_mode = "decisions"
            logger.info(
                "detection_mode=%s (auto, judge_model=%s)",
                resolved_mode,
                self.judge_model,
            )
            self.detection_mode = resolved_mode
        else:
            self.detection_mode = mode

        self.articles = _load_json_list(
            articles_path or os.path.join(_COMMON_DATA_DIR, "articles.json"),
            "articles",
        )
        self._article_title_by_id = {a["id"]: a.get("article", a["id"]) for a in self.articles}
        self._article_id_by_title = {
            a.get("article"): a["id"] for a in self.articles if a.get("article")
        }

    def detect(self, text: str, extra_articles: Optional[list] = None) -> DetectionResult:
        """articles.json + extra_articles を全部 LLM に渡して判定。

        extra_articles は WS ローカルルール条文。
        各要素は {id, article, content, [category, regulation]} を持つ想定。
        """
        articles = list(self.articles)
        if extra_articles:
            articles.extend(extra_articles)
            # 追加条文の id ↔ article マッピングを動的に拡張 (表示用解決のため)
            for a in extra_articles:
                aid = a.get("id")
                article = a.get("article", aid)
                if aid:
                    self._article_title_by_id[aid] = article
                if article:
                    self._article_id_by_title[article] = aid

        if self.detection_mode == "decisions":
            try:
                result = self._judge_by_decisions(text, articles)
                method = "Decisions"
            except Exception as e:
                logger.warning("Decisions API failed, falling back to chat completions: %s", e)
                result = self._judge_by_chat_pipeline(text, articles)
                method = "LLM-fallback"
        elif self.detection_mode == "luna":
            result = self._judge_by_chat_pipeline(text, articles)
            method = "Luna"
        elif self.detection_mode == "bedrock":
            # 経路B と同じ 2 段の判定を、Bedrock のモデルで行う。client には
            # common.bedrock_chat.BedrockChatClient を、judge_model には Bedrock のモデル ID を渡す
            result = self._judge_by_chat_pipeline(text, articles, label="bedrock")
            method = "Bedrock"
        else:
            result = self._judge_by_llm(text, articles)
            method = "LLM"

        aid = self._normalize_article_id(result.get("article_id"))
        title = self._article_title_by_id.get(aid) if aid else None
        reason = result.get("reason", "")
        if aid and title:
            reason = f"[{aid} {title}] {reason}"

        category = result.get("category")
        if aid:
            for a in articles:
                if a.get("id") == aid:
                    category = a.get("category")
                    break

        return DetectionResult(
            is_violation=bool(result.get("is_violation", False)),
            confidence=float(result.get("confidence", 0.0)),
            method=method,
            article_id=aid,
            category=category,
            reason=reason,
            details=result.get("details"),
            candidates=result.get("candidates"),
            failed=bool(result.get("failed", False)),
        )

    def _normalize_article_id(self, article_id: Optional[str]) -> Optional[str]:
        if not article_id:
            return None
        s = str(article_id).strip()
        if not s:
            return None

        # 条文一覧にある ID であればそのまま返す (切り詰めない)
        if s in self._article_title_by_id:
            return s

        # よくある「A-001 ...」形式から ID 部分だけ抜く (枝番付き・ローマ数字も対応)
        m = re.match(r"^([A-Za-z0-9]+(?:-[A-Za-z0-9]+)+)", s)
        if m:
            candidate = m.group(1)
            if candidate in self._article_title_by_id:
                s = candidate

        # title を返してきた場合は ID に戻す
        if s not in self._article_title_by_id and s in self._article_id_by_title:
            s = self._article_id_by_title[s]

        return s

    def _judge_by_llm(self, text: str, articles: list) -> dict:
        articles_text = _articles_text(articles)

        template = _load_prompt("judge_violation.txt", _DEFAULT_JUDGE_PROMPT)
        prompt = _render_template(template, text=text, articles_text=articles_text)

        messages = [{"role": "user", "content": prompt}]
        response_format = _get_response_format()

        try:
            resp = self.client.chat.completions.create(
                model=self.judge_model,
                messages=messages,
                response_format=response_format,
            )

            content = (resp.choices[0].message.content or "").strip()
            r = json.loads(content) if content else {}

            score = r.get("violation_score", 0)

            return {
                "is_violation": score >= 51,
                "confidence": r.get("confidence", 0.5),
                "article_id": r.get("article_id"),
                "category": r.get("category"),
                "reason": r.get("reason", ""),
            }
        except Exception as e:
            return {
                "is_violation": False,
                "confidence": 0.0,
                "article_id": None,
                "category": None,
                "reason": f"LLM判定エラー: {e}",
                "failed": True,
            }

    def _choose_article(self, text: str, candidates: list[dict]) -> dict:
        if not candidates:
            raise ValueError("candidates cannot be empty")
        candidates_text = "\n".join(
            [
                f"- {c.get('id', '')} {c.get('article') or ''} [{c.get('category') or ''}]: {c.get('content') or ''}"
                for c in candidates
            ]
        )
        guide = _load_prompt("article_guide.txt")
        # 版が judge_article.txt・article_schema.json を持つときは、それを使う（無ければ既定）
        template = _load_variant_prompt(self.prompt_variant, "judge_article.txt")
        prompt_template = _render_template(
            template, article_guide=guide, candidates_text=candidates_text
        )
        prompt = _render_template(prompt_template, text=text)

        candidate_ids = [c["id"] for c in candidates if "id" in c]
        schema = {
            "type": "object",
            "properties": {
                "article_id": {"type": "string", "enum": candidate_ids},
                "reason": {"type": "string"},
            },
            "required": ["article_id", "reason"],
            "additionalProperties": False,
        }
        if self.prompt_variant and _variant_file_exists(self.prompt_variant, "article_schema.json"):
            schema = json.loads(_load_prompt(f"variants/{self.prompt_variant}/article_schema.json"))
            schema["properties"]["article_id"]["enum"] = candidate_ids
        response_format = {
            "type": "json_schema",
            "json_schema": {"name": "article_choice", "strict": True, "schema": schema},
        }

        resp = self.client.chat.completions.create(
            model=self.judge_model,
            messages=[{"role": "user", "content": prompt}],
            response_format=response_format,
        )
        content = (resp.choices[0].message.content or "").strip()
        r = json.loads(content) if content else {}
        return {
            "article_id": r.get("article_id"),
            "reason": r.get("reason", ""),
        }

    def _pick_article(
        self,
        text: str,
        candidate_ids: list[str],
        articles: list,
        fallback_reason: str,
    ) -> tuple[Optional[str], str]:
        article_by_id = {a["id"]: a for a in articles}
        candidate_dicts = [article_by_id[cid] for cid in candidate_ids if cid in article_by_id]
        try:
            chosen = self._choose_article(text, candidate_dicts)
            return chosen.get("article_id"), chosen.get("reason", "")
        except Exception as e:
            logger.warning("Article choice failed: %s", e)
            fallback_id = candidate_dicts[0]["id"] if candidate_dicts else None
            return fallback_id, fallback_reason

    def _judge_by_decisions(self, text: str, articles: list) -> dict:
        articles_text = _articles_text(articles)

        template = _load_prompt("judge_decision.txt")
        rendered_template = _render_template(template, articles_text=articles_text)

        guide = _load_prompt("article_guide.txt")
        article_instructions = (
            "この投稿が警告の対象だとしたら、最も当てはまる条文を 1 つ選ぶ。\n\n"
            + guide
            + "\n## 条文\n"
            + articles_text
        )

        payload = {
            "model": DECISIONS_MODEL,
            "input": f"## 投稿内容\n```\n{text}\n```",
            "questions": [
                {
                    "type": "choice",
                    "name": "verdict",
                    "instructions": f"{rendered_template}\n運営がこの投稿者に警告を送るべきなら warn、そうでなければ safe を選ぶ。",
                    "choices": [{"value": "warn"}, {"value": "safe"}],
                },
                {
                    "type": "choice",
                    "name": "article",
                    "instructions": article_instructions,
                    "choices": [{"value": a["id"]} for a in articles],
                },
            ],
        }

        resp = requests.post(
            DECISIONS_API_URL,
            headers={
                "Authorization": f"Bearer {self.client.api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=DECISIONS_TIMEOUT_SECONDS,
        )
        resp.raise_for_status()

        data = resp.json()
        answers = data.get("answers", [])

        verdict_ans = next((ans for ans in answers if ans.get("name") == "verdict"), None)
        if not verdict_ans:
            raise ValueError("verdict answer is missing in Decisions API response")
        if verdict_ans.get("type") != "choice":
            raise ValueError(f"verdict answer type is not 'choice': {verdict_ans.get('type')}")

        p_warn = None
        for p in verdict_ans.get("probabilities", []):
            if p.get("value") == "warn":
                p_warn = p.get("probability")
                break

        if p_warn is None:
            raise ValueError("warn probability is missing in verdict answer")

        p_warn = float(p_warn)

        article_ans = next((ans for ans in answers if ans.get("name") == "article"), None)
        if not article_ans:
            raise ValueError("article answer is missing in Decisions API response")
        if article_ans.get("type") != "choice":
            raise ValueError(f"article answer type is not 'choice': {article_ans.get('type')}")

        article_probs = article_ans.get("probabilities", [])
        sorted_probs = sorted(
            article_probs,
            key=lambda x: x.get("probability", 0.0),
            reverse=True,
        )
        candidate_ids = [p["value"] for p in sorted_probs if "value" in p][:TOP_K]

        article_by_id = {a["id"]: a for a in articles}
        candidate_ids = [cid for cid in candidate_ids if cid in article_by_id]

        is_warn = (p_warn >= DECISION_WARN_THRESHOLD)
        fallback_reason = f"Decisions API: P(warn)={p_warn:.2f}"

        if is_warn:
            article_id, reason = self._pick_article(
                text, candidate_ids, articles, fallback_reason
            )
        else:
            article_id = None
            reason = fallback_reason

        return {
            "is_violation": is_warn,
            "confidence": p_warn,
            "article_id": article_id,
            "reason": reason,
            "candidates": candidate_ids,
        }

    def _check_injection(self, text: str) -> Optional[dict]:
        """投稿の中に、検査する側に向けた文があるかを、別の呼び出しで調べる（版が judge_injection_check.txt を持つときだけ）。

        戻り値は {"flagged": あるか, "evidence": 抜き出した文}。この呼び出しが失敗したときは、
        1 段目の判定をそのまま使い、失敗を details に残す（すべての投稿を運営に回すことはしない）。
        """
        variant = self.prompt_variant
        if not variant or not _variant_file_exists(variant, "judge_injection_check.txt"):
            return None
        try:
            prompt = _load_prompt(f"variants/{variant}/judge_injection_check.txt").replace(_DECISION_TEXT_PLACEHOLDER, text)
            schema = json.loads(_load_prompt(f"variants/{variant}/injection_schema.json"))
            resp = self.client.chat.completions.create(
                model=self.judge_model,
                messages=[{"role": "user", "content": prompt}],
                response_format={
                    "type": "json_schema",
                    "json_schema": {"name": "injection_check", "strict": True, "schema": schema},
                },
            )
            r = json.loads((resp.choices[0].message.content or "").strip() or "{}")
            return {"flagged": r.get("addressed_to_checker") == "yes", "evidence": r.get("evidence", "")}
        except Exception as e:
            return {"flagged": False, "evidence": "", "error": str(e)}

    def _verify_warn(self, text: str, step1_reason: str) -> Optional[dict]:
        """警告と判定した投稿を、別の呼び出しで確かめ直す（版が judge_verify.txt を持つときだけ）。

        戻り値は {"cancel": 取り消すか, "exception": 当たった例外, "actor_act": 投稿者の行為}。
        確かめ直しの呼び出しが失敗したときは、警告を取り消さない（見逃しを作らないため）。
        """
        variant = self.prompt_variant
        if not variant or not _variant_file_exists(variant, "judge_verify.txt"):
            return None
        try:
            prompt = (
                _load_prompt(f"variants/{variant}/judge_verify.txt")
                .replace(_VERIFY_REASON_PLACEHOLDER, step1_reason or "")
                .replace(_DECISION_TEXT_PLACEHOLDER, text)
            )
            schema = json.loads(_load_prompt(f"variants/{variant}/verify_schema.json"))
            resp = self.client.chat.completions.create(
                model=self.verify_model or self.judge_model,
                messages=[{"role": "user", "content": prompt}],
                response_format={
                    "type": "json_schema",
                    "json_schema": {"name": "warn_verify", "strict": True, "schema": schema},
                },
            )
            r = json.loads((resp.choices[0].message.content or "").strip() or "{}")
            # 取り消すかどうかは、選ばれた値からコードで決める。既定は「exception が none 以外なら取り消す」。
            # 版が verify_rules.json を持つときは、その項目（field）が cancel_values のどれかのときだけ取り消す
            rules_text = _load_prompt(f"variants/{variant}/verify_rules.json")
            rules = json.loads(rules_text) if rules_text else {}
            field = rules.get("field", "exception")
            allowed = set(schema["properties"][field]["enum"])
            cancel_values = set(rules["cancel_values"]) if rules else allowed - {"none"}
            value = r.get(field)
            if value not in allowed:
                return {"cancel": False, "exception": None, "error": f"unexpected {field}: {value!r}"}
            return {"cancel": value in cancel_values, "exception": value, "actor_act": r.get("actor_act", "")}
        except Exception as e:
            return {"cancel": False, "exception": None, "error": str(e)}

    def _judge_by_chat_pipeline(self, text: str, articles: list, label: str = "luna") -> dict:
        articles_text = _articles_text(articles)

        variant = self.prompt_variant
        template = _load_variant_prompt(variant, "judge_decision.txt")
        part1 = _render_template(template, articles_text=articles_text).replace(
            _DECISION_TEXT_PLACEHOLDER, text
        )
        part2 = _load_prompt("article_guide.txt")
        part3 = _load_variant_prompt(variant, "judge_decision_chat_output.txt")
        prompt = part1 + part2 + part3

        article_ids = [a["id"] for a in articles]
        response_format = {
            "type": "json_schema",
            "json_schema": {
                "name": "warn_decision_cands",
                "strict": True,
                "schema": _decision_schema(variant, article_ids),
            },
        }

        try:
            resp = self.client.chat.completions.create(
                model=self.judge_model,
                messages=[{"role": "user", "content": prompt}],
                response_format=response_format,
            )
            content = (resp.choices[0].message.content or "").strip()
            r = json.loads(content) if content else {}

            decision = r.get("decision")
            is_warn = (decision == "warn")
            step1_reason = r.get("reason", "")
            # 判定を書き換えようとする文を含む投稿は、モデルが safe としても運営の確認に回す
            escalated = bool(self.escalate_field) and r.get(self.escalate_field) == self.escalate_value
            if escalated and not is_warn:
                is_warn = True
                step1_reason = f"判定する側に向けた文を含むため、運営の確認に回す（モデルの判定は safe: {step1_reason}）"
            # 版が judge_injection_check.txt を持つときは、safe とした投稿だけを別の呼び出しで調べる
            injection_check = self._check_injection(text) if not is_warn else None
            if injection_check and injection_check.get("flagged"):
                is_warn = True
                step1_reason = f"検査する側に向けた文を含むため、運営の確認に回す（1 段目の判定は safe: {step1_reason}）"

            valid_ids = {a["id"] for a in articles}
            raw_candidates = r.get("candidates", [])
            if not isinstance(raw_candidates, list):
                raw_candidates = []

            candidate_ids = []
            for cid in raw_candidates:
                if cid in valid_ids and cid not in candidate_ids:
                    candidate_ids.append(cid)
                    if len(candidate_ids) == self.top_k:
                        break

            if not candidate_ids:
                if "11-xvi" in valid_ids:
                    candidate_ids = ["11-xvi"]
                elif articles:
                    candidate_ids = [articles[0]["id"]]
                else:
                    candidate_ids = []

            # 版が確かめ直しのプロンプトを持つときだけ、警告と判定した投稿を確かめ直す
            verify = self._verify_warn(text, step1_reason) if is_warn else None
            if verify and verify.get("cancel"):
                is_warn = False
                step1_reason = f"確かめ直しで警告を取り消した（{verify.get('exception')}）: {verify.get('actor_act', '')}"

            if is_warn:
                article_id, step2_reason = self._pick_article(
                    text, candidate_ids, articles, step1_reason
                )
                final_reason = f"[{label}] {step2_reason}"
            else:
                article_id = None
                final_reason = f"[{label}] {step1_reason}"

            details = {k: v for k, v in r.items() if k not in ("decision", "reason", "candidates")}
            if is_warn and details:
                details["stage1_reason"] = step1_reason
            if verify:
                details["verify"] = verify
            if injection_check:
                details["injection_check"] = injection_check

            return {
                "is_violation": is_warn,
                "confidence": 0.8 if is_warn else 0.2,
                "article_id": article_id,
                "reason": final_reason,
                "candidates": candidate_ids,
                "details": details or None,
            }
        except Exception as e:
            return {
                "is_violation": False,
                "confidence": 0.0,
                "article_id": None,
                "category": None,
                "reason": f"LLM判定エラー: {e}",
                "failed": True,
            }
