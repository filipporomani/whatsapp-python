# whatsapp-python 5.0.0

## Breaking changes

- `update_check` now defaults to `False` (no PyPI call on startup).
- Graph API version is pinned to `DEFAULT_GRAPH_API_VERSION` (`v27.0`) instead of being scraped from Meta's docs. Use `version="latest"` to opt into discovery.
- `debug` now defaults to `False`.
- Webhook verification failure returns **403** (plain text) instead of 200.
- An empty `verify_token` never verifies. Set a non-empty token.
- Webhook deliveries are split per message/status: `other_handler` receives one-event payloads.
- Handlers may be sync or async; sync handlers run in a threadpool.
- `fastapi` and `uvicorn` moved to the `server` extra. `python-dotenv` moved to the `dotenv` extra. `bs4` and `requests_toolbelt` are no longer required.
- `download_media` refuses non-Meta URLs (`ValueError`) and only sends the access token to Meta-owned https hosts.
- The file extension used by `download_media` is derived from the MIME type and sanitised.

- An unknown `sender` key is now used as the phone number id itself; it used to fall back silently to the default number.
- `Handle` always raises. A response that is not a Graph API error (for example an HTML 502 page) used to be returned as if the call had succeeded; it now raises `Handler`.

## Security fixes

- Webhook signatures: set `app_secret` (or `WHATSAPP_APP_SECRET`) to verify `X-Hub-Signature-256`. Invalid signatures return 403.
- Verify-token and signature comparisons are constant-time.
- Unhandled handler errors return a generic 500 (`Internal error`); details go to the log only.
- Graph API calls have timeouts and retry on 429/503 with backoff.
- The access token is never sent to third-party hosts.
- Fixed a file-handle leak in media download.
- Package logs use the `whatsapp` logger instead of the root logger, and never contain phone numbers or message contents.
- The async client honours `HTTP_PROXY` / `HTTPS_PROXY` / `NO_PROXY` like the sync client (it ignored them before).

## New features

- Decorators: `on_text`, `on_image`, `on_video`, `on_audio`, `on_document`, `on_location`, `on_sticker`, `on_reaction`, `on_interactive`, plus `on_message_type(*types)`, `on_message`, `on_event`, `on_verification`.
- `on_status` with the `StatusUpdate` dataclass (delivery/read/failed updates).
- `wa.router` to mount the webhook in an existing FastAPI app; `wa.app` for a standalone app; `wa.run()` to serve it. Path set with `webhook_path`.
- Message de-duplication by message id (`dedupe`, `dedupe_size`), with a custom `dedupe_store` (`begin(key)` / `discard(key)`).
- Template management: `list_templates`, `create_template`, `delete_template`.
- Business profile: `get_business_profile`, `update_business_profile`. Template and profile calls need `business_account_id`.
- `close()` / `aclose()` and context managers (`with` / `async with`).
- `timeout` and `max_retries` constructor arguments.
- `py.typed` marker (PEP 561).
- Typed, additive views over payloads and responses: `InboundMessage`, `SendResult`, `Template`, `BusinessProfile`, `Contact` and the content classes in `whatsapp.models`, `Message.parsed`, `parse_templates`, `parse_business_profile`. Existing methods still return plain dicts.
- Exceptions raised from Graph API errors now also carry `subcode`, `user_message`, `user_title` and `fbtrace_id` when Meta sends them.
- `send_custom_json` no longer mutates the dict you pass in.
- The sync and async senders share one set of payload builders, so they cannot drift apart.
- CI: `.github/workflows/tests.yml` runs pytest on Python 3.10–3.13, plus a `lint` job (ruff and mypy; install with the `lint` extra).

## Upgrade checklist

1. Install with the extras you use: `pip install "whatsapp-python[server]"` for the webhook server, `[dotenv]` for `.env` loading.
2. Set `app_secret` and a non-empty `verify_token`.
3. If you relied on the scraped Graph API version, pass `version="latest"` or pin a version explicitly.
4. If you relied on update checks or debug logs, pass `update_check=True` / `debug=True`.
5. Check any custom `other_handler` code: it now gets one event per call.
6. Check any `download_media` call: URLs must be on Meta-owned hosts.
7. Update monitoring for webhook verification returning 403 instead of 200.
