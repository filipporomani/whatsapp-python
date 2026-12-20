import logging
import time

import requests

from .._http import sync_get

_log = logging.getLogger("whatsapp")
_CACHE_TTL = 60.0


# Graph error codes meaning "the token itself is not accepted":
# 190 expired/invalid, 0 unable to authenticate, 104 no access token.
_TOKEN_REJECTED_CODES = frozenset({0, 104, 190})


def authorized(self) -> bool:
    """True unless the Graph API rejects the token.

    Calls ``GET {base_url}/{phone_number_id}?fields=id``. HTTP 401 or Graph
    error codes 190/0/104 mean the token is rejected (``False``); a 200 or any
    other error (e.g. permission codes 10/200-299) means the token itself is
    valid (``True``). Network failures return ``False`` instead of raising.

    The answer is cached for a minute so reading the property in a loop does
    not hit the network every time.
    """
    cached = getattr(self, "_authorized_cache", None)
    now = time.monotonic()
    if cached is not None and now - cached[0] < _CACHE_TTL:
        return cached[1]
    url = f"{self.base_url}/{self.phone_number_id}"
    try:
        r = sync_get(self, url, params={"fields": "id"})
        ok = r.status_code != 401
        if ok and r.status_code != 200:
            body = r.json()
            err = body.get("error") if isinstance(body, dict) else None
            if isinstance(err, dict) and err.get("code") in _TOKEN_REJECTED_CODES:
                ok = False
    except requests.RequestException as exc:
        _log.warning("Could not verify token: %s", exc)
        return False
    self._authorized_cache = (now, ok)
    return ok
