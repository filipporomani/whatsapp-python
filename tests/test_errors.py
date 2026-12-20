import pytest

from whatsapp.errors import (
    DisplayNameApprovalException,
    Handle,
    MarketingOptOutException,
    TemplateClassificationLimitException,
)


@pytest.mark.parametrize(
    "code,exc",
    [
        (131037, DisplayNameApprovalException),
        (131050, MarketingOptOutException),
        (131064, TemplateClassificationLimitException),
    ],
)
def test_new_error_mappings(code, exc):
    with pytest.raises(exc):
        Handle({"error": {"message": "boom", "code": code}})


def test_unknown_error_falls_back_to_handler():
    from whatsapp.errors import Handler

    with pytest.raises(Handler):
        Handle({"error": {"message": "mystery", "code": 999999}})


def test_handle_keeps_meta_details():
    from whatsapp.errors import InvalidParameterException

    with pytest.raises(InvalidParameterException) as info:
        Handle(
            {
                "error": {
                    "message": "Invalid parameter",
                    "code": 100,
                    "error_subcode": 2388293,
                    "error_user_msg": "Too many variables for this length",
                    "fbtrace_id": "abc",
                }
            }
        )
    details = info.value.args[0]
    assert details["error"] == "Invalid parameter"
    assert details["code"] == 100
    assert details["subcode"] == 2388293
    assert details["user_message"] == "Too many variables for this length"
    assert details["fbtrace_id"] == "abc"


@pytest.mark.parametrize("body", [{"foo": 1}, {}, {"error": "string"}, {"error": {}}])
def test_handle_never_returns_on_unexpected_body(body):
    from whatsapp.errors import Handler

    with pytest.raises(Handler):
        Handle(body)
