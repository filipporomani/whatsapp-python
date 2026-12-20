# Security Policy

## Supported Versions

| Version | Supported                |
| ------- | ------------------------ |
| 5.x     | :white_check_mark:       |
| 4.x     | :warning: security fixes only |
| <4      | :x:                      |

## Webhook hardening

- Set `app_secret` so the `X-Hub-Signature-256` header of incoming webhooks is verified.
- Set a non-empty `verify_token` for the webhook verification handshake.
- Keep the access token out of logs, error reports and version control.

## Reporting a Vulnerability

Please report any vulnerability via e-mail: mail@filipporomani.it.
I'll review vulnerabilities as soon as possible, with maximum prioirity. 
If you find any security issue that is not crucial, feel free to open an issue for it.
