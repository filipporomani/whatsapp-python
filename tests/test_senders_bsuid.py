import asyncio

import pytest
from _helpers_net import FakeResp, install_fake, make_async, make_client, patch_request, resp

OK = {"messages": [{"id": "wamid.x"}]}


@pytest.fixture(params=["sync", "async"])
def sender(request, monkeypatch):
    """Return call(name, *a, **kw) -> (sent payload | None)."""
    if request.param == "sync":
        client = make_client()
        calls = patch_request(monkeypatch, resp(200, OK))

        def call(name, *a, **kw):
            getattr(client, name)(*a, **kw)
            return calls[-1][2]["json"] if calls else None

        call.calls = calls
    else:
        client = make_async()
        fake = install_fake(monkeypatch, FakeResp(200, OK))

        def call(name, *a, **kw):
            asyncio.run(getattr(client, name)(*a, **kw))
            return fake.calls[-1][2]["json"] if fake.calls else None

        call.calls = fake.calls
    return call


MEDIA = ["send_image", "send_video", "send_audio", "send_document", "send_sticker"]


@pytest.mark.parametrize("name", MEDIA)
def test_media_to_default_individual(sender, name):
    p = sender(name, "m", "5511")
    assert p["to"] == "5511" and p["recipient_type"] == "individual"
    assert "recipient" not in p


@pytest.mark.parametrize("name", MEDIA)
def test_media_bsuid(sender, name):
    p = sender(name, "m", recipient="US.123")
    assert p["recipient"] == "US.123" and "to" not in p


@pytest.mark.parametrize("name", MEDIA)
def test_media_neither_raises_without_request(sender, name):
    with pytest.raises(ValueError):
        sender(name, "m")
    assert not sender.calls


def test_both_given_to_wins(sender):
    p = sender("send_image", "m", "5511", recipient="US.1")
    assert p["to"] == "5511" and "recipient" not in p


def test_group_recipient_type(sender):
    p = sender("send_image", "m", "grp@g.us", recipient_type="group")
    assert p["recipient_type"] == "group" and p["to"] == "grp@g.us"
    p = sender("send_video", "m", "grp@g.us", recipient_type="group")
    assert p["recipient_type"] == "group"


@pytest.mark.parametrize("name", ["send_image", "send_video", "send_document"])
def test_caption_omitted_when_empty(sender, name):
    kind = name.split("_")[1]
    assert "caption" not in sender(name, "m", "5511")[kind]
    assert "caption" not in sender(name, "m", "5511", caption="")[kind]
    assert sender(name, "m", "5511", caption="hi")[kind]["caption"] == "hi"


@pytest.mark.parametrize("name", ["send_image", "send_video", "send_document"])
def test_caption_limit(sender, name):
    kind = name.split("_")[1]
    assert sender(name, "m", "5511", caption="x" * 1024)[kind]["caption"] == "x" * 1024
    n = len(sender.calls)
    with pytest.raises(ValueError):
        sender(name, "m", "5511", caption="x" * 1025)
    assert len(sender.calls) == n


def test_location_optional_fields(sender):
    p = sender("send_location", "1", "2", recipient_id="5511")
    assert p["location"] == {"latitude": "1", "longitude": "2"}
    p = sender("send_location", "1", "2", "N", "A", "5511")
    assert p["location"]["name"] == "N" and p["location"]["address"] == "A"
    assert p["to"] == "5511" and p["recipient_type"] == "individual"


def test_location_bsuid_and_missing(sender):
    assert sender("send_location", "1", "2", recipient="US.1")["recipient"] == "US.1"
    with pytest.raises(ValueError):
        sender("send_location", "1", "2")


def test_contacts_bsuid_and_to(sender):
    c = [{"name": {"formatted_name": "A"}}]
    p = sender("send_contacts", c, recipient="US.1")
    assert p["recipient"] == "US.1" and p["contacts"] == c
    assert sender("send_contacts", c, "5511")["to"] == "5511"
    with pytest.raises(ValueError):
        sender("send_contacts", c)


def test_template_policy_and_components(sender):
    p = sender("send_template", "t", "5511")
    assert p["template"] == {"name": "t", "language": {"code": "en_US"}}
    p = sender("send_template", "t", "5511", [{"type": "body"}], "it", policy="deterministic")
    assert p["template"]["language"] == {"code": "it", "policy": "deterministic"}
    assert p["template"]["components"] == [{"type": "body"}]


def test_template_bsuid_and_missing(sender):
    p = sender("send_template", "t", recipient="US.1")
    assert p["recipient"] == "US.1" and "to" not in p
    with pytest.raises(ValueError):
        sender("send_template", "t")


def test_custom_json_defaults_and_no_mutation(sender):
    data = {"type": "text", "text": {"body": "x"}}
    p = sender("send_custom_json", data, "5511")
    assert p["messaging_product"] == "whatsapp" and p["to"] == "5511"
    assert data == {"type": "text", "text": {"body": "x"}}


def test_custom_json_recipient_rules(sender):
    p = sender("send_custom_json", {"type": "text"}, recipient="US.1")
    assert p["recipient"] == "US.1" and "to" not in p
    p = sender("send_custom_json", {"type": "text", "to": "9"}, recipient="US.1")
    assert p["to"] == "9" and "recipient" not in p
    p = sender("send_custom_json", {"messaging_product": "x"}, "5511")
    assert p["messaging_product"] == "x"
