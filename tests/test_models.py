import pytest

from whatsapp import Message
from whatsapp.models import (
    BusinessProfile,
    Contact,
    InboundMessage,
    InteractiveReply,
    SendResult,
    StatusUpdate,
    Template,
    parse_business_profile,
    parse_templates,
)


def payload(msg):
    return {"entry": [{"changes": [{"value": {
        "contacts": [{"wa_id": "39333", "profile": {"name": "Ann"}}],
        "messages": [msg]}}]}]}


def base(**kw):
    d = {"id": "wamid.1", "from": "39333", "timestamp": "17", "type": "text"}
    d.update(kw)
    return d


def parse(msg):
    return InboundMessage.from_payload(payload(msg))


def test_text():
    m = parse(base(text={"body": "hi"}))
    assert m.text.body == "hi" and m.id == "wamid.1" and m.from_ == "39333"
    assert m.contact == Contact("39333", "Ann")
    assert m.timestamp == "17" and m.raw["id"] == "wamid.1"


def test_image():
    m = parse(base(type="image", image={"id": "9", "mime_type": "image/jpeg", "sha256": "x", "caption": "c"}))
    assert m.image.id == "9" and m.image.caption == "c" and m.image.mime_type == "image/jpeg"
    assert m.text is None


def test_audio_voice():
    m = parse(base(type="audio", audio={"id": "a", "voice": True}))
    assert m.audio.voice is True


def test_audio_not_voice():
    assert parse(base(type="audio", audio={"id": "a"})).audio.voice is False


def test_document():
    m = parse(base(type="document", document={"id": "d", "filename": "f.pdf"}))
    assert m.document.filename == "f.pdf"


def test_video_sticker():
    assert parse(base(type="video", video={"id": "v"})).video.id == "v"
    assert parse(base(type="sticker", sticker={"id": "s"})).sticker.id == "s"


def test_location():
    m = parse(base(type="location", location={"latitude": 1.5, "longitude": 2.5, "name": "N", "address": "A"}))
    assert (m.location.latitude, m.location.longitude, m.location.name, m.location.address) == (1.5, 2.5, "N", "A")


def test_reaction():
    m = parse(base(type="reaction", reaction={"message_id": "w0", "emoji": "👍"}))
    assert m.reaction.message_id == "w0" and m.reaction.emoji == "👍"


def test_button_reply():
    m = parse(base(type="interactive", interactive={"type": "button_reply", "button_reply": {"id": "b1", "title": "Yes"}}))
    assert m.interactive.kind == "button_reply" and m.interactive.id == "b1" and m.interactive.title == "Yes"


def test_list_reply():
    m = parse(base(type="interactive", interactive={"type": "list_reply", "list_reply": {"id": "l1", "title": "T", "description": "D"}}))
    assert m.interactive.kind == "list_reply" and m.interactive.description == "D"


def test_nfm_reply():
    r = InteractiveReply.from_dict({"type": "nfm_reply", "nfm_reply": {"response_json": "{}"}})
    assert r.kind == "nfm_reply" and r.payload_json == "{}"


def test_unknown_type():
    m = parse(base(type="weird", weird={"a": 1}))
    assert m.type == "weird" and m.text is None and m.raw["weird"] == {"a": 1}


def test_missing_keys():
    m = InboundMessage.from_message({})
    assert m.id == "" and m.type == "" and m.contact is None
    assert InboundMessage.from_message({"type": "text"}).text.body == ""


def test_context():
    assert parse(base(text={"body": "x"}, context={"id": "w0"})).context_message_id == "w0"


def test_from_message_contacts():
    m = InboundMessage.from_message(base(text={"body": "x"}), [{"wa_id": "39333", "profile": {"name": "Bo"}}])
    assert m.contact.name == "Bo"


@pytest.mark.parametrize("bad", [None, {}, {"entry": []}, "x", {"entry": [{"changes": [{"value": {}}]}]}])
def test_from_payload_unparseable(bad):
    assert InboundMessage.from_payload(bad) is None


def test_frozen():
    with pytest.raises(Exception):
        parse(base(text={"body": "x"})).id = "z"


def test_send_result():
    r = SendResult.from_dict({"messages": [{"id": "w1"}], "contacts": [{"wa_id": "1"}]})
    assert r.message_ids == ["w1"] and r.contacts == [{"wa_id": "1"}]
    assert SendResult.from_dict({}).message_ids == []
    assert SendResult.from_dict(None).contacts == []


def test_template():
    t = Template.from_dict({"id": "1", "name": "n", "status": "APPROVED", "category": "UTILITY", "language": "it", "components": [{"type": "BODY"}]})
    assert t.name == "n" and t.status == "APPROVED" and t.components == [{"type": "BODY"}]
    assert Template.from_dict({}).components == []


def test_parse_templates():
    ts = parse_templates({"data": [{"name": "a"}, {"name": "b"}]})
    assert [t.name for t in ts] == ["a", "b"]
    assert parse_templates({}) == [] and parse_templates(None) == []


def test_business_profile():
    p = parse_business_profile({"data": [{"about": "A", "email": "e@x", "websites": ["w"], "vertical": "RETAIL", "profile_picture_url": "u"}]})
    assert p.about == "A" and p.websites == ["w"] and p.vertical == "RETAIL" and p.profile_picture_url == "u"
    assert parse_business_profile({}).about is None
    assert BusinessProfile.from_dict({}).websites == []


class _Inst:
    url = "u"
    headers = {}

    def get_message_id(self, d): return "wamid.1"
    def get_message_type(self, d): return "text"
    def get_mobile(self, d): return "39333"
    def get_author(self, d): return "39333"
    def get_message(self, d): return "hi"
    def get_name(self, d): return "Ann"


def test_message_parsed():
    d = payload(base(text={"body": "hi"}))
    m = Message(data=d, instance=_Inst())
    assert m.parsed.text.body == "hi"
    assert m.parsed is m.parsed
    assert m.data is d


def test_message_parsed_none():
    assert Message(data={}, instance=_Inst()).parsed is None
    assert Message(data={"x": 1}, instance=_Inst()).parsed is None


def test_status_update_unchanged():
    s = StatusUpdate.from_dict({"id": "i", "status": "failed"})
    assert s.failed and s.id == "i" and s.errors == []
