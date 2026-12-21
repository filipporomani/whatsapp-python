from types import SimpleNamespace as NS

from whatsapp import WhatsApp
from whatsapp import filters as f


def _wa():
    return WhatsApp(token="t", phone_number_id={"main": "1"}, version="v27.0", logger=False)


def _payload(msg: dict, contact: dict | None = None) -> dict:
    return {
        "entry": [
            {
                "changes": [
                    {
                        "field": "messages",
                        "value": {
                            "metadata": {"phone_number_id": "1"},
                            "contacts": [contact or {"wa_id": "15551234567", "profile": {"name": "A"}}],
                            "messages": [{"from": "15551234567", "id": "m1", "timestamp": "1", **msg}],
                        },
                    }
                ]
            }
        ]
    }


def _msg(**m):
    return _wa().create_message(data=_payload(m))


def _text(body):
    return _msg(type="text", text={"body": body})


def _button(id_="b1", title="Yes", kind="button_reply"):
    return _msg(type="interactive", interactive={"type": kind, kind: {"id": id_, "title": title}})


def test_types():
    assert f.text(_text("hi")) and not f.image(_text("hi"))
    for name in ("image", "video", "audio", "document", "sticker"):
        m = _msg(type=name, **{name: {"id": "x"}})
        assert getattr(f, name)(m)
        assert not f.text(m)
    assert f.location(_msg(type="location", location={"latitude": 1, "longitude": 2}))
    assert f.reaction(_msg(type="reaction", reaction={"message_id": "x", "emoji": "x"}))
    assert f.interactive(_button())
    assert f.type_("text", "image")(_text("a"))
    assert not f.type_("image")(_text("a"))


def test_button_reply_and_callback_data():
    assert f.button_reply(_button())
    assert f.button_reply(_button(kind="list_reply"))
    assert not f.button_reply(_text("x"))
    assert f.callback_data("b1", "b2")(_button("b2"))
    assert not f.callback_data("zz")(_button("b1"))
    assert not f.callback_data("b1")(_text("b1"))


def test_text_filters():
    m = _text("Hello World")
    assert f.contains("world")(m) and not f.contains("world", ignore_case=False)(m)
    assert f.startswith("hello")(m) and not f.startswith("world")(m)
    assert f.equals("hello world")(m) and not f.equals("hello")(m)
    assert f.regex(r"w\w+d", 0)(m) is False and f.regex(r"w\w+d", __import__("re").I)(m)
    b = _button("opt_1", "Pick me")
    assert f.regex(r"^opt_\d")(b) and f.equals("pick me")(b)
    assert not f.contains("x")(_msg(type="image", image={"id": "1"}))


def test_sender_phone_and_bsuid():
    assert f.sender("15551234567")(_text("a"))
    assert not f.sender("999")(_text("a"))
    m = _wa().create_message(
        data=_payload(
            {"type": "text", "text": {"body": "x"}, "from": None, "from_user_id": "US.abc"},
            contact={"user_id": "US.abc", "profile": {"username": "ada"}},
        )
    )
    assert f.sender("US.abc")(m)
    assert not f.sender("15551234567")(m)


def test_group():
    assert not f.group(_text("a"))
    assert f.group(_msg(type="text", text={"body": "a"}, group_id="G1"))


def test_combinators_and_repr():
    m = _text("hello")
    both = f.text & f.contains("ell")
    assert both(m) and isinstance(both, f.Filter)
    assert (f.image | f.text)(m)
    assert not (~f.text)(m)
    assert (~f.image)(m)
    assert "text" in repr(both) and "contains" in repr(both)
    assert ((lambda x: x.type == "text") & f.text)(m)


def test_never_raises_on_malformed():
    weird = [None, object(), NS(), NS(type=5, content=None), NS(type="interactive", interactive="zz"),
             NS(type="interactive", interactive={"type": "button_reply", "button_reply": 3}),
             NS(type="text", content=object())]
    flts = [f.text, f.image, f.button_reply, f.group, f.regex("a"), f.contains("a"), f.startswith("a"),
            f.equals("a"), f.sender("1"), f.callback_data("1"), f.type_("text"),
            ~f.text, f.text & f.regex("a"), f.text | f.regex("a")]
    for w in weird:
        for fl in flts:
            assert fl(w) in (True, False)
    boom = f.Filter(lambda m: 1 / 0)
    assert boom(None) is False and (~boom)(None) is True


def test_malformed_payload_message():
    m = _wa().create_message(data={"garbage": 1})
    for fl in (f.text, f.regex("a"), f.sender("1"), f.group, f.button_reply):
        assert fl(m) in (True, False)
