import logging
import time

import requests

from .._http import sync_get

_log = logging.getLogger("whatsapp")
_CACHE_TTL = 60.0


def authorized(self) -> bool:
    """True unless the Graph API rejects the token (HTTP 401).

    The answer is cached for a minute so reading the property in a loop does
    not hit the network every time. Network failures return ``False`` instead
    of raising.
    """
    cached = getattr(self, "_authorized_cache", None)
    now = time.monotonic()
    if cached is not None and now - cached[0] < _CACHE_TTL:
        return cached[1]
    try:
        ok = sync_get(self, self.url).status_code != 401
    except requests.RequestException as exc:
        _log.warning("Could not verify token: %s", exc)
        return False
    self._authorized_cache = (now, ok)
    return ok
