"""
Unofficial Python wrapper for the WhatsApp Cloud API.
"""

from __future__ import annotations

import logging
import os
import threading
from collections.abc import Callable
from typing import Any, Optional, Union

import requests

_log = logging.getLogger("whatsapp")

from ._http import (
    DEFAULT_MAX_RETRIES,
    DEFAULT_RETRY_BACKOFF,
    DEFAULT_TIMEOUT,
    close_async_session,
)
from ._message import AsyncMessage, Message
from ._webhook import MemoryDedupe
from .async_ext._buttons import (
    create_button as async_create_button,
)
from .async_ext._buttons import (
    send_button as async_send_button,
)
from .async_ext._buttons import (
    send_cta_url as async_send_cta_url,
)
from .async_ext._buttons import (
    send_location_request as async_send_location_request,
)
from .async_ext._buttons import (
    send_reply_button as async_send_reply_button,
)
from .async_ext._flow_keys import (
    get_business_public_key as async_get_business_public_key,
)
from .async_ext._flow_keys import (
    set_business_public_key as async_set_business_public_key,
)
from .async_ext._flows import (
    create_flow as async_create_flow,
)
from .async_ext._flows import (
    delete_flow as async_delete_flow,
)
from .async_ext._flows import (
    deprecate_flow as async_deprecate_flow,
)
from .async_ext._flows import (
    download_flow_json as async_download_flow_json,
)
from .async_ext._flows import (
    get_flow as async_get_flow,
)
from .async_ext._flows import (
    get_flow_preview as async_get_flow_preview,
)
from .async_ext._flows import (
    list_flow_assets as async_list_flow_assets,
)
from .async_ext._flows import (
    list_flows as async_list_flows,
)
from .async_ext._flows import (
    migrate_flows as async_migrate_flows,
)
from .async_ext._flows import (
    publish_flow as async_publish_flow,
)
from .async_ext._flows import (
    update_flow_json as async_update_flow_json,
)
from .async_ext._flows import (
    update_flow_metadata as async_update_flow_metadata,
)
from .async_ext._interactive import (
    send_address_message as async_send_address_message,
)
from .async_ext._interactive import (
    send_call_permission_request as async_send_call_permission_request,
)
from .async_ext._interactive import (
    send_catalog_message as async_send_catalog_message,
)
from .async_ext._interactive import (
    send_flow as async_send_flow,
)
from .async_ext._interactive import (
    send_product as async_send_product,
)
from .async_ext._interactive import (
    send_product_list as async_send_product_list,
)
from .async_ext._management import (
    create_template as async_create_template,
)
from .async_ext._management import (
    delete_template as async_delete_template,
)
from .async_ext._management import (
    get_business_profile as async_get_business_profile,
)
from .async_ext._management import (
    list_templates as async_list_templates,
)
from .async_ext._management import (
    update_business_profile as async_update_business_profile,
)
from .async_ext._media import (
    delete_media as async_delete_media,
)
from .async_ext._media import (
    download_media as async_download_media,
)
from .async_ext._media import (
    get_media as async_get_media,
)
from .async_ext._media import (
    query_media_url as async_query_media_url,
)
from .async_ext._media import (
    upload_media as async_upload_media,
)
from .async_ext._message import send_template as async_send_template
from .async_ext._property import authorized as async_authorized
from .async_ext._send_media import (
    send_audio as async_send_audio,
)
from .async_ext._send_media import (
    send_document as async_send_document,
)
from .async_ext._send_media import (
    send_image as async_send_image,
)
from .async_ext._send_media import (
    send_location as async_send_location,
)
from .async_ext._send_media import (
    send_sticker as async_send_sticker,
)
from .async_ext._send_media import (
    send_video as async_send_video,
)
from .async_ext._send_others import (
    send_contacts as async_send_contacts,
)
from .async_ext._send_others import (
    send_custom_json as async_send_custom_json,
)
from .async_ext._static import (
    changed_field as async_changed_field,
)
from .async_ext._static import (
    get_audio as async_get_audio,
)
from .async_ext._static import (
    get_author as async_get_author,
)
from .async_ext._static import (
    get_delivery as async_get_delivery,
)
from .async_ext._static import (
    get_document as async_get_document,
)
from .async_ext._static import (
    get_group_id as async_get_group_id,
)
from .async_ext._static import (
    get_image as async_get_image,
)
from .async_ext._static import (
    get_interactive_response as async_get_interactive_response,
)
from .async_ext._static import (
    get_location as async_get_location,
)
from .async_ext._static import (
    get_message as async_get_message,
)
from .async_ext._static import (
    get_message_id as async_get_message_id,
)
from .async_ext._static import (
    get_message_timestamp as async_get_message_timestamp,
)
from .async_ext._static import (
    get_message_type as async_get_message_type,
)
from .async_ext._static import (
    get_mobile as async_get_mobile,
)
from .async_ext._static import (
    get_name as async_get_name,
)
from .async_ext._static import (
    get_parent_user_id as async_get_parent_user_id,
)
from .async_ext._static import (
    get_phone_number_id as async_get_phone_number_id,
)
from .async_ext._static import (
    get_reaction as async_get_reaction,
)
from .async_ext._static import (
    get_sticker as async_get_sticker,
)
from .async_ext._static import (
    get_user_id as async_get_user_id,
)
from .async_ext._static import (
    get_username as async_get_username,
)
from .async_ext._static import (
    get_video as async_get_video,
)
from .async_ext._static import (
    is_message as async_is_message,
)
from .constants import DEFAULT_GRAPH_API_VERSION, VERSION
from .errors import Handle
from .ext._buttons import (
    create_button,
    send_button,
    send_cta_url,
    send_location_request,
    send_reply_button,
)
from .ext._flow_keys import get_business_public_key, set_business_public_key
from .ext._flows import (
    create_flow,
    delete_flow,
    deprecate_flow,
    download_flow_json,
    get_flow,
    get_flow_preview,
    list_flow_assets,
    list_flows,
    migrate_flows,
    publish_flow,
    update_flow_json,
    update_flow_metadata,
)
from .ext._interactive import (
    send_address_message,
    send_call_permission_request,
    send_catalog_message,
    send_flow,
    send_product,
    send_product_list,
)
from .ext._management import (
    create_template,
    delete_template,
    get_business_profile,
    list_templates,
    update_business_profile,
)
from .ext._media import (
    delete_media,
    download_media,
    get_media,
    query_media_url,
    upload_media,
)
from .ext._message import send_template
from .ext._property import authorized
from .ext._send_media import (
    send_audio,
    send_document,
    send_image,
    send_location,
    send_sticker,
    send_video,
)
from .ext._send_others import send_contacts, send_custom_json
from .ext._static import (
    changed_field,
    get_audio,
    get_author,
    get_delivery,
    get_document,
    get_group_id,
    get_image,
    get_interactive_response,
    get_location,
    get_message,
    get_message_id,
    get_message_timestamp,
    get_message_type,
    get_mobile,
    get_name,
    get_parent_user_id,
    get_phone_number_id,
    get_reaction,
    get_sticker,
    get_user_id,
    get_username,
    get_video,
    is_message,
)
from .filters import Filter
from .graph_api import normalize_graph_api_version, resolve_graph_api_version
from .listeners import ListenerCancelled, ListenerRegistry, ListenerTimeout  # noqa: F401
from .models import (  # noqa: F401
    BusinessProfile,
    Contact,
    InboundMessage,
    InteractiveReply,
    LocationContent,
    MediaContent,
    ReactionContent,
    SendResult,
    StatusUpdate,
    Template,
    TextContent,
    parse_business_profile,
    parse_templates,
)


def _version_tuple(version: str) -> tuple[int, ...]:
    parts: list[int] = []
    for piece in version.split("."):
        digits = "".join(ch for ch in piece if ch.isdigit())
        if not digits:
            break
        parts.append(int(digits))
    return tuple(parts) or (0,)


def _check_package_update(current_version: str) -> None:
    try:
        latest = str(
            requests.get(
                "https://pypi.org/pypi/whatsapp-python/json", timeout=10
            ).json()["info"]["version"]
        )
    except Exception as exc:  # noqa: BLE001
        _log.debug("Skipped package update check: %s", exc)
        return

    if current_version == latest:
        return

    current_t = _version_tuple(current_version)
    latest_t = _version_tuple(latest)
    if current_t >= latest_t:
        return

    if current_t == (0,):
        _log.critical(
            "There was an error while checking for updates, please check for "
            "updates manually. This may be due to the version being a "
            "post-release version (e.g. 1.0.0.post1) or a pre-release version "
            "(e.g. 1.0.0a1). READ THE CHANGELOG BEFORE UPDATING. NEW VERSIONS "
            "MAY BREAK YOUR CODE IF NOT PROPERLY UPDATED."
        )
    else:
        _log.critical(
            "Whatsapp-python is out of date. Please update to the latest "
            "version %s. READ THE CHANGELOG BEFORE UPDATING. NEW VERSIONS MAY "
            "BREAK YOUR CODE IF NOT PROPERLY UPDATED.",
            latest,
        )




def _friendly_import_error(name: str) -> ImportError:
    return ImportError(
        f'{name} is required for the webhook server: '
        'pip install "whatsapp-python[server]"'
    )


class WhatsApp:
    def __init__(
        self,
        token: str = "",
        phone_number_id: dict | str = "",
        logger: bool = True,
        update_check: bool = False,
        verify_token: str = "",
        debug: bool = False,
        version: str = DEFAULT_GRAPH_API_VERSION,
        *,
        app_secret: str | None = None,
        timeout: float = DEFAULT_TIMEOUT,
        max_retries: int = DEFAULT_MAX_RETRIES,
        business_account_id: str | None = None,
        webhook_path: str = "/",
        dedupe: bool = True,
        dedupe_size: int = 2048,
        dedupe_store: Any = None,
        background_handlers: bool = False,
        listener_consume: bool = True,
        retry_backoff: float = DEFAULT_RETRY_BACKOFF,
    ):
        """
        Initialize the WhatsApp object.

        Args:
            token: Token for the WhatsApp Cloud API
            phone_number_id: dict mapping friendly keys to phone number IDs,
                e.g. ``{'main': '123456789'}``
            logger: Enable package logging
            update_check: Check PyPI for updates in a background thread
            verify_token: Verification token used by the webhook challenge
            debug: Enable debug logs
            version: Graph API version (default pinned, or ``"latest"``).
                ``"v27.0"``, ``"27.0"`` and ``27.0`` are all normalised to
                ``"v27.0"``; invalid values raise ``ValueError``
            app_secret: Meta app secret for webhook signatures
                (falls back to ``WHATSAPP_APP_SECRET``)
            timeout: HTTP timeout in seconds
            max_retries: Retries on throttling responses
            retry_backoff: Base delay in seconds for retry backoff
                (``base * 2**attempt``; ``Retry-After`` wins when present).
                Must be a non-negative number (keyword-only)
            business_account_id: WhatsApp Business Account ID (templates/profile)
            webhook_path: Path the webhook is served on
            dedupe: Skip duplicate webhook deliveries
            dedupe_size: Size of the in-memory dedupe store
            dedupe_store: Custom store with ``begin(key)``/``discard(key)``
            background_handlers: Return 200 to Meta immediately and run the
                handlers as background asyncio tasks (needed for handlers that
                wait with ``listen``/``wait_for_reply`` for a long time). Handler
                errors are logged and the event's dedupe key is released so
                Meta's retry can reprocess it. Pending tasks are cancelled on
                app shutdown (lifespan) when the app is built by ``wa.app``.
            listener_consume: A message that resolves a listener is not passed
                to the regular handlers (set False to also run them).
        """
        _log.addHandler(logging.NullHandler())
        if logger is False:
            _log.setLevel(logging.CRITICAL + 1)
        elif debug:
            _log.setLevel(logging.DEBUG)
        else:
            _log.setLevel(logging.INFO)

        if not isinstance(phone_number_id, dict) or not phone_number_id:
            _log.error("phone_number_id must be a non-empty dictionary")
            raise ValueError(
                "phone_number_id must be a non-empty dictionary mapping names "
                "to phone number IDs, e.g. {'main': '123456789'}"
            )
        if not token:
            _log.error("Token not provided")
            raise ValueError("Token not provided but required")

        self.l = phone_number_id
        default_id = phone_number_id[next(iter(phone_number_id))]
        if not default_id:
            raise ValueError("Phone number ID not provided but required")

        self.VERSION = VERSION
        if (
            isinstance(retry_backoff, bool)
            or not isinstance(retry_backoff, (int, float))
            or retry_backoff < 0
            or retry_backoff != retry_backoff
        ):
            raise ValueError("retry_backoff must be a non-negative number")
        self.retry_backoff = retry_backoff
        normalized_version = normalize_graph_api_version(version)
        if normalized_version == "latest":
            self.LATEST = resolve_graph_api_version("latest")
        else:
            self.LATEST = normalized_version

        if update_check is True:
            threading.Thread(
                target=_check_package_update, args=(self.VERSION,), daemon=True
            ).start()

        self.token = token
        self.phone_number_id = default_id
        self.base_url = f"https://graph.facebook.com/{self.LATEST}"
        self.url = f"{self.base_url}/{default_id}/messages"
        self.verify_token = verify_token
        self.timeout = timeout
        self.max_retries = max_retries
        self.app_secret = app_secret or os.environ.get("WHATSAPP_APP_SECRET") or None
        self.business_account_id = business_account_id
        self.webhook_path = webhook_path
        if dedupe_store is not None:
            self.dedupe_store = dedupe_store
        elif dedupe:
            self.dedupe_store = MemoryDedupe(dedupe_size)
        else:
            self.dedupe_store = None
        self._type_handlers: dict = {}
        self._filtered_handlers: list = []
        self.background_handlers = background_handlers
        self.listener_consume = listener_consume
        self.listeners = ListenerRegistry()
        self._bg_tasks: set = set()
        self.status_handler: Callable[..., Any] | None = None
        self._session = None
        self._aio_session = None
        self._app = None
        self._router = None

        async def base(*args):
            pass

        self.message_handler = base
        self.other_handler = base
        self.verification_handler = base
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.token}",
        }

        if not self.app_secret:
            _log.warning(
                "No app_secret configured: webhook signature verification disabled"
            )

    @property
    def router(self):
        if self._router is None:
            try:
                from ._server import build_router
            except ImportError as exc:
                raise _friendly_import_error("fastapi") from exc
            self._router = build_router(self)
        return self._router

    @property
    def app(self):
        if self._app is None:
            try:
                from ._server import build_app
            except ImportError as exc:
                raise _friendly_import_error("fastapi") from exc
            self._app = build_app(self)
        return self._app

    # all the files starting with _ are imported here, and should not be imported directly.

    is_message = staticmethod(is_message)
    get_mobile = staticmethod(get_mobile)
    get_name = staticmethod(get_name)
    get_message = staticmethod(get_message)
    get_message_id = staticmethod(get_message_id)
    get_message_type = staticmethod(get_message_type)
    get_message_timestamp = staticmethod(get_message_timestamp)
    get_audio = staticmethod(get_audio)
    get_delivery = staticmethod(get_delivery)
    get_document = staticmethod(get_document)
    get_image = staticmethod(get_image)
    get_sticker = staticmethod(get_sticker)
    get_interactive_response = staticmethod(get_interactive_response)
    get_location = staticmethod(get_location)
    get_video = staticmethod(get_video)
    get_reaction = staticmethod(get_reaction)
    changed_field = staticmethod(changed_field)
    get_author = staticmethod(get_author)
    get_group_id = staticmethod(get_group_id)
    get_parent_user_id = staticmethod(get_parent_user_id)
    get_phone_number_id = staticmethod(get_phone_number_id)
    get_user_id = staticmethod(get_user_id)
    get_username = staticmethod(get_username)

    send_button = send_button
    create_button = create_button
    send_reply_button = send_reply_button
    send_cta_url = send_cta_url
    send_location_request = send_location_request
    send_flow = send_flow
    send_catalog_message = send_catalog_message
    send_product = send_product
    send_product_list = send_product_list
    send_address_message = send_address_message
    send_call_permission_request = send_call_permission_request
    send_image = send_image
    send_video = send_video
    send_audio = send_audio
    send_location = send_location
    send_sticker = send_sticker
    send_document = send_document
    upload_media = upload_media
    query_media_url = query_media_url
    download_media = download_media
    delete_media = delete_media
    get_media = get_media
    send_template = send_template
    send_custom_json = send_custom_json
    send_contacts = send_contacts
    authorized = property(authorized)

    list_templates = list_templates
    create_template = create_template
    delete_template = delete_template
    get_business_profile = get_business_profile
    update_business_profile = update_business_profile
    create_flow = create_flow
    update_flow_metadata = update_flow_metadata
    update_flow_json = update_flow_json
    list_flows = list_flows
    get_flow = get_flow
    get_flow_preview = get_flow_preview
    list_flow_assets = list_flow_assets
    download_flow_json = download_flow_json
    publish_flow = publish_flow
    deprecate_flow = deprecate_flow
    delete_flow = delete_flow
    migrate_flows = migrate_flows
    get_business_public_key = get_business_public_key
    set_business_public_key = set_business_public_key

    def create_message(self, **kwargs) -> Message:
        """Create a message object (data, content, to, rec_type)."""
        return Message(**kwargs, instance=self)

    def _register(self, attr: str, handler):
        def deco(fn):
            setattr(self, attr, fn)
            return fn

        return deco if handler is None else deco(handler)

    def on_message(
        self,
        handler: Callable[..., Any] | None = None,
        *,
        filters: Callable[[Any], bool] | None = None,
    ):
        """Set the handler for incoming messages (usable as decorator).

        With ``filters`` the handler is added to an ordered list: for each
        message the first handler whose filter matches runs instead of the
        type handler / general message handler. If none matches, the usual
        handlers run.
        """
        if filters is None:
            return self._register("message_handler", handler)

        def deco(fn):
            self._filtered_handlers.append((filters, fn))
            return fn

        return deco if handler is None else deco(handler)

    def _listen_args(self, sender, phone_number_id):
        if sender is not None and not isinstance(sender, (str, int)):
            phone_number_id = phone_number_id or getattr(sender, "phone_number_id", None)
            sender = getattr(sender, "sender", None) or getattr(sender, "user_id", None)
        return (str(sender) if sender is not None else None), phone_number_id

    def listen(
        self,
        sender: Any = None,
        *,
        filters: Callable[[Any], bool] | None = None,
        timeout: float | None = 60.0,
        phone_number_id: str | None = None,
    ) -> Message:
        """Block until ``sender`` (phone, BSUID or Message) sends a matching message.

        Raises :class:`ListenerTimeout` / :class:`ListenerCancelled`.
        """
        user, pid = self._listen_args(sender, phone_number_id)
        flt = filters if filters is None or isinstance(filters, Filter) else Filter(filters)
        lst = self.listeners.register(user, filters=flt, phone_number_id=pid)
        return self.listeners.wait(lst, timeout)

    def cancel_listeners(self, sender: Any = None) -> int:
        """Cancel pending listeners of ``sender`` (all if None)."""
        user, _ = self._listen_args(sender, None)
        return self.listeners.cancel(user)

    def on_event(self, handler: Callable[..., Any] | None = None):
        """Set the handler for other events (usable as decorator)."""
        return self._register("other_handler", handler)

    def on_verification(self, handler: Callable[..., Any] | None = None):
        """Set the handler for verification (usable as decorator)."""
        return self._register("verification_handler", handler)

    def on_status(self, handler: Callable[..., Any] | None = None):
        """Set the handler for delivery/read status updates."""
        return self._register("status_handler", handler)

    def on_message_type(self, *types: str):
        """Decorator registering a handler for specific message types."""

        def deco(fn):
            for t in types:
                self._type_handlers[t] = fn
            return fn

        return deco

    def on_text(self, handler=None):
        d = self.on_message_type("text")
        return d if handler is None else d(handler)

    def on_image(self, handler=None):
        d = self.on_message_type("image")
        return d if handler is None else d(handler)

    def on_video(self, handler=None):
        d = self.on_message_type("video")
        return d if handler is None else d(handler)

    def on_audio(self, handler=None):
        d = self.on_message_type("audio")
        return d if handler is None else d(handler)

    def on_document(self, handler=None):
        d = self.on_message_type("document")
        return d if handler is None else d(handler)

    def on_location(self, handler=None):
        d = self.on_message_type("location")
        return d if handler is None else d(handler)

    def on_sticker(self, handler=None):
        d = self.on_message_type("sticker")
        return d if handler is None else d(handler)

    def on_reaction(self, handler=None):
        d = self.on_message_type("reaction")
        return d if handler is None else d(handler)

    def on_interactive(self, handler=None):
        d = self.on_message_type("interactive")
        return d if handler is None else d(handler)

    def run(self, host: str = "localhost", port: int = 5000, **options):
        try:
            import uvicorn
        except ImportError as exc:
            raise _friendly_import_error("uvicorn") from exc
        uvicorn.run(self.app, host=host, port=port, **options)

    def close(self) -> None:
        if self._session is not None:
            self._session.close()
            self._session = None

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        self.close()
        return False


class AsyncWhatsApp(WhatsApp):
    """Async variant of :class:`WhatsApp` that returns awaitable HTTP calls."""

    is_message = staticmethod(async_is_message)
    get_mobile = staticmethod(async_get_mobile)
    get_name = staticmethod(async_get_name)
    get_message = staticmethod(async_get_message)
    get_message_id = staticmethod(async_get_message_id)
    get_message_type = staticmethod(async_get_message_type)
    get_message_timestamp = staticmethod(async_get_message_timestamp)
    get_audio = staticmethod(async_get_audio)
    get_delivery = staticmethod(async_get_delivery)
    get_document = staticmethod(async_get_document)
    get_image = staticmethod(async_get_image)
    get_sticker = staticmethod(async_get_sticker)
    get_interactive_response = staticmethod(async_get_interactive_response)
    get_location = staticmethod(async_get_location)
    get_video = staticmethod(async_get_video)
    get_reaction = staticmethod(async_get_reaction)
    changed_field = staticmethod(async_changed_field)
    get_author = staticmethod(async_get_author)
    get_group_id = staticmethod(async_get_group_id)
    get_parent_user_id = staticmethod(async_get_parent_user_id)
    get_phone_number_id = staticmethod(async_get_phone_number_id)
    get_user_id = staticmethod(async_get_user_id)
    get_username = staticmethod(async_get_username)

    send_button = async_send_button
    create_button = async_create_button
    send_reply_button = async_send_reply_button
    send_cta_url = async_send_cta_url
    send_location_request = async_send_location_request
    send_flow = async_send_flow
    send_catalog_message = async_send_catalog_message
    send_product = async_send_product
    send_product_list = async_send_product_list
    send_address_message = async_send_address_message
    send_call_permission_request = async_send_call_permission_request
    send_image = async_send_image
    send_video = async_send_video
    send_audio = async_send_audio
    send_location = async_send_location
    send_sticker = async_send_sticker
    send_document = async_send_document
    upload_media = async_upload_media
    query_media_url = async_query_media_url
    download_media = async_download_media
    delete_media = async_delete_media
    get_media = async_get_media
    send_template = async_send_template
    send_custom_json = async_send_custom_json
    send_contacts = async_send_contacts
    authorized = property(async_authorized)

    list_templates = async_list_templates
    create_template = async_create_template
    delete_template = async_delete_template
    get_business_profile = async_get_business_profile
    update_business_profile = async_update_business_profile
    create_flow = async_create_flow
    update_flow_metadata = async_update_flow_metadata
    update_flow_json = async_update_flow_json
    list_flows = async_list_flows
    get_flow = async_get_flow
    get_flow_preview = async_get_flow_preview
    list_flow_assets = async_list_flow_assets
    download_flow_json = async_download_flow_json
    publish_flow = async_publish_flow
    deprecate_flow = async_deprecate_flow
    delete_flow = async_delete_flow
    migrate_flows = async_migrate_flows
    get_business_public_key = async_get_business_public_key
    set_business_public_key = async_set_business_public_key

    def handle(self, data: dict):
        return Handle(data)

    def create_message(self, **kwargs) -> AsyncMessage:
        """Create an async message object (data, content, to, rec_type)."""
        return AsyncMessage(**kwargs, instance=self)

    async def listen(
        self,
        sender: Any = None,
        *,
        filters: Callable[[Any], bool] | None = None,
        timeout: float | None = 60.0,
        phone_number_id: str | None = None,
    ) -> AsyncMessage:
        """Await the next matching message from ``sender`` (see ``WhatsApp.listen``)."""
        user, pid = self._listen_args(sender, phone_number_id)
        flt = filters if filters is None or isinstance(filters, Filter) else Filter(filters)
        lst = self.listeners.register(user, filters=flt, phone_number_id=pid)
        return await self.listeners.await_(lst, timeout)

    async def aclose(self) -> None:
        await close_async_session(self)
        self.close()

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc_info):
        await self.aclose()
        return False
