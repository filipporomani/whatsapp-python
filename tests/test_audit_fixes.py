"""Regression tests for the Graph API documentation audit fixes."""

import asyncio
from unittest.mock import Mock, patch

import pytest
from _helpers_net import FakeResp, install_fake, make_async, make_client, patch_request, resp

import whatsapp.errors as E
from whatsapp import _http
from whatsapp._media_utils import effective_mime, guess_mime, safe_extension
from whatsapp.async_ext._media import get_media as async_get_media
from whatsapp.ext._media import get_media
from whatsapp.graph_api import normalize_graph_api_version, resolve_graph_api_version

GOOD = "https://lookaside.fbsbx.com/whatsapp_business/attachments/?mid=1"


def err(code, **extra):
    return {"error": {"message": "m", "code": code, **extra}}


# ------------------------------------------------------------------ media
@pytest.mark.parametrize(
    "name,mime",
    [
        ("a.aac", "audio/aac"),
        ("a.amr", "audio/amr"),
        ("a.mp3", "audio/mpeg"),
        ("a.m4a", "audio/mp4"),
        ("a.ogg", "audio/ogg"),
        ("a.mp4", "video/mp4"),
        ("a.3gp", "video/3gpp"),
        ("a.3gpp", "video/3gpp"),
        ("a.jpeg", "image/jpeg"),
        ("a.PNG", "image/png"),
        ("a.webp", "image/webp"),
        ("a.pdf", "application/pdf"),
        ("a.doc", "application/msword"),
        ("a.xls", "application/vnd.ms-excel"),
        ("a.txt", "text/plain"),
        ("a.zzqq9", "application/octet-stream"),
    ],
)
def test_guess_mime_table(name, mime):
    assert guess_mime(name) == mime


def test_guess_mime_office_openxml():
    assert guess_mime("a.docx").endswith("wordprocessingml.document")
    assert guess_mime("a.xlsx").endswith("spreadsheetml.sheet")
    assert guess_mime("a.pptx").endswith("presentationml.presentation")


@pytest.mark.parametrize(
    "mime,ext",
    [
        ("text/plain", "txt"),
        ("audio/mpeg", "mp3"),
        ("application/msword", "doc"),
        ("application/vnd.ms-excel", "xls"),
        ("application/vnd.openxmlformats-officedocument.wordprocessingml.document", "docx"),
        ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "xlsx"),
        ("application/vnd.openxmlformats-officedocument.presentationml.presentation", "pptx"),
        ("audio/ogg; codecs=opus", "ogg"),
        ("audio/amr", "amr"),
        ("video/3gpp", "3gp"),
        ("audio/mp4", "m4a"),
    ],
)
def test_safe_extension_mapping(mime, ext):
    assert safe_extension(mime) == ext


@pytest.mark.parametrize("bad", ["../../etc/passwd", "a/b\\c", "image/../x", "x/" + "a" * 40, None, ""])
def test_safe_extension_never_has_separators(bad):
    e = safe_extension(bad)
    assert "/" not in e and "\\" not in e and ".." not in e


def test_effective_mime():
    assert effective_mime("image/jpeg", "image/png; x=1") == "image/png"
    assert effective_mime("image/jpeg", "application/octet-stream") == "image/jpeg"
    assert effective_mime("image/jpeg", None) == "image/jpeg"
    assert effective_mime("image/jpeg", "text/html") == "image/jpeg"


def test_download_uses_response_content_type(monkeypatch, tmp_path):
    patch_request(monkeypatch, resp(200, {}, headers={"Content-Type": "audio/mpeg"}, content=b"zz"))
    out = make_client().download_media(GOOD, "application/octet-stream", str(tmp_path / "f"))
    assert out.endswith("f.mp3") and open(out, "rb").read() == b"zz"


def test_download_async_content_type_and_oserror(monkeypatch, tmp_path):
    install_fake(monkeypatch, FakeResp(200, headers={"Content-Type": "text/plain"}, data=b"hi"))
    out = asyncio.run(make_async().download_media(GOOD, "x/y", str(tmp_path / "f")))
    assert out.endswith("f.txt")
    install_fake(monkeypatch, FakeResp(200, data=b"hi"))
    assert asyncio.run(make_async().download_media(GOOD, "image/png", str(tmp_path / "no" / "dir" / "f"))) is None


def test_download_sync_oserror_returns_none(monkeypatch, tmp_path):
    patch_request(monkeypatch, resp(200, {}, content=b"x"))
    assert make_client().download_media(GOOD, "image/png", str(tmp_path / "no" / "f")) is None


FULL = {"id": "9", "url": "U", "mime_type": "image/jpeg", "sha256": "h", "file_size": 3}


def test_get_media_sync_full_dict_and_param(monkeypatch):
    calls = patch_request(monkeypatch, resp(200, FULL))
    assert get_media(make_client(), "9", phone_number_id="123") == FULL
    assert calls[0][2]["params"] == {"phone_number_id": "123"}
    calls = patch_request(monkeypatch, resp(200, FULL))
    get_media(make_client(), "9")
    assert "params" not in calls[0][2]


def test_get_media_error_raises(monkeypatch):
    patch_request(monkeypatch, resp(400, err(100)))
    with pytest.raises(E.InvalidParameterException):
        get_media(make_client(), "9")


def test_query_media_url_still_returns_string_and_accepts_phone_id(monkeypatch):
    calls = patch_request(monkeypatch, resp(200, FULL))
    assert make_client().query_media_url("9", phone_number_id="55") == "U"
    assert calls[0][2]["params"] == {"phone_number_id": "55"}


def test_delete_media_phone_number_id_sync(monkeypatch):
    calls = patch_request(monkeypatch, resp(200, {"success": True}))
    assert make_client().delete_media("9", phone_number_id="55") == {"success": True}
    assert calls[0][0] == "DELETE" and calls[0][2]["params"] == {"phone_number_id": "55"}


def test_media_async_get_query_delete_params(monkeypatch):
    fs = install_fake(monkeypatch, FakeResp(200, FULL))
    assert asyncio.run(async_get_media(make_async(), "9", "7")) == FULL
    assert fs.calls[0][2]["params"] == {"phone_number_id": "7"}
    fs = install_fake(monkeypatch, FakeResp(200, FULL))
    assert asyncio.run(make_async().query_media_url("9", phone_number_id="7")) == "U"
    fs = install_fake(monkeypatch, FakeResp(200, {"success": True}))
    asyncio.run(make_async().delete_media("9", phone_number_id="7"))
    assert fs.calls[0][0] == "DELETE" and fs.calls[0][2]["params"] == {"phone_number_id": "7"}


# ----------------------------------------------------------------- errors
@pytest.mark.parametrize(
    "code,cls,base",
    [
        (17, E.UserRequestLimitException, E.ThrottlingException),
        (32, E.PageRequestLimitException, E.ThrottlingException),
        (613, E.CustomRateLimitException, E.ThrottlingException),
        (80008, E.WabaCallRateLimitException, E.ThrottlingException),
        (104, E.AccessTokenMissingException, E.AuthException),
        (131030, E.RecipientNotInAllowedListException, Exception),
        (131032, E.SenderNotTestNumberException, Exception),
        (131066, E.MessageNotDeliveredException, E.MetaDeliveryFailureException),
        (1752041, E.DuplicateOnboardingRequestException, Exception),
        (2388019, E.TemplateLimitExceededException, E.TemplateValidationException),
        (2388039, E.TemplateStatusUnchangeableException, E.TemplateValidationException),
        (2388040, E.TemplateCharacterLimitException, E.TemplateValidationException),
        (2388047, E.TemplateHeaderFormatException, E.TemplateValidationException),
        (2388072, E.TemplateBodyFormatException, E.TemplateValidationException),
        (2388073, E.TemplateFooterFormatException, E.TemplateValidationException),
        (2388293, E.TemplateParameterRatioException, E.TemplateValidationException),
        (2388299, E.TemplateEdgeParameterException, E.TemplateValidationException),
        (2494100, E.MaintenanceModeException, E.MaintenanceException),
    ],
)
def test_new_error_codes(code, cls, base):
    assert E.pairings[code] is cls and issubclass(cls, base)
    with pytest.raises(cls):
        E.Handle(err(code))


def test_old_classes_and_aliases_still_exist():
    assert E.pairings[132007] is E.CharacterFormatException is E.PolicyViolationException
    assert E.pairings[131053] is E.MediaLoadFailureException
    assert E.pairings[130429] is E.ThroughputRateLimitException


def test_handle_details_key():
    with pytest.raises(E.InvalidParameterException) as ei:
        E.Handle(err(100, error_data={"messaging_product": "whatsapp", "details": "bad param"}))
    assert ei.value.args[0]["details"] == "bad param"
    assert ei.value.args[0]["code"] == 100 and ei.value.args[0]["error"] == "m"
    with pytest.raises(E.InvalidParameterException) as ei:
        E.Handle(err(100))
    assert "details" not in ei.value.args[0]


def test_handle_unknown_code_still_raises():
    with pytest.raises(E.Handler):
        E.Handle(err(999999))
    with pytest.raises(E.ForbiddenException):
        E.Handle(err(250))


# ------------------------------------------------------------------- http
def test_retry_after_header_honoured(monkeypatch):
    sleeps = []
    monkeypatch.setattr(_http.time, "sleep", sleeps.append)
    patch_request(monkeypatch, resp(429, err(4), headers={"Retry-After": "3"}), resp(200, {"ok": 1}))
    assert make_client().get_business_profile() == {"ok": 1}
    assert sleeps == [3.0]


def test_retry_backoff_default_and_custom(monkeypatch):
    sleeps = []
    monkeypatch.setattr(_http.time, "sleep", sleeps.append)
    patch_request(monkeypatch, resp(503, err(2)), resp(503, err(2)), resp(200, {"ok": 1}))
    make_client().get_business_profile()
    assert sleeps == [0.5, 1.0]
    sleeps.clear()
    patch_request(monkeypatch, resp(503, err(2)), resp(503, err(2)), resp(200, {"ok": 1}))
    c = make_client()
    c.retry_backoff = 2
    c.get_business_profile()
    assert sleeps == [2.0, 4.0]


def test_backoff_helpers():
    assert _http._backoff(1, None) == 1.0
    assert _http._backoff(0, "abc", 0.1) == 0.1
    assert _http._backoff(0, "999") == _http._MAX_BACKOFF
    assert _http._backoff_base(object()) == 0.5
    assert _http._backoff_base(Mock()) == 0.5


def test_async_retry_after(monkeypatch):
    sleeps = []

    async def fake_sleep(d):
        sleeps.append(d)

    monkeypatch.setattr(_http.asyncio, "sleep", fake_sleep)
    install_fake(monkeypatch, FakeResp(429, err(4), headers={"Retry-After": "2"}), FakeResp(200, {"data": []}))
    assert asyncio.run(make_async().list_templates()) == {"data": []}
    assert sleeps == [2.0]


# ------------------------------------------------------------- graph_api
CHANGELOG = (
    "<div>Copy for LLM View as Markdown</div><h1>The latest Graph API version is: "
    "<b>v27.0</b></h1><p>Available Graph API Versions v27.0 v26.0 v25.0 v99.0</p>"
)


def test_latest_parsed_from_changelog_text():
    response = Mock(text=CHANGELOG, raise_for_status=Mock())
    with patch("whatsapp.graph_api.requests.get", return_value=response):
        assert resolve_graph_api_version("latest") == "v27.0"


def test_latest_plain_text_without_v():
    response = Mock(text="The latest Graph API version is: 28.1", raise_for_status=Mock())
    with patch("whatsapp.graph_api.requests.get", return_value=response):
        assert resolve_graph_api_version("latest") == "v28.1"


def test_version_normalisation():
    assert normalize_graph_api_version("27.0") == "v27.0"
    assert resolve_graph_api_version("27.0") == "v27.0"
    assert make_client().base_url.endswith("/v27.0")


# ------------------------------------------------------------- management
def test_create_template_optional_params(monkeypatch):
    calls = patch_request(monkeypatch, resp(200, {"id": "1"}))
    make_client().create_template(
        "n", "UTILITY", "en", parameter_format="named", message_send_ttl_seconds=60,
        sub_category="ORDER_STATUS", library_template_name="lib",
        library_template_button_inputs=[{"type": "URL"}], library_template_body_inputs={"add_contact_number": True},
    )
    body = calls[0][2]["json"]
    assert "components" not in body and body["parameter_format"] == "NAMED"
    assert body["message_send_ttl_seconds"] == 60 and body["sub_category"] == "ORDER_STATUS"
    assert body["library_template_name"] == "lib"
    assert body["library_template_button_inputs"] == [{"type": "URL"}]
    assert body["library_template_body_inputs"] == {"add_contact_number": True}


def test_create_template_invalid_parameter_format_no_request(monkeypatch):
    calls = patch_request(monkeypatch, resp(200, {}))
    with pytest.raises(ValueError):
        make_client().create_template("n", "UTILITY", "en", [], parameter_format="bogus")
    assert calls == []


def test_create_template_async(monkeypatch):
    fs = install_fake(monkeypatch, FakeResp(200, {"id": "1"}))
    asyncio.run(make_async().create_template("n", "UTILITY", "en", [{"type": "BODY"}], parameter_format="POSITIONAL"))
    assert fs.calls[0][2]["json"]["parameter_format"] == "POSITIONAL"
    assert fs.calls[0][2]["json"]["components"] == [{"type": "BODY"}]


def test_list_templates_fields_before_name(monkeypatch):
    calls = patch_request(monkeypatch, resp(200, {"data": []}))
    make_client().list_templates(fields="name,status", before="B", name="x")
    p = calls[0][2]["params"]
    assert p["fields"] == "name,status" and p["before"] == "B" and p["name"] == "x"


def test_list_templates_async_fields(monkeypatch):
    fs = install_fake(monkeypatch, FakeResp(200, {"data": []}))
    asyncio.run(make_async().list_templates(fields="id", before="B"))
    assert fs.calls[0][2]["params"]["fields"] == "id"


def test_delete_template_hsm_ids(monkeypatch):
    calls = patch_request(monkeypatch, resp(200, {"success": True}))
    make_client().delete_template(hsm_ids=[1, "2"])
    assert calls[0][0] == "DELETE" and calls[0][2]["params"] == {"hsm_ids": "[1,2]"}


@pytest.mark.parametrize(
    "kw",
    [
        {"name": "n", "hsm_ids": ["1"]},
        {"hsm_id": "1", "hsm_ids": ["1"]},
        {"hsm_ids": []},
        {"hsm_ids": [str(i) for i in range(101)]},
        {},
    ],
)
def test_delete_template_invalid_no_request(monkeypatch, kw):
    calls = patch_request(monkeypatch, resp(200, {}))
    with pytest.raises(ValueError):
        make_client().delete_template(**kw)
    assert calls == []


def test_delete_template_name_and_async(monkeypatch):
    calls = patch_request(monkeypatch, resp(200, {"success": True}))
    make_client().delete_template("n", "5")
    assert calls[0][2]["params"] == {"name": "n", "hsm_id": "5"}
    fs = install_fake(monkeypatch, FakeResp(200, {"success": True}))
    asyncio.run(make_async().delete_template(hsm_ids=["1", "2"]))
    assert fs.calls[0][2]["params"] == {"hsm_ids": "[1,2]"}
    with pytest.raises(ValueError):
        asyncio.run(make_async().delete_template("n", hsm_ids=["1"]))


@pytest.mark.parametrize(
    "fields",
    [
        {"bogus": 1},
        {"vertical": "NOPE"},
        {"about": ""},
        {"about": "x" * 140},
        {"address": "x" * 257},
        {"description": "x" * 513},
        {"email": "x" * 129},
        {"websites": ["a", "b", "c"]},
        {"websites": ["ftp://x"]},
    ],
)
def test_update_business_profile_validation_no_request(monkeypatch, fields):
    calls = patch_request(monkeypatch, resp(200, {}))
    with pytest.raises(ValueError):
        make_client().update_business_profile(**fields)
    with pytest.raises(ValueError):
        asyncio.run(make_async().update_business_profile(**fields))
    assert calls == []


def test_update_business_profile_valid(monkeypatch):
    calls = patch_request(monkeypatch, resp(200, {"success": True}))
    make_client().update_business_profile(vertical="RETAIL", about="hi", websites=["https://a.b"])
    assert calls[0][2]["json"]["vertical"] == "RETAIL"
    make_client().update_business_profile(vertical="")


# ------------------------------------------------------------- authorized
def test_authorized_uses_fields_id_endpoint(monkeypatch):
    calls = patch_request(monkeypatch, resp(200, {"id": "123"}))
    assert make_client().authorized is True
    m, url, kw = calls[0]
    assert m == "GET" and url.endswith("/v27.0/123") and kw["params"] == {"fields": "id"}


@pytest.mark.parametrize(
    "status,code,expected",
    [
        (401, None, False),
        (400, 190, False),
        (400, 0, False),
        (400, 104, False),
        (403, 10, True),
        (403, 200, True),
        (403, 299, True),
        (400, 100, True),
        (500, 1, True),
    ],
)
def test_authorized_outcomes(monkeypatch, status, code, expected):
    body = {} if code is None else err(code)
    patch_request(monkeypatch, resp(status, body))
    assert make_client().authorized is expected


def test_authorized_non_json_error_body_is_valid_token(monkeypatch):
    patch_request(monkeypatch, resp(502, None, text="<html>bad gateway</html>"))
    assert make_client().authorized is True


def test_async_client_authorized_same_logic(monkeypatch):
    patch_request(monkeypatch, resp(400, err(190)))
    assert make_async().authorized is False
