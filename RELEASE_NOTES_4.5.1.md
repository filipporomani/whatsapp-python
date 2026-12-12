# whatsapp-python 4.5.1

## Packaging / PyPI discoverability

- Added searchable `keywords` (previously missing on PyPI)
- Richer package description and project URLs (`Repository`, `Documentation`, `Issues`)
- Marked as Production/Stable; cleaned classifiers
- Declared SPDX license (`AGPL-3.0-only`)

## Docs

- README quick start (sync + async)
- Fixed clone / wiki links to `filipporomani/whatsapp-python`
- PyPI version and Python version badges

## Fixes

- Package logging no longer calls `logging.disable()` globally
- Webhook verification returns raw challenge text (`PlainTextResponse`)
- Delivery/read status webhooks are forwarded to `other_handler`
- Safer version comparison for update checks
- Replaced bare `except:` with `except Exception:`

## Install

```bash
pip install -U whatsapp-python==4.5.1
```
