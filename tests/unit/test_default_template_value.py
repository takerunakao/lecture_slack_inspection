"""テンプレート DB が無いときの既定のテンプレの選択肢（Slack は空の value を受け付けない）"""
from app_alert.services.actions import _extract_template_selection
from app_inspect.components.slack_ui import DEFAULT_WARNING_TEMPLATE_OPTIONS
from app_remind.components.slack_ui import DEFAULT_REWARN_TEMPLATE_OPTIONS
from common.template_manager import DEFAULT_TEMPLATE_VALUE


def test_fallback_options_have_non_empty_values():
    for label, value in DEFAULT_WARNING_TEMPLATE_OPTIONS + DEFAULT_REWARN_TEMPLATE_OPTIONS:
        assert value, label


def _payload(value):
    return {"state": {"values": {"b": {"a": {"selected_option": {"value": value}}}}}}


def test_default_value_is_treated_as_no_template_page():
    assert _extract_template_selection(_payload(DEFAULT_TEMPLATE_VALUE)) is None
    assert _extract_template_selection(_payload("")) is None
    assert _extract_template_selection(_payload("page-123")) == "page-123"
