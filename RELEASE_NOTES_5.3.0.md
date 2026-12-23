# whatsapp-python 5.3.0

Additive release on top of 5.2.0, with two small behaviour changes listed below.

## New features

- **Flow JSON builder** (`whatsapp.flow_builder`): typed `Flow`, `Screen`, `Form`, components (`TextHeading`, `TextSubheading`, `TextBody`, `TextCaption`, `RichText`, `TextInput`, `TextArea`, `Dropdown`, `RadioButtonsGroup`, `CheckboxGroup`, `DatePicker`, `CalendarPicker`, `OptIn`, `EmbeddedLink`, `Image`, `Footer`, `If`, `Switch`, `Raw`), actions (`Navigate`, `Complete`, `DataExchange`, `UpdateData`, `OpenUrl`) and `ref.data / ref.form / ref.screen` references. `validate()` / `assert_valid()` check only rules the docs state; default Flow JSON version `7.3`. Pass `flow.to_dict()` to `create_flow` / `update_flow_json`.
- **Flow endpoints** (`whatsapp.flows_endpoint`, extra `flows` = `cryptography`): `FlowEndpoint` decrypts Meta's requests (RSA-OAEP SHA-256 + AES-128-GCM), verifies `X-Hub-Signature-256` and the optional `flow_token_signature`, routes `on_init` / `on_back` / `on_data_exchange(screen=...)` / `on_error` handlers (sync or async), answers health checks and error notifications, and encrypts responses. Status codes follow Meta's table: 421 undecryptable, 432 bad signature, 427 invalid Flow token. Helpers `next_screen`, `complete`, `generate_key_pair`, `FlowTokenInvalid`. Handler failures return a generic 500; decrypted payloads, tokens and keys are never logged. `ep.router(path)` gives a FastAPI router.
- **Business public key**: `set_business_public_key(pem)` and `get_business_public_key()` on both clients. A private key is refused before any request is made.
- **`retry_backoff`** is now a real keyword-only constructor option on `WhatsApp` / `AsyncWhatsApp` (5.1.0's notes called it configurable, but it was only an attribute).
- **CI**: coverage report (Python 3.12 job, `coverage.xml` artifact) and a `pip-audit` job.
- Examples: `examples/flow_builder.py`, `examples/flow_endpoint.py`.

## Behaviour changes

- The `version=` constructor argument is now normalised: `"v27.0"`, `"27.0"` and `27.0` all become `"v27.0"`. `""`, `None`, `"abc"`, `"v"` and `"27"` (no minor part) now raise `ValueError`; before, `""` silently used the default. `"latest"` is unchanged.
- `retry_backoff` rejects negative, non-numeric and NaN values.
- A BACK request without an `on_back` handler falls back to the `on_data_exchange` handlers (screen-scoped first, then unscoped) instead of failing.
- A Flow endpoint error notification is recognised when the decrypted `data` holds exactly `error` and `error_message`, as in the docs.

## Verified against the live Cloud API

On the test number, with the 5.3.0 code: `get_business_public_key` (read-only; confirmed the Graph path and the `business_public_key` / `business_public_key_signature_status` fields), and a two-screen Flow built with the builder (text input, dropdown, navigate, complete, Flow JSON version 7.3, the builder default) that Meta accepted with no validation errors; the test Flow was deleted. `pip-audit` reports no known vulnerabilities for the `server` and `redis` extras.

## Not verified live

- `set_business_public_key` (it would replace the key registered for the number) and a real Meta request to a `FlowEndpoint`: the cryptography is tested against requests built exactly as Meta's docs describe, including over a real local server, not against Meta itself.
- Builder rules are limited to what the docs state: the parameter tables for `CalendarPicker` and parts of the option components were incomplete in the fetched docs, so some attributes follow the docs' examples. Screen-id charset, one-footer-per-screen and unique-name rules are not enforced.
- The new `audit` and coverage CI jobs had not run on GitHub Actions when this was written.
