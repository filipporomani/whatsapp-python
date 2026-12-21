"""FastAPI webhook server. Imported lazily (fastapi is an optional extra)."""

from __future__ import annotations

import asyncio
import inspect
import json
import logging
from contextlib import asynccontextmanager

try:
    from fastapi import APIRouter, FastAPI, Request
    from fastapi.responses import JSONResponse, PlainTextResponse
    from starlette.concurrency import run_in_threadpool
except ImportError as exc:  # pragma: no cover
    raise ImportError('pip install "whatsapp-python[server]"') from exc

from ._webhook import split_events, tokens_match, verify_signature
from .models import StatusUpdate

_log = logging.getLogger("whatsapp")


async def _invoke(handler, *args):
    if inspect.iscoroutinefunction(handler):
        return await handler(*args)
    result = await run_in_threadpool(handler, *args)
    if inspect.isawaitable(result):
        result = await result
    return result


def _event_key(kind: str, payload: dict) -> str | None:
    """Stable de-duplication key for statuses (None = no dedupe)."""
    try:
        value = payload["entry"][0]["changes"][0]["value"]
        if kind == "status":
            st = value["statuses"][0]
            sid, status = st.get("id"), st.get("status")
            if not sid or not status:
                return None
            part = st.get("recipient_participant_id") or st.get("recipient_participant_user_id") or ""
            return f"status:{sid}:{status}:{part}"
        # Other fields (template status, quality updates, ...) have no stable
        # id, and two identical events can both be legitimate: not de-duplicated.
    except Exception:
        return None
    return None


def build_router(client) -> APIRouter:
    router = APIRouter()
    path = client.webhook_path

    @router.get(path)
    async def verify_endpoint(request: Request):
        params = request.query_params
        mode = params.get("hub.mode")
        if not client.verify_token:
            _log.error("Webhook verification failed - no verify_token configured")
            ok = False
        else:
            ok = tokens_match(client.verify_token, params.get("hub.verify_token"))
            if ok and mode is not None and mode != "subscribe":
                ok = False
        if ok:
            challenge = params.get("hub.challenge") or ""
            await _invoke(client.verification_handler, challenge)
            await _invoke(client.other_handler, challenge)
            return PlainTextResponse(str(challenge))
        _log.error("Webhook verification failed")
        await _invoke(client.verification_handler, False)
        await _invoke(client.other_handler, False)
        return PlainTextResponse("Verification failed", status_code=403)

    @router.post(path)
    async def hook(request: Request):
        body = await request.body()
        if client.app_secret and not verify_signature(
            client.app_secret, body, request.headers.get("x-hub-signature-256")
        ):
            return JSONResponse(
                {"success": False, "error": "Invalid signature"}, status_code=403
            )
        try:
            data = json.loads(body)
        except ValueError:
            data = None
        if not isinstance(data, dict):
            return JSONResponse(
                {"success": False, "error": "Invalid payload"}, status_code=400
            )

        store = client.dedupe_store
        failed = False

        async def release(key):
            if key is not None and store is not None:
                try:
                    res = store.discard(key)
                    if inspect.isawaitable(res):
                        await res
                except Exception:
                    _log.warning("Dedupe discard failed")

        async def run(kind, payload, msg, key) -> bool:
            """Run the handler chain of one event; False on error."""
            try:
                if kind == "message":
                    chosen = None
                    for flt, fn in client._filtered_handlers:
                        if flt(msg):
                            chosen = fn
                            break
                    if chosen is not None:
                        await _invoke(chosen, msg)
                    else:
                        specific = client._type_handlers.get(msg.type)
                        if specific is not None:
                            await _invoke(specific, msg)
                        await _invoke(client.message_handler, msg)
                    await _invoke(client.other_handler, msg)
                elif kind == "status":
                    if client.status_handler is not None:
                        raw = payload["entry"][0]["changes"][0]["value"]["statuses"][0]
                        await _invoke(client.status_handler, StatusUpdate.from_dict(raw))
                    await _invoke(client.other_handler, payload)
                else:
                    await _invoke(client.other_handler, payload)
                return True
            except asyncio.CancelledError:
                await release(key)
                raise
            except Exception:
                await release(key)
                _log.exception("Error handling webhook event (kind=%s)", kind)
                return False

        for kind, payload in split_events(data):
            key = None
            try:
                msg = None
                if kind == "message":
                    msg = client.create_message(data=payload)
                    key = msg.id
                else:
                    key = _event_key(kind, payload)
                if store is not None and key is not None:
                    fresh = store.begin(key)
                    if inspect.isawaitable(fresh):
                        fresh = await fresh
                    if not fresh:
                        key = None
                        continue
                if msg is not None:
                    consumed = client.listeners.dispatch(msg)
                    if consumed and client.listener_consume:
                        continue
            except Exception:
                failed = True
                await release(key)
                _log.exception("Error handling webhook event (kind=%s)", kind)
                continue
            if client.background_handlers:
                task = asyncio.ensure_future(run(kind, payload, msg, key))
                client._bg_tasks.add(task)
                task.add_done_callback(client._bg_tasks.discard)
            elif not await run(kind, payload, msg, key):
                failed = True
        if failed:
            return JSONResponse(
                {"success": False, "error": "Internal error"}, status_code=500
            )
        return {"success": True}

    return router


def build_app(client) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app):
        try:
            yield
        finally:
            # Do not hang shutdown on handlers still waiting for a reply.
            client.listeners.cancel()
            tasks = list(client._bg_tasks)
            for t in tasks:
                t.cancel()
            if tasks:
                await asyncio.gather(*tasks, return_exceptions=True)

    app = FastAPI(lifespan=lifespan)
    app.include_router(client.router)
    return app
