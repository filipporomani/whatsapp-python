"""WhatsApp Flows endpoint: key generation, public-key upload, FastAPI mount.

    pip install "whatsapp-python[flows,server]"
    python examples/flow_endpoint.py keys      # once: writes private.pem / public.pem
    python examples/flow_endpoint.py upload    # once: uploads public.pem to Meta
    uvicorn examples.flow_endpoint:app          # serves POST /flow

All values below are placeholders.
"""

import sys
from pathlib import Path

from fastapi import FastAPI

from whatsapp import WhatsApp
from whatsapp.flows_endpoint import (
    FlowEndpoint,
    FlowRequest,
    complete,
    generate_key_pair,
    next_screen,
)

PRIVATE_KEY = Path("private.pem")
PUBLIC_KEY = Path("public.pem")
PASSPHRASE = "change-me"

wa = WhatsApp(token="YOUR_TOKEN", phone_number_id={"main": "YOUR_PHONE_NUMBER_ID"})  # placeholders

endpoint = FlowEndpoint(
    PRIVATE_KEY if PRIVATE_KEY.exists() else generate_key_pair()[0],  # demo fallback only
    PASSPHRASE if PRIVATE_KEY.exists() else None,
    app_secret="YOUR_APP_SECRET",  # validates X-Hub-Signature-256 and flow_token_signature
)


@endpoint.on_init
def init(req: FlowRequest):
    return next_screen("WELCOME", {"greeting": "Hello!"})


@endpoint.on_data_exchange
async def exchange(req: FlowRequest):
    name = req.data.get("name")
    if not name:
        return next_screen(req.screen or "WELCOME", error_message="Please enter your name")
    return complete(req.flow_token, name=name)


app = FastAPI()
app.include_router(endpoint.router("/flow"))


if __name__ == "__main__":
    if sys.argv[1:] == ["keys"]:
        private, public = generate_key_pair(passphrase=PASSPHRASE)
        PRIVATE_KEY.write_text(private)
        PUBLIC_KEY.write_text(public)
        print("Keep private.pem secret; upload public.pem with the 'upload' command.")
    elif sys.argv[1:] == ["upload"]:
        # Bound on the client by the library; or call whatsapp.ext._flow_keys directly.
        print(wa.set_business_public_key(PUBLIC_KEY.read_text()))
    else:
        print(__doc__)
