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

Requires Python 3.10+.

```bash
git clone https://github.com/filipporomani/whatsapp-python.git
cd whatsapp-python
pip install .
```

Docs: [GitHub wiki](https://github.com/filipporomani/whatsapp-python/wiki).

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

Async:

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
- Typed Graph API error handling
- Built-in FastAPI webhook endpoint
- Graph API version discovery with a safe fallback (`v27.0`)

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

Licensed under the [GNU Affero General Public License v3](LICENSE).

[^1]: https://developers.facebook.com/docs/whatsapp/cloud-api
