"""通知に引用する投稿の本文の表示（Slack の書き方を素の文字に直す）"""
from app_inspect.components.slack_ui import build_violation_alert_blocks
from common.slack_utils import slack_markup_to_plain


def test_link_shows_real_url_not_label():
    text = "参加はこちら → <https://line.me/R/ti/g/example123|line.me/R/ti/g/example123>"
    assert slack_markup_to_plain(text) == "参加はこちら → https://line.me/R/ti/g/example123"
    # 表示の文字と行き先が違うリンクは、行き先を出す
    assert slack_markup_to_plain("<https://evil.example|https://omnicampus.example>") == "https://evil.example"


def test_mentions_channels_and_entities():
    assert slack_markup_to_plain("<@U123> さん") == "@U123 さん"
    assert slack_markup_to_plain("<#C123|general> へ") == "#general へ"
    assert slack_markup_to_plain("<!here> 集合") == "@here 集合"
    assert slack_markup_to_plain("a &lt; b &amp;&amp; c &gt; d") == "a < b && c > d"
    assert slack_markup_to_plain(None) == ""


def test_alert_blocks_quote_post_without_raw_markup():
    blocks = build_violation_alert_blocks(
        author_user_id="U1", author_display="u", origin_channel_id="C1", post_link=None, post_ts=None,
        post_text="参加 → <https://line.me/R/ti/g/x|line.me/R/ti/g/x> &lt;注意&gt;",
        rationale="r", detection_method="Bedrock", confidence=None, guideline_article="11-xiii", categories=None,
        button_value="v",
    )
    quoted = next(b["text"]["text"] for b in blocks if b.get("type") == "section" and "投稿内容" in b.get("text", {}).get("text", ""))
    assert "https://line.me/R/ti/g/x" in quoted
    assert "|" not in quoted
    # 本文の < > は、mrkdwn の書き方として効かないようにエスケープしたまま
    assert "&lt;注意&gt;" in quoted
