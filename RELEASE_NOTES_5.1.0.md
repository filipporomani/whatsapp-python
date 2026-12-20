# whatsapp-python 5.1.0

Additive release on top of 5.0.0. No breaking changes to the API.

## License change

From this release the project is licensed under the **Apache License 2.0** (previously AGPL-3.0). Apache-2.0 is permissive, includes an explicit patent grant, and is accepted by most corporate open-source policies. Versions already published under the AGPL remain available under that license for those who obtained them. Attribution to the original `heyoo` project is kept in `NOTICE`.

## New features

- **De-duplication across worker processes**: `RedisDedupe` and `AsyncRedisDedupe` in `whatsapp.dedupe`. Pass one as `dedupe_store=` so the same webhook message is not handled twice when several workers run. `redis` is not a hard dependency: you pass your own client (`pip install "whatsapp-python[redis]"` installs the client). Redis errors fail open (the message is treated as new) and only a warning is logged. See `examples/redis_dedupe.py`.
- The webhook accepts dedupe stores whose `begin` / `discard` are sync **or** async.
- `MemoryDedupe` is now importable from `whatsapp.dedupe` as well.

## Fixes from a function-by-function audit against Meta's docs

Every public function was compared with the official WhatsApp Cloud API documentation. The wire format was already correct; these gaps were closed:

- **Users with a username (BSUID).** Meta omits `from` / `wa_id` for them and expects `recipient` instead of `to`. Parsers no longer raise on missing fields; new `get_user_id`, `get_username`, `get_parent_user_id`, `get_phone_number_id`, `get_group_id`; `Message` has `user_id`, `username`, `group_id`, `phone_number_id`; every sender accepts `recipient=` (and `recipient_type=` for groups); `reply`/`react` never send `to: "None"` any more. Authentication templates must still go to a phone number (Meta error 131062).
- **Replies come from the number that received the message** (`metadata.phone_number_id`), which matters with several numbers.
- **Webhook models** for `button`, `order`, `contacts`, `system`, `unsupported`, `referral` and forwarded context; statuses are de-duplicated; contact matching works for batches that mix phone-number and username users.
- **Media**: correct MIME types for upload (`.3gp` is `video/3gpp`, `.amr` is `audio/amr`), proper extensions on download (`txt`, `mp3`, `doc`, `docx`, ...), `get_media()` returns id/url/mime_type/sha256/file_size, `phone_number_id` option on lookup/delete, async `download_media` handles disk errors like the sync one.
- **Interactive**: `send_flow(mode="draft"|"published")`, image/video/document headers for `send_cta_url`, `send_reply_button` validates Meta's limits before any request, `create_button` no longer sends `"action": null`. `send_call_permission_request` no longer sends `header`/`footer` (Meta does not support them): passing them now raises a `DeprecationWarning`.
- **Senders**: an empty caption is omitted and captions over 1024 characters raise `ValueError`; `send_location` name/address are optional; `send_template(policy=...)`; `recipient_type` is sent consistently; `send_custom_json` adds `messaging_product` when missing.
- **Errors**: 29 more Graph/WhatsApp error codes map to typed exceptions (all subclass the existing categories, nothing was renamed); `error_data.details` is included in the exception details.
- **Templates / profile**: `create_template(parameter_format="NAMED"|"POSITIONAL", message_send_ttl_seconds=..., sub_category=..., library_template_*)` with `components` optional, `list_templates(fields=, before=)`, `delete_template(hsm_ids=[...])`, input validation for `update_business_profile`.
- **Network**: `authorized` now calls a documented GET endpoint and reports `False` only for 401 / codes 190, 0, 104; `Retry-After` is honoured; `retry_backoff` is configurable; `version="latest"` parses Meta's changelog correctly and `"27.0"` is normalised to `"v27.0"`.

Behaviour changes to be aware of: payloads of video, audio, document, location, contacts, template and buttons now include `recipient_type: "individual"`; `send_reply_button` rejects duplicate titles/ids, more than 3 buttons and titles over 20 characters before sending; parsers return `None` instead of raising `KeyError`; other-field webhook events (template status, quality updates) are not de-duplicated because they have no stable id.

Not verified live: sending to a real user with a username (needs such an account), downloading a received media file, the exact name of the inbound `group_id` field (Meta's group pages were not readable), and Meta's documented `recipient` behaviour for every message type.

## Tests and release process

- New end-to-end tests run a real uvicorn server on localhost and send it requests signed exactly like Meta signs them (handshake, HMAC signature, retried deliveries, batched messages, invalid bodies, sync handlers running off the event loop).
- The release workflow now runs ruff, mypy and pytest before publishing, and afterwards installs the released version from PyPI in a clean virtualenv and checks that it imports and exposes the webhook routes. `CONTRIBUTING.md` documents the optional move to PyPI Trusted Publishers.

## Verified against the live Cloud API (5.0.0 code)

Sending text, templates, buttons, CTA links (with an image header), locations, contacts and media (sync and async), media upload/lookup/delete, template create (with named parameters)/list/delete and the business-profile read, re-run on the final 5.1.0 code. The webhook handshake and signed event delivery were exercised through a public tunnel from Meta's dashboard. Download of received media was not verified live.
