# whatsapp-python 5.1.0

Additive release on top of 5.0.0. No breaking changes.

## New features

- **De-duplication across worker processes**: `RedisDedupe` and `AsyncRedisDedupe` in `whatsapp.dedupe`. Pass one as `dedupe_store=` so the same webhook message is not handled twice when several workers run. `redis` is not a hard dependency: you pass your own client (`pip install "whatsapp-python[redis]"` installs the client). Redis errors fail open (the message is treated as new) and only a warning is logged. See `examples/redis_dedupe.py`.
- The webhook accepts dedupe stores whose `begin` / `discard` are sync **or** async.
- `MemoryDedupe` is now importable from `whatsapp.dedupe` as well.

## Tests and release process

- New end-to-end tests run a real uvicorn server on localhost and send it requests signed exactly like Meta signs them (handshake, HMAC signature, retried deliveries, batched messages, invalid bodies, sync handlers running off the event loop).
- The release workflow now runs ruff, mypy and pytest before publishing, and afterwards installs the released version from PyPI in a clean virtualenv and checks that it imports and exposes the webhook routes. `CONTRIBUTING.md` documents the optional move to PyPI Trusted Publishers.

## Verified against the live Cloud API (5.0.0 code)

Sending text, templates, buttons, CTA links, locations, contacts and media (sync and async), media upload/lookup/delete, template create/list/delete and the business-profile read. The webhook handshake and signed event delivery were exercised through a public tunnel from Meta's dashboard. Download of received media was not verified live.
