import asyncio
import json
from unittest.mock import patch

from whatsapp import AsyncWhatsApp, _http


def _client():
    with patch("whatsapp.graph_api.requests.get") as discover:
        discover.side_effect = AssertionError("pinned")
        return AsyncWhatsApp(
            token="t",
            phone_number_id={1: "123"},
            update_check=False,
            version="v27.0",
            logger=False,
            debug=False,
        )


def test_async_send_returns_dict_not_future():
    app = _client()
    msg = app.create_message(to="15550001111", content="hi")

    class Resp:
        status = 200
        headers = {}

        async def text(self):
            return json.dumps({"messages": [{"id": "wamid.1"}]})

        def release(self):
            pass

    calls = []

    class Session:
        closed = False

        async def request(self, method, url, **kw):
            calls.append((method, url, kw))
            return Resp()

    async def fake_enter(self):
        return _http._RetrySession(Session(), 0)

    async def run():
        with patch.object(_http._SessionContext, "__aenter__", fake_enter):
            return await msg.send(sender=1)

    result = asyncio.run(run())
    assert isinstance(result, dict)
    assert result["messages"][0]["id"] == "wamid.1"
    assert calls[0][0] == "POST"
    assert calls[0][2]["json"]["text"]["body"] == "hi"
