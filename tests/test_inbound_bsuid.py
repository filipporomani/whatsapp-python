import json
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from tests._helpers_net import resp
from whatsapp import AsyncWhatsApp, WhatsApp
from whatsapp._webhook import split_events
from whatsapp.models import (
    Contact,
    InboundMessage,
    InteractiveReply,
    MediaContent,
    StatusUpdate,
)

BS = "US.111"
META = {"display_phone_number": "1", "phone_number_id": "999"}


def make(**kw):
    args = dict(token="t", phone_number_id={"main": "123"}, update_check=False,
                version="v27.0", verify_token="v", logger=False, debug=False)
    args.update(kw)
    return WhatsApp(**args)


def payload(messages=None, contacts=None, statuses=None, meta=META, field="messages"):
    value = {"messaging_product": "whatsapp", "metadata": meta}
    if contacts is not None:
        value["contacts"] = contacts
    if messages is not None:
        value["messages"] = messages
    if statuses is not None:
        value["statuses"] = statuses
    return {"object": "whatsapp_business_account",
            "entry": [{"id": "e", "changes": [{"field": field, "value": value}]}]}


def bs_text(mid="w1", user=BS, body="hi"):
    return payload(
        [{"from_user_id": user, "id": mid, "timestamp": "1", "type": "text",
          "text": {"body": body}}],
        [{"user_id": user, "profile": {"name": "Ann", "username": "ann_x"}}],
    )


def phone_text(mid="w2"):
    return payload(
        [{"from": "39333", "from_user_id": BS, "id": mid, "timestamp": "1",
          "type": "text", "text": {"body": "yo"}}],
        [{"wa_id": "39333", "user_id": BS, "profile": {"name": "Bob"}}],
    )



# ---- parsers -------------------------------------------------------------
def test_parsers_bsuid_only():
    wa = make()
    d = bs_text()
    assert wa.get_mobile(d) is None
    assert wa.get_author(d) is None
    assert wa.get_user_id(d) == BS
    assert wa.get_username(d) == "ann_x"
    assert wa.get_name(d) == "Ann"
    assert wa.get_message(d) == "hi"
    assert wa.get_phone_number_id(d) == "999"


def test_parsers_phone_user_unchanged():
    wa = make()
    d = phone_text()
    assert wa.get_mobile(d) == "39333" and wa.get_author(d) == "39333"
    assert wa.get_username(d) is None


def test_parsers_never_raise_on_status_and_system():
    wa = make()
    st = payload(statuses=[{"id": "x", "status": "sent"}])
    sysm = payload([{"id": "s", "type": "system", "timestamp": "1",
                     "system": {"body": "b", "type": "user_changed_number"}}])
    for d in (st, sysm, {}, None, {"entry": []}, payload(contacts=[{}])):
        for name in ("get_name", "get_mobile", "get_author", "get_message", "get_message_id",
                     "get_message_type", "get_image", "get_user_id", "get_username",
                     "get_parent_user_id", "get_phone_number_id", "get_group_id",
                     "get_delivery", "get_message_timestamp", "get_reaction"):
            getattr(wa, name)(d)
    assert wa.get_delivery(st) == "sent"
    assert wa.get_message_type(sysm) == "system"


def test_is_message_non_dict_value():
    assert WhatsApp.is_message({"entry": [{"changes": [{"value": None}]}]}) is False
    assert WhatsApp.is_message({"entry": [{"changes": [{"value": "x"}]}]}) is False


def test_parent_and_group_parsers():
    d = payload([{"from_user_id": BS, "from_parent_user_id": "P1", "group_id": "G1",
                  "id": "g", "type": "text", "text": {"body": "a"}, "timestamp": "1"}],
                [{"user_id": BS}])
    assert WhatsApp.get_parent_user_id(d) == "P1"
    assert WhatsApp.get_group_id(d) == "G1"


def test_async_aliases():
    a = AsyncWhatsApp(token="t", phone_number_id={"m": "1"}, update_check=False, logger=False)
    assert a.get_user_id(bs_text()) == BS and a.get_group_id(bs_text()) is None


# ---- split_events ----------------------------------------------------------
def test_split_events_bsuid_contacts_matched():
    msgs = [{"from_user_id": f"U{i}", "id": f"m{i}", "type": "text", "timestamp": "1",
             "text": {"body": "x"}} for i in range(3)]
    cons = [{"user_id": f"U{i}", "profile": {"name": f"N{i}"}} for i in range(3)]
    out = list(split_events(payload(msgs, cons)))
    for i, (kind, p) in enumerate(out):
        assert kind == "message"
        assert p["entry"][0]["changes"][0]["value"]["contacts"] == [cons[i]]


def test_split_events_mixed_contact_types():
    msgs = [
        {"from": "111", "id": "a", "type": "text", "timestamp": "1", "text": {"body": "x"}},
        {"from_user_id": "U2", "id": "b", "type": "text", "timestamp": "1", "text": {"body": "x"}},
    ]
    cons = [{"wa_id": "111", "user_id": "U1"}, {"user_id": "U2"}]
    out = list(split_events(payload(msgs, cons)))
    assert [p["entry"][0]["changes"][0]["value"]["contacts"] for _, p in out] == [
        [cons[0]], [cons[1]]]


def test_split_events_no_match_keeps_all_contacts():
    msgs = [{"from_user_id": "Z", "id": "a", "type": "text", "timestamp": "1",
             "text": {"body": "x"}}]
    cons = [{"user_id": "U1"}, {"user_id": "U2"}]
    (_, p), = split_events(payload(msgs, cons))
    assert p["entry"][0]["changes"][0]["value"]["contacts"] == cons


def test_split_events_never_none_equals_none():
    msgs = [{"id": "a", "type": "system", "timestamp": "1", "system": {"body": "b"}}]
    cons = [{"user_id": "U1"}, {"user_id": "U2"}]
    (_, p), = split_events(payload(msgs, cons))
    assert p["entry"][0]["changes"][0]["value"]["contacts"] == cons


# ---- Message attributes & replies -----------------------------------------
def test_message_attributes_bsuid():
    m = make().create_message(data=bs_text())
    assert (m.user_id, m.username, m.phone_number_id, m.group_id) == (BS, "ann_x", "999", None)
    assert m.to == "" and m.name == "Ann" and m.content == "hi"


def test_message_attributes_absent():
    m = make().create_message(data=payload(statuses=[{"id": "x", "status": "sent"}], meta={}))
    assert m.user_id is None and m.phone_number_id is None and m.group_id is None


def test_reply_bsuid_uses_recipient_and_metadata_number():
    wa = make()
    m = wa.create_message(data=bs_text())
    with patch("requests.Session.request", return_value=resp(200, {"ok": 1})) as rq:
        assert m.reply("hello") == {"ok": 1}
    body = rq.call_args.kwargs["json"]
    assert body["recipient"] == BS and "to" not in body
    assert body["recipient_type"] == "individual"
    assert rq.call_args.args[1].endswith("/v27.0/999/messages")


def test_reply_phone_user_posts_to_phone():
    m = make().create_message(data=phone_text())
    with patch("requests.Session.request", return_value=resp(200, {})) as rq:
        m.reply("x")
    body = rq.call_args.kwargs["json"]
    assert body["to"] == "39333" and "recipient" not in body


def test_reply_default_url_without_metadata():
    d = phone_text()
    del d["entry"][0]["changes"][0]["value"]["metadata"]
    wa = make()
    m = wa.create_message(data=d)
    assert m.phone_number_id is None
    with patch("requests.Session.request", return_value=resp(200, {})) as rq:
        m.reply("x")
    assert rq.call_args.args[1] == wa.url


def test_react_and_mark_read_use_metadata_number():
    m = make().create_message(data=bs_text())
    with patch("requests.Session.request", return_value=resp(200, {})) as rq:
        m.react("👍")
        body = rq.call_args.kwargs["json"]
        assert body["recipient"] == BS and body["reaction"]["emoji"] == "👍"
        assert "/999/" in rq.call_args.args[1]
        m.mark_as_read()
        assert "/999/" in rq.call_args.args[1]
        m.show_typing()
        assert rq.call_args.kwargs["json"]["typing_indicator"] == {"type": "text"}
        assert "/999/" in rq.call_args.args[1]


def test_group_reply_addresses_group():
    d = payload([{"from": "39333", "from_user_id": BS, "group_id": "G9", "id": "g1",
                  "type": "text", "timestamp": "1", "text": {"body": "a"}}],
                [{"wa_id": "39333", "user_id": BS}])
    m = make().create_message(data=d)
    assert m.group_id == "G9"
    with patch("requests.Session.request", return_value=resp(200, {})) as rq:
        m.reply("x")
    body = rq.call_args.kwargs["json"]
    assert body["to"] == "G9" and body["recipient_type"] == "group"


def test_reply_without_addressing_raises_not_none_string():
    d = payload([{"id": "s", "type": "system", "timestamp": "1", "system": {"body": "b"}}])
    m = make().create_message(data=d)
    with patch("requests.Session.request", return_value=resp(200, {})) as rq:
        with pytest.raises(ValueError):
            m.reply("x")
    rq.assert_not_called()


def test_send_explicit_to_unchanged():
    m = make().create_message(content="hey", to="39000")
    with patch("requests.Session.request", return_value=resp(200, {})) as rq:
        m.send()
    body = rq.call_args.kwargs["json"]
    assert body["to"] == "39000" and body["text"]["body"] == "hey"
    assert rq.call_args.args[1].endswith("/123/messages")


def test_send_with_recipient_keyword():
    m = make().create_message(content="hey", recipient=BS)
    with patch("requests.Session.request", return_value=resp(200, {})) as rq:
        m.send()
    body = rq.call_args.kwargs["json"]
    assert body["recipient"] == BS and "to" not in body


# ---- models ---------------------------------------------------------------
def test_contact_model_username():
    c = Contact.from_dict({"user_id": BS, "parent_user_id": "P",
                           "profile": {"name": "A", "username": "u"}})
    assert (c.wa_id, c.user_id, c.username, c.parent_user_id, c.name) == (None, BS, "u", "P", "A")


def test_inbound_bsuid_message_model():
    im = InboundMessage.from_payload(bs_text())
    assert im.from_ is None and im.from_user_id == BS
    assert im.contact.username == "ann_x"


def test_inbound_contact_fallback_sole_contact():
    d = payload([{"from": "1", "id": "a", "type": "text", "timestamp": "1",
                  "text": {"body": "x"}}], [{"wa_id": "2", "profile": {"name": "Z"}}])
    assert InboundMessage.from_payload(d).contact.name == "Z"


def test_model_button_order_system_unsupported_contacts():
    def one(m):
        return InboundMessage.from_message({"id": "i", "timestamp": "1", **m}, None)

    b = one({"type": "button", "button": {"payload": "P", "text": "T"}})
    assert (b.button.payload, b.button.text) == ("P", "T")
    o = one({"type": "order", "order": {"catalog_id": "c", "text": "t",
                                          "product_items": [{"product_retailer_id": "r"}]}})
    assert o.order.catalog_id == "c" and len(o.order.product_items) == 1
    s = one({"type": "system", "system": {"body": "b", "type": "user_changed_number",
                                           "new_wa_id": "55"}})
    assert s.system.new_wa_id == "55" and s.system.type == "user_changed_number"
    u = one({"type": "unsupported", "unsupported": {"type": "poll"},
             "errors": [{"code": 131051}]})
    assert u.unsupported == {"type": "poll"} and u.errors[0]["code"] == 131051
    c = one({"type": "contacts", "contacts": [{"name": {"formatted_name": "X"}}]})
    assert c.contacts[0]["name"]["formatted_name"] == "X"


def test_model_referral_and_forwarded():
    im = InboundMessage.from_message({
        "id": "i", "type": "text", "text": {"body": "x"},
        "context": {"forwarded": True},
        "referral": {"source_url": "u", "ctwa_clid": "c", "welcome_message": {"text": "hi"}},
    })
    assert im.forwarded and not im.frequently_forwarded
    assert im.referral.ctwa_clid == "c" and im.referral.welcome_message == "hi"


def test_model_interactive_product_and_media_url():
    r = InteractiveReply.from_dict({"type": "product",
                                    "product": {"product_retailer_id": "R1"}})
    assert r.id == "R1" and r.retailer_id == "R1"
    m = MediaContent.from_dict({"id": "1", "url": "http://u", "animated": True})
    assert m.url == "http://u" and m.animated is True


def test_model_from_dict_never_raises():
    assert InboundMessage.from_message(None).id == ""
    assert InboundMessage.from_message({"type": "order", "order": 5, "context": 3}).order
    assert StatusUpdate.from_dict(None).id == ""


def test_status_update_new_fields():
    s = StatusUpdate.from_dict({"id": "i", "status": "sent", "recipient_user_id": BS,
                                "biz_opaque_callback_data": "cb", "recipient_type": "group",
                                "recipient_participant_id": "p", "group_id": "G"})
    assert s.recipient_id is None and s.recipient_user_id == BS
    assert s.biz_opaque_callback_data == "cb" and s.group_id == "G"


# ---- server ---------------------------------------------------------------
def test_server_bsuid_message_delivered_and_deduped():
    wa = make()
    got = []
    wa.on_message(lambda m: got.append((m.id, m.user_id)))
    c = TestClient(wa.app)
    for _ in range(2):
        assert c.post("/", content=json.dumps(bs_text("dd"))).status_code == 200
    assert got == [("dd", BS)]


def test_server_status_dedupe():
    wa = make()
    got = []
    wa.on_status(lambda s: got.append(s.status))
    c = TestClient(wa.app)

    def st(status):
        return payload(statuses=[{"id": "w", "status": status, "timestamp": "1"}])

    for p in (st("sent"), st("sent"), st("delivered"), st("delivered"), st("read")):
        assert c.post("/", content=json.dumps(p)).status_code == 200
    assert got == ["sent", "delivered", "read"]


def test_server_other_field_events_are_not_deduplicated():
    # No stable id: two identical events can both be legitimate.
    wa = make()
    got = []
    wa.on_event(lambda p: got.append(p))
    c = TestClient(wa.app)
    p = payload(field="message_template_status_update")
    p["entry"][0]["changes"][0]["value"] = {"event": "APPROVED", "message_template_id": 1}
    c.post("/", content=json.dumps(p))
    c.post("/", content=json.dumps(p))
    assert len(got) == 2


def test_server_status_without_id_not_deduped():
    wa = make()
    got = []
    wa.on_status(lambda s: got.append(s))
    c = TestClient(wa.app)
    p = payload(statuses=[{"status": "sent"}])
    c.post("/", content=json.dumps(p))
    c.post("/", content=json.dumps(p))
    assert len(got) == 2


def test_server_system_message_does_not_crash():
    wa = make()
    got = []
    wa.on_message(lambda m: got.append(m.type))
    c = TestClient(wa.app)
    d = payload([{"id": "sys1", "type": "system", "timestamp": "1",
                  "system": {"body": "b", "type": "user_changed_number"}}])
    assert c.post("/", content=json.dumps(d)).status_code == 200
    assert got == ["system"]
