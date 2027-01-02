"""Calls to StreamElements' REST API with the channel's JWT token.

The token gives full access to the account: it is only sent to
api.streamelements.com and never written to the log or an error message.
"""
import time

import requests

BASE = "https://api.streamelements.com/kappa"
TIMEOUT = 8

_session = requests.Session()
_app = None
_channel = (None, None)  # (token, channel id)
_cache = {}  # key -> (expires, value)


class StreamElementsError(Exception):
    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


def bind(app):
    """Keep the app, so that the background thread can read the settings."""
    global _app
    _app = app


def token() -> str:
    if _app is None:
        return ""
    with _app.app_context():
        value = str((_app.get_settings("streamelements") or {}).get("jwt_token") or "").strip()
    # people copy it with its header prefix
    return value[7:].strip() if value.lower().startswith("bearer ") else value


def request(method, path, *, version="v2", **kwargs):
    current = token()
    if not current:
        raise StreamElementsError("Add your StreamElements token in Settings")
    try:
        response = _session.request(
            method, f"{BASE}/{version}{path}", timeout=TIMEOUT,
            headers={"Authorization": f"Bearer {current}", "Accept": "application/json"},
            **kwargs)
    except requests.RequestException as error:
        raise StreamElementsError(f"StreamElements is unreachable ({type(error).__name__})")

    if response.status_code >= 400:
        raise StreamElementsError(
            f"StreamElements answered {response.status_code} to {method} {path}: "
            f"{response.text[:200]}", response.status_code)
    try:
        return response.json()
    except ValueError:
        return None


def channel_id() -> str:
    global _channel
    current = token()
    if _channel[0] != current or not _channel[1]:
        data = request("GET", "/channels/me")
        _channel = (current, str(data["_id"]))
        _cache.clear()
    return _channel[1]


def cached(key, seconds, read):
    """`read()`, at most once every `seconds`. Failures are not kept."""
    entry = _cache.get(key)
    if entry and entry[0] > time.monotonic():
        return entry[1]
    value = read()
    _cache[key] = (time.monotonic() + seconds, value)
    return value


def forget(prefix=""):
    """Drop cached answers, after changing something or hearing of a change."""
    for key in [key for key in _cache if key.startswith(prefix)]:
        _cache.pop(key, None)
