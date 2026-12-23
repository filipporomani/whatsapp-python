"""WhatsApp Flows endpoint (data exchange): decrypt, dispatch, encrypt.

Requires the optional ``cryptography`` package (``pip install
"whatsapp-python[flows]"``); ``import whatsapp`` never needs it.

REFERENCE: https://developers.facebook.com/docs/whatsapp/flows/guides/implementingyourflowendpoint
"""

from __future__ import annotations

import asyncio
import base64
import binascii
import hashlib
import hmac
import inspect
import json
import logging
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ._webhook import SIGNATURE_HEADER, verify_signature

_log = logging.getLogger("whatsapp")

_AES_KEY_LEN = 16
_IV_LEN = 16
_TAG_LEN = 16
_NO_CRYPTO = 'pip install "whatsapp-python[flows]"'


def _crypto():
    try:
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import padding, rsa
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    except ImportError as exc:
        raise ImportError(_NO_CRYPTO) from exc
    return hashes, serialization, padding, rsa, AESGCM


class FlowDecryptionError(Exception):
    """The request could not be decrypted (answer HTTP 421)."""


class FlowTokenInvalid(Exception):
    """Raise from a handler (or ``verify_flow_token``) when the Flow token is
    no longer valid. Answered with HTTP 427 and ``{"error_msg": message}``."""

    def __init__(self, message: str = "Flow token is no longer valid"):
        super().__init__(message)
        self.message = message


def generate_key_pair(
    key_size: int = 2048, passphrase: str | bytes | None = None
) -> tuple[str, str]:
    """Return ``(private_pem, public_pem)``; the private key is PKCS8 and
    encrypted with ``passphrase`` when given. Upload only the public one."""
    _, serialization, _, rsa, _ = _crypto()
    key = rsa.generate_private_key(public_exponent=65537, key_size=key_size)
    pw = _to_bytes(passphrase)
    enc: Any = (
        serialization.BestAvailableEncryption(pw) if pw else serialization.NoEncryption()
    )
    private = key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, enc
    ).decode()
    public = (
        key.public_key()
        .public_bytes(
            serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
        )
        .decode()
    )
    return private, public


def _to_bytes(value: str | bytes | None) -> bytes | None:
    if value is None or value == "" or value == b"":
        return None
    return value.encode() if isinstance(value, str) else bytes(value)


def _b64(value: Any) -> bytes:
    if not isinstance(value, str):
        raise FlowDecryptionError("invalid field")
    try:
        return base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise FlowDecryptionError("invalid base64") from exc


def _b64url(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


@dataclass
class FlowRequest:
    """A decrypted Flow request."""

    action: str
    screen: str | None = None
    data: dict[str, Any] = field(default_factory=dict)
    flow_token: str | None = None
    version: str | None = None
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    def __repr__(self) -> str:  # never expose data / token in logs
        return f"FlowRequest(action={self.action!r}, screen={self.screen!r})"


def next_screen(
    screen: str, data: dict[str, Any] | None = None, *, error_message: str | None = None
) -> dict[str, Any]:
    """Response that renders ``screen`` with ``data`` (optionally a snackbar error)."""
    payload = dict(data or {})
    if error_message is not None:
        payload["error_message"] = error_message
    return {"screen": screen, "data": payload}


def complete(flow_token: str, **params: Any) -> dict[str, Any]:
    """Final response: closes the Flow; ``params`` go to the completion message webhook."""
    return {
        "screen": "SUCCESS",
        "data": {
            "extension_message_response": {"params": {"flow_token": flow_token, **params}}
        },
    }


Handler = Callable[[FlowRequest], Any]


class FlowEndpoint:
    """Decrypts Flow requests, dispatches them to handlers and encrypts answers.

    ``private_key``: PEM text/bytes or a :class:`pathlib.Path` to a PEM file.
    ``app_secret``: enables ``X-Hub-Signature-256`` validation (HTTP 432 on failure)
    and ``flow_token_signature`` checks. ``verify_flow_token(flow_token)`` may
    return False (HTTP 427) for tokens you no longer accept; sync or async.
    """

    def __init__(
        self,
        private_key: str | bytes | Path,
        passphrase: str | bytes | None = None,
        *,
        app_secret: str | None = None,
        verify_flow_token: Callable[[str], Any] | None = None,
        require_flow_token_signature: bool = False,
    ):
        _, serialization, _, rsa, _ = _crypto()
        if isinstance(private_key, Path):
            private_key = private_key.read_bytes()
        pem = private_key.encode() if isinstance(private_key, str) else bytes(private_key)
        try:
            key = serialization.load_pem_private_key(pem, password=_to_bytes(passphrase))
        except (ValueError, TypeError) as exc:
            raise ValueError("Invalid private key (wrong PEM or passphrase)") from exc
        if not isinstance(key, rsa.RSAPrivateKey):
            raise ValueError("The Flow endpoint private key must be an RSA key")
        self._key = key
        self.app_secret = app_secret
        self.verify_flow_token = verify_flow_token
        self.require_flow_token_signature = require_flow_token_signature
        self._on_init: Handler | None = None
        self._on_back: Handler | None = None
        self._on_error: Handler | None = None
        self._exchange: dict[str | None, Handler] = {}

    # ------------------------------------------------------------ registration

    def on_init(self, fn: Handler) -> Handler:
        self._on_init = fn
        return fn

    def on_back(self, fn: Handler) -> Handler:
        self._on_back = fn
        return fn

    def on_error(self, fn: Handler) -> Handler:
        """Error notifications; the endpoint acknowledges them automatically."""
        self._on_error = fn
        return fn

    def on_data_exchange(self, fn: Handler | None = None, *, screen: str | None = None):
        """``@ep.on_data_exchange`` (fallback) or ``@ep.on_data_exchange(screen="X")``."""

        def register(f: Handler) -> Handler:
            self._exchange[screen] = f
            return f

        return register(fn) if fn is not None else register

    # ------------------------------------------------------------------ crypto

    def decrypt_request(self, body: Mapping[str, Any]) -> tuple[dict[str, Any], bytes, bytes]:
        """Return ``(payload, aes_key, iv)`` or raise :class:`FlowDecryptionError`."""
        hashes, _, padding_, _, AESGCM = _crypto()
        if not isinstance(body, Mapping):
            raise FlowDecryptionError("invalid body")
        enc_key = _b64(body.get("encrypted_aes_key"))
        data = _b64(body.get("encrypted_flow_data"))
        iv = _b64(body.get("initial_vector"))
        if len(iv) != _IV_LEN or len(data) < _TAG_LEN or not enc_key:
            raise FlowDecryptionError("invalid lengths")
        try:
            aes_key = self._key.decrypt(
                enc_key,
                padding_.OAEP(
                    mgf=padding_.MGF1(algorithm=hashes.SHA256()),
                    algorithm=hashes.SHA256(),
                    label=None,
                ),
            )
            if len(aes_key) != _AES_KEY_LEN:
                raise ValueError("bad AES key length")
            plain = AESGCM(aes_key).decrypt(iv, data, None)  # tag is the last 16 bytes
            payload = json.loads(plain.decode("utf-8"))
        except Exception as exc:
            raise FlowDecryptionError("cannot decrypt request") from exc
        if not isinstance(payload, dict):
            raise FlowDecryptionError("payload is not an object")
        return payload, aes_key, iv

    @staticmethod
    def encrypt_response(response: Mapping[str, Any], aes_key: bytes, iv: bytes) -> str:
        """AES-128-GCM with the bit-flipped request IV; base64(ciphertext + tag)."""
        AESGCM = _crypto()[4]
        flipped = bytes(b ^ 0xFF for b in iv)
        out = AESGCM(aes_key).encrypt(flipped, json.dumps(response).encode(), None)
        return base64.b64encode(out).decode()

    # -------------------------------------------------------------- signatures

    def verify_signature(self, raw_body: bytes, header: str | None) -> bool:
        """Constant-time check of ``X-Hub-Signature-256`` with ``app_secret``."""
        return bool(self.app_secret) and verify_signature(self.app_secret or "", raw_body, header)

    def verify_flow_token_signature(self, payload: Mapping[str, Any]) -> bool:
        """Check the ``flow_token_signature`` JWT (HS256, signed with the app secret).

        Absent signature (or no ``app_secret`` configured): accepted unless
        ``require_flow_token_signature`` is set.
        """
        token = payload.get("flow_token_signature")
        if token is None:
            return not self.require_flow_token_signature
        if not self.app_secret:
            return not self.require_flow_token_signature
        try:
            if not isinstance(token, str):
                return False
            head_b, body_b, sig_b = token.split(".")
            header = json.loads(_b64url(head_b))
            claims = json.loads(_b64url(body_b))
            sig = _b64url(sig_b)
            if not isinstance(header, dict) or header.get("alg") != "HS256":
                return False
            expected = hmac.new(
                self.app_secret.encode(), f"{head_b}.{body_b}".encode(), hashlib.sha256
            ).digest()
            if not hmac.compare_digest(expected, sig):
                return False
            sent = payload.get("flow_token")
            got = claims.get("flow_token") if isinstance(claims, dict) else None
            return isinstance(sent, str) and isinstance(got, str) and hmac.compare_digest(
                sent.encode(), got.encode()
            )
        except (ValueError, binascii.Error, UnicodeDecodeError):
            return False

    # --------------------------------------------------------------- dispatch

    @staticmethod
    async def _call(fn: Callable[..., Any], *args: Any) -> Any:
        if inspect.iscoroutinefunction(fn):
            return await fn(*args)
        try:
            from starlette.concurrency import run_in_threadpool

            result = await run_in_threadpool(fn, *args)
        except ImportError:  # pragma: no cover - starlette ships with the server extra
            result = await asyncio.to_thread(fn, *args)
        if inspect.isawaitable(result):
            result = await result
        return result

    async def _respond(self, payload: dict[str, Any]) -> dict[str, Any] | None:
        action = payload.get("action")
        if action == "ping":
            return {"data": {"status": "active"}}
        raw_data = payload.get("data")
        data = raw_data if isinstance(raw_data, dict) else {}
        req = FlowRequest(
            action=str(action),
            screen=payload.get("screen") if isinstance(payload.get("screen"), str) else None,
            data=data,
            flow_token=payload.get("flow_token")
            if isinstance(payload.get("flow_token"), str)
            else None,
            version=payload.get("version") if isinstance(payload.get("version"), str) else None,
            raw=payload,
        )
        if self.verify_flow_token is not None and req.flow_token is not None:
            ok = await self._call(self.verify_flow_token, req.flow_token)
            if not ok:
                raise FlowTokenInvalid()
        if set(data) == {"error", "error_message"}:  # error notification (docs: data holds exactly these)
            if self._on_error is not None:
                try:
                    await self._call(self._on_error, req)
                except FlowTokenInvalid:
                    raise
                except Exception as exc:
                    _log.error("Flow error-notification handler failed (%s)", type(exc).__name__)
            return {"data": {"acknowledged": True}}
        handler: Handler | None
        if action == "INIT":
            handler = self._on_init
        elif action == "BACK":
            # No on_back handler: fall back to the data_exchange handlers (screen-scoped, then unscoped).
            handler = self._on_back or self._exchange.get(req.screen) or self._exchange.get(None)
        elif action == "data_exchange":
            handler = self._exchange.get(req.screen) or self._exchange.get(None)
        else:
            handler = None
        if handler is None:
            _log.error("No Flow handler registered for action %r", req.action[:32])
            return None
        result = await self._call(handler, req)
        return result if isinstance(result, dict) else None

    async def handle(
        self, raw_body: bytes, headers: Mapping[str, str]
    ) -> tuple[int, str, str]:
        """Process one HTTP request: ``(status_code, body_text, content_type)``."""
        json_type = "application/json"
        lowered = {str(k).lower(): v for k, v in headers.items()}
        if self.app_secret and not self.verify_signature(raw_body, lowered.get(SIGNATURE_HEADER)):
            _log.error("Flow request rejected: invalid signature")
            return 432, "{}", json_type
        try:
            body = json.loads(raw_body)
        except ValueError:
            return 400, '{"error":"invalid body"}', json_type
        if not isinstance(body, dict):
            return 400, '{"error":"invalid body"}', json_type
        try:
            payload, aes_key, iv = self.decrypt_request(body)
        except FlowDecryptionError:
            _log.error("Flow request could not be decrypted")
            return 421, "{}", json_type
        if not self.verify_flow_token_signature(payload):
            _log.error("Flow request rejected: invalid flow_token_signature")
            return 432, "{}", json_type
        try:
            response = await self._respond(payload)
        except FlowTokenInvalid as exc:
            return 427, json.dumps({"error_msg": exc.message}), json_type
        except Exception as exc:
            _log.error("Flow handler failed (%s)", type(exc).__name__)
            return 500, "{}", json_type
        if response is None:
            _log.error("Flow handler returned no response dict")
            return 500, "{}", json_type
        try:
            text = self.encrypt_response(response, aes_key, iv)
        except Exception as exc:
            _log.error("Flow response could not be encrypted (%s)", type(exc).__name__)
            return 500, "{}", json_type
        return 200, text, "text/plain"

    def router(self, path: str = "/flow"):
        """FastAPI router with ``POST {path}`` bound to :meth:`handle`."""
        try:
            from fastapi import APIRouter, Request
            from fastapi.responses import PlainTextResponse
        except ImportError as exc:  # pragma: no cover
            raise ImportError('pip install "whatsapp-python[server]"') from exc
        router = APIRouter()

        async def flow_endpoint(request):
            body = await request.body()
            status, text, ctype = await self.handle(body, request.headers)
            return PlainTextResponse(text, status_code=status, media_type=ctype)

        flow_endpoint.__annotations__ = {"request": Request}
        router.add_api_route(path, flow_endpoint, methods=["POST"])
        return router


__all__ = [
    "FlowDecryptionError",
    "FlowEndpoint",
    "FlowRequest",
    "FlowTokenInvalid",
    "complete",
    "generate_key_pair",
    "next_screen",
]
