"""Slack共通ユーティリティ（Lambda間で共有）"""
import json
import re


def encode_alert_button_value(notion_page_id: str | None, **kwargs) -> str:
    """Slackボタンの value に埋め込むデータをJSON化する。

    Args:
        notion_page_id: Notionページ ID（任意）
        **kwargs: ボタン value に含める任意の追加フィールド

    Note:
        Slack の value フィールドは2000文字制限があるため注意。
    """
    data = kwargs
    if notion_page_id:
        data["notion_page_id"] = notion_page_id
    return json.dumps(data, ensure_ascii=False, separators=(",", ":"))


_SLACK_MARKUP_RE = re.compile(r"<([^<>]+)>")


def slack_markup_to_plain(text: str | None) -> str:
    """Slack のメッセージの書き方（<https://…|表示>、<@U…>、<#C…|名前>、&lt; など）を、読める素の文字に直す。

    通知に投稿の本文を引用するときに使う。リンクは表示用の文字ではなく、実際の URL を出す
    （表示の文字と行き先が違うリンクで、運営をだまさないため）。戻り値はまだエスケープしていないので、
    mrkdwn に入れるときは呼び出し側でエスケープする。
    """
    def repl(m: re.Match) -> str:
        body = m.group(1)
        target, _, label = body.partition("|")
        if target.startswith("@"):
            return f"@{label or target[1:]}"
        if target.startswith("#"):
            return f"#{label or target[1:]}"
        if target.startswith("!"):
            return f"@{label or target[1:]}"
        return target

    plain = _SLACK_MARKUP_RE.sub(repl, text or "")
    return plain.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")
