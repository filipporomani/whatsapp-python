<div align="center">
  <img src="https://gist.githubusercontent.com/boywithkeyboard/e8dc5b1810bd29e1d70346ca11d7f09d/raw/7f7eeea482f5047e62944e54182aa26c89cc299a/whatsapp_python.svg" alt="logo" width="128px">
  <h1>whatsapp-python</h1>
  <p>Open-source Python client for the <a href="https://developers.facebook.com/docs/whatsapp/cloud-api">WhatsApp Cloud API</a> (Meta Graph API).<br>Send messages, media, templates, Flows, and handle webhooks — sync or async.<br>Forked from <a href="https://github.com/Neurotech-HQ/heyoo">Neurotech-HQ/heyoo</a>.
  </p>
  <a href="https://pypi.org/project/whatsapp-python/"><img src="https://img.shields.io/pypi/v/whatsapp-python.svg?style=flat-square" alt="PyPI version"></a>
  <a href="https://pypi.org/project/whatsapp-python/"><img src="https://img.shields.io/pypi/pyversions/whatsapp-python.svg?style=flat-square" alt="Python versions"></a>
  <img src="https://img.shields.io/badge/made%20in-italy-008751.svg?style=flat-square" alt="Made in Italy">
  <a href="https://pepy.tech/project/whatsapp-python"><img src="https://static.pepy.tech/personalized-badge/whatsapp-python?period=total&units=none&left_color=grey&right_color=blue&left_text=Downloads" alt="Downloads"></a>
  <a href="https://pepy.tech/project/whatsapp-python"><img src="https://pepy.tech/badge/whatsapp-python/month" alt="Monthly Downloads"></a>
</div>

## Installation

```bash
pip install whatsapp-python
```

Optional extras:

- `server`: FastAPI + uvicorn, needed for the webhook server (`pip install "whatsapp-python[server]"`)
- `dotenv`: python-dotenv, for loading `.env` files in the examples (`pip install "whatsapp-python[dotenv]"`)
- `test`: pytest, httpx and the server dependencies (`pip install -e ".[test]"`)
- `lint`: ruff, mypy and type stubs (`pip install -e ".[lint]"`)
- `all`: `server` + `dotenv`

Requires Python 3.10+.

```bash
git clone https://github.com/filipporomani/whatsapp-python.git
cd whatsapp-python
pip install ".[server]"
```

Docs: [GitHub wiki](https://github.com/filipporomani/whatsapp-python/wiki). What changed in 5.0: [RELEASE_NOTES_5.0.0.md](RELEASE_NOTES_5.0.0.md).

## Quick start

```python
from whatsapp import WhatsApp

messenger = WhatsApp(
    token="YOUR_ACCESS_TOKEN",
    phone_number_id={1: "YOUR_PHONE_NUMBER_ID"},
)

messenger.create_message(
    to="15551234567",
    content="Hello from whatsapp-python",
).send(sender=1)
```

Async (all `AsyncWhatsApp` methods are coroutines: use `await`):

```python
import asyncio
from whatsapp import AsyncWhatsApp

async def main():
    app = AsyncWhatsApp(
        token="YOUR_ACCESS_TOKEN",
        phone_number_id={1: "YOUR_PHONE_NUMBER_ID"},
    )
    msg = app.create_message(to="15551234567", content="Hello async")
    print(await msg.send(sender=1))

asyncio.run(main())
```

### Key features
- Sync and async clients (`WhatsApp` / `AsyncWhatsApp`)
- Typed Graph API exceptions (sync and async) carrying error details (`error`, `code`, `subcode`, `user_message`, `fbtrace_id`)
- Typed models in `whatsapp.models` and `Message.parsed` for incoming messages
- The async client honours `HTTP(S)_PROXY` / `NO_PROXY`, like the sync one
- Sync and async share the same payload builders, so both send identical requests
- FastAPI webhook router (`wa.router`, `wa.app`) with signature verification
- Graph API version pinned to `v27.0` by default (`version="latest"` opts into discovery from Meta's docs)
- Timeouts and retries on throttling (429/503)

### Supported WhatsApp Cloud API features
- Text, reply, react, mark-as-read (optional typing indicator)
- Media: image, audio/voice, video, sticker, document, upload/download
- Location and location-request prompts
- Interactive buttons, lists, and CTA URL buttons
- WhatsApp Flows, catalog, product, and product-list messages
- Address-request and call-permission-request messages
- Template messages and contacts
- Multi-number sending via `phone_number_id` mapping
- Incoming message parsing (including reactions)
- Delivery/read status updates (`on_status`)
- Message template and business-profile management

## Webhook security

Meta sends webhooks to a public URL, so configure both of these:

```python
from whatsapp import WhatsApp

wa = WhatsApp(
    token="YOUR_ACCESS_TOKEN",
    phone_number_id={"main": "YOUR_PHONE_NUMBER_ID"},
    verify_token="a-long-random-string",   # used by the subscription handshake
    app_secret="YOUR_APP_SECRET",          # or set WHATSAPP_APP_SECRET
)
```

- `app_secret` (or the `WHATSAPP_APP_SECRET` environment variable) enables verification of the `X-Hub-Signature-256` header. Requests with an invalid or missing signature get `403`. Without it, a warning is logged and signatures are not checked.
- `verify_token` must be non-empty. The handshake compares it in constant time; an empty token never verifies and returns `403`.
- Errors in your handlers return a generic `500 Internal error`; details are only logged.

## Deduplication with several workers

`dedupe=True` keeps seen message ids in memory, so with several worker processes the same message can be handled twice. Share the state through Redis (install with `pip install "whatsapp-python[redis]"`):

```python
import redis
from whatsapp import WhatsApp
from whatsapp.dedupe import RedisDedupe

wa = WhatsApp(..., dedupe_store=RedisDedupe(redis.Redis.from_url("redis://localhost:6379/0"), ttl=86400))
```

- Keys are stored with `SET NX EX`, prefixed by `whatsapp:dedupe:` (configurable with `prefix=`).
- Use `AsyncRedisDedupe` with a `redis.asyncio` client in async apps.
- Fail-open: if Redis is unreachable a warning is logged and the message is processed.
- If your handler raises, the key is discarded so Meta's retry is processed.

## Handlers and decorators

Register handlers with decorators. Each one can be sync or async.

```python
@wa.on_text
def on_text(msg):              # msg is a Message
    msg.reply("Thanks!")

@wa.on_image
def on_image(msg):
    print(msg.image)           # dict with id, mime_type, ...

@wa.on_status
def on_status(status):         # status is a StatusUpdate
    if status.failed:
        print(status.id, status.errors)

@wa.on_event
def on_event(payload):         # every event, after the handlers above
    ...
```

- `on_text`, `on_image`, `on_video`, `on_audio`, `on_document`, `on_location`, `on_sticker`, `on_reaction`, `on_interactive`: message handlers for one type.
- `on_message_type("text", "image", ...)`: one handler for several types.
- `on_message(fn)`: handler for every incoming message.
- `on_status(fn)`: delivery, read and failed status updates (`StatusUpdate`, with `.failed`).
- `on_event(fn)`: catch-all. Receives the `Message` for messages and the raw payload dict for statuses and other events.
- `on_verification(fn)`: called with the challenge (or `False` when verification fails).

Each webhook delivery is split into one event per message or status, so handlers always see a single event.

Duplicate deliveries are skipped by message id (Meta retries when it does not get a fast 2xx). The default store is in memory (`dedupe=True`, `dedupe_size=2048`). To share state across workers, pass your own `dedupe_store` with `begin(key) -> bool` and `discard(key)` methods, for example backed by Redis.

## Mounting in an existing FastAPI app

Use the router to add the WhatsApp webhook to an app you already have:

```python
from fastapi import FastAPI
from whatsapp import WhatsApp

wa = WhatsApp(
    token="YOUR_ACCESS_TOKEN",
    phone_number_id={"main": "YOUR_PHONE_NUMBER_ID"},
    verify_token="a-long-random-string",
    app_secret="YOUR_APP_SECRET",
    webhook_path="/whatsapp/webhook",
)

app = FastAPI()
app.include_router(wa.router)
```

For a standalone server, use `wa.app` or `wa.run(host="0.0.0.0", port=8000)` (requires the `server` extra). The webhook path defaults to `/`.

## Templates and business profile

Template and profile calls need the WhatsApp Business Account ID:

```python
wa = WhatsApp(
    token="YOUR_ACCESS_TOKEN",
    phone_number_id={"main": "YOUR_PHONE_NUMBER_ID"},
    business_account_id="YOUR_WABA_ID",
)

wa.list_templates(status="APPROVED")
wa.create_template(
    name="order_update",
    category="UTILITY",
    language="en_US",
    components=[{"type": "BODY", "text": "Your order {{1}} has shipped."}],
)
wa.delete_template(name="order_update")

wa.get_business_profile()
wa.update_business_profile(about="Open 9–18, Mon–Fri")
```

`update_business_profile` needs at least one field. Pass `sender=` to pick a phone number from the `phone_number_id` mapping.

## Error handling

Graph API errors raise typed exceptions from `whatsapp.errors`, in both the sync and async clients:

```python
from whatsapp.errors import ThrottlingException, ExpiredTokenException, Handler

try:
    wa.create_message(to="15551234567", content="Hi").send(sender="main")
except ThrottlingException as e:
    print(e.args[0])           # {'error': ..., 'code': ..., 'subcode': ..., ...}
except ExpiredTokenException:
    ...
except Handler as e:           # unmapped code, or a body that is not a Graph API error
    print(e.error)
```

The first argument of every exception is a dict with `error` and `code`, plus `subcode`, `user_title`, `user_message` and `fbtrace_id` when Meta sends them. A response that does not look like a Graph API error (for example an HTML page from a proxy) raises `Handler` instead of being returned as success.

## Users with a username (BSUID)

When a WhatsApp user adopts a username, Meta omits their phone number from webhooks. `Message.user_id` holds their business-scoped user id and every sender accepts `recipient=` instead of a phone number:

```python
@wa.on_text
def handle(msg):
    msg.reply("Hi!")          # works with a phone number or a BSUID
wa.send_template("hello_world", recipient="US.1234567890")   # no recipient_id needed
```

Authentication templates must still be sent to a phone number.

## Typed models

`whatsapp.models` has frozen dataclasses (`InboundMessage`, `StatusUpdate`, `SendResult`, `Template`, `BusinessProfile`, ...). `Message.parsed` gives the typed view of an incoming message:

```python
@wa.on_message
def handle(msg):
    m = msg.parsed             # InboundMessage or None
    if m and m.type == "text":
        print(m.from_, m.text.body)
```

## Timeouts and retries

```python
wa = WhatsApp(token=..., phone_number_id=..., timeout=10.0, max_retries=3)
```

- `timeout` (default 30 seconds) applies to each Graph API request.
- `max_retries` (default 2) is the number of retries on HTTP 429 and 503, with backoff that honours `Retry-After`.

Close the client when you are done, or use it as a context manager:

```python
with WhatsApp(token=..., phone_number_id=...) as wa:
    wa.create_message(to="15551234567", content="Hi").send(sender=1)

async def main():
    async with AsyncWhatsApp(token=..., phone_number_id=...) as wa:
        ...
```

Use `await wa.aclose()` on `AsyncWhatsApp` instead of `close()` when you are done with it.

## Development

```bash
pip install -e '.[test,lint]'
pytest
ruff check whatsapp tests examples
mypy
```

CI runs pytest on Python 3.10–3.13 plus lint.

## Obtaining WhatsApp API credentials

Create a Meta/Facebook Business account and a WhatsApp Business account, then create a system user token and phone number ID in the [Meta Developer Portal](https://developers.facebook.com/apps/).

> [!TIP]
> Setup walkthrough: [this video](https://youtu.be/d6lNxP2gadA).

## Pricing of the API

Meta bills WhatsApp Cloud API usage directly. Third-party providers can be more expensive; Meta's own pricing is documented in the [WhatsApp pricing docs](https://developers.facebook.com/docs/whatsapp/pricing).

> [!CAUTION]
> A payment method is often required on the WhatsApp Business account. Test numbers are usually free; production numbers may incur charges. You are responsible for any costs from using the API.

> [!TIP]
> Prefer the free test number while developing.

## Migrating from `Neurotech-HQ/heyoo`

*Skip this if it is your first time using the library.*

- Any version >1.1.2 is incompatible with the original `heyoo` library.
- Any version ≤1.1.2 stays compatible with `heyoo`.

For ≤1.1.2: uninstall `heyoo`, install `whatsapp-python==1.1.2`, change imports from `heyoo` to `whatsapp`.

For >1.1.2, messages are objects — update call sites to the new methods.

> [!NOTE]
> Docs for 1.1.2: [wiki/v1.1.2](https://github.com/filipporomani/whatsapp-python/wiki/v1.1.2).

## Contributing

Questions or bugs? [Open an issue](https://github.com/filipporomani/whatsapp-python/issues/new/choose).

Licensed under the [Apache License 2.0](LICENSE). See [NOTICE](NOTICE) for attribution.

[^1]: https://developers.facebook.com/docs/whatsapp/cloud-api
