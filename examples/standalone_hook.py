"""Standalone webhook server (FastAPI).

Install: pip install "whatsapp-python[server]"
Run:     uvicorn standalone_hook:app --port 6869   (or: python standalone_hook.py)

Environment variables:
    TOKEN                 Graph API access token
    ID                    Phone number ID
    VERIFY_TOKEN          Any non-empty string, also set in the Meta dashboard
    WHATSAPP_APP_SECRET   Meta app secret, used to verify X-Hub-Signature-256
"""

import logging
import os

from whatsapp import WhatsApp

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)

messenger = WhatsApp(
    token=os.environ["TOKEN"],
    phone_number_id={"main": os.environ["ID"]},
    verify_token=os.environ["VERIFY_TOKEN"],
    app_secret=os.environ.get("WHATSAPP_APP_SECRET"),
    webhook_path="/",
)


@messenger.on_text
def on_text(msg):
    logging.info("Text from %s (%s): %s", msg.sender, msg.name, msg.content)
    msg.reply("Hello World")


@messenger.on_interactive
def on_interactive(msg):
    reply = msg.interactive or {}
    kind = reply.get("type")
    if kind:
        logging.info("Interactive reply %s: %s", reply[kind]["id"], reply[kind]["title"])


@messenger.on_location
def on_location(msg):
    loc = msg.location or {}
    logging.info("Location: %s, %s", loc.get("latitude"), loc.get("longitude"))


def _save_media(kind: str, msg, media: dict | None) -> None:
    if not media:
        return
    url = messenger.query_media_url(media["id"])
    if url is None:
        return
    # download_media only sends the token to Meta-owned hosts; the file
    # extension is derived from the MIME type.
    path = messenger.download_media(url, media["mime_type"])
    logging.info("%s sent %s -> %s", msg.sender, kind, path)


@messenger.on_image
def on_image(msg):
    _save_media("image", msg, msg.image)


@messenger.on_sticker
def on_sticker(msg):
    _save_media("sticker", msg, msg.sticker)


@messenger.on_video
def on_video(msg):
    _save_media("video", msg, msg.video)


@messenger.on_audio
def on_audio(msg):
    _save_media("audio", msg, msg.audio)


@messenger.on_document
def on_document(msg):
    _save_media("document", msg, msg.document)


@messenger.on_status
def on_status(status):
    if status.failed:
        logging.warning("Message %s failed: %s", status.id, status.errors)
    else:
        logging.info("Message %s status: %s", status.id, status.status)


# Mount this in an existing FastAPI app with app.include_router(messenger.router)
app = messenger.app

if __name__ == "__main__":
    messenger.run(host="127.0.0.1", port=6869)
