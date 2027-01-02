"""Web routes: connection status, live folders, dropdown options and a check of
what the API answers. All are read-only."""
from flask import abort, jsonify

from . import api, folders, functions, live


def status():
    """For the "status" setting: HTTP 200 only while connected."""
    try:
        api.channel_id()
    except Exception as error:
        return jsonify({"connected": False, "message": str(error)}), 503
    return jsonify({"connected": True, "live_events": live.connected})


def folder(name):
    if name not in folders.FOLDERS:
        abort(404)
    return jsonify({"success": True, "data": folders.build(name)})


def options(kind):
    if kind not in ("timers", "commands"):
        abort(404)
    try:
        return jsonify(functions.options(kind))
    except Exception:
        return jsonify({})


def _shape(value, depth=0):
    """Field names and types only, so the result can be shared safely."""
    if isinstance(value, dict):
        return {key: _shape(item, depth + 1) for key, item in value.items()} if depth < 4 else "object"
    if isinstance(value, list):
        return [_shape(value[0], depth + 1)] if value else []
    return type(value).__name__


def diagnose():
    """The shape of every answer the plugin reads, for when one of them does
    not look as expected."""
    result = {"live_events": live.connected}
    reads = {
        "sessions": ("v2", "/sessions/{c}"),
        "activities": ("v2", "/activities/{c}"),
        "playing": ("v2", "/songrequest/{c}/playing"),
        "queue": ("v2", "/songrequest/{c}/queue"),
        "timers": ("v2", "/bot/timers/{c}"),
        "commands": ("v2", "/bot/commands/{c}"),
        "redemptions": ("v2", "/store/{c}/redemptions"),
        "contests": ("v2", "/contests/{c}"),
        "giveaways": ("v3", "/giveaways/{c}"),
    }
    for name, (version, path) in reads.items():
        try:
            query = folders.activity_query() if name == "activities" else None
            result[name] = _shape(api.request(
                "GET", path.format(c=api.channel_id()), version=version, params=query))
        except Exception as error:
            result[name] = f"failed: {getattr(error, 'status', None) or type(error).__name__}"
    return jsonify(result)
