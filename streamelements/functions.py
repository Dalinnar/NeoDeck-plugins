"""What the buttons do."""
import html
import re

from . import api, live

_ID = re.compile(r"[A-Za-z0-9_-]+")
_VIDEO = re.compile(r"(?:v=|youtu\.be/|shorts/|embed/|live/)([A-Za-z0-9_-]{11})")


def _safe(value, what="id") -> str:
    """A value that may be put in a request path."""
    if not _ID.fullmatch(str(value or "")):
        raise ValueError(f"Invalid {what}")
    return str(value)


def items(data, *keys) -> list:
    """The list in an answer, whichever way it is wrapped."""
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in (*keys, "docs", "data", "items"):
            if isinstance(data.get(key), list):
                return data[key]
    return []


# ---- alerts and overlays

def overlay_action(action):
    if action not in ("pause", "unpause", "mute", "unmute", "skip", "reload"):
        raise ValueError("Unknown overlay action")
    path = f"/overlays/{api.channel_id()}/action/"
    try:
        api.request("PUT", path + action)
    except api.StreamElementsError as error:
        # the event is called "unpause", but some clients of the API send "play"
        if action != "unpause" or error.status not in (400, 404):
            raise
        api.request("PUT", path + "play")
    live.apply_overlay_action(action)


def toggle_alerts_pause():
    overlay_action("unpause" if live.state["alerts_paused"] else "pause")


def toggle_alerts_mute():
    overlay_action("unmute" if live.state["alerts_muted"] else "mute")


# ---- chat bot

def say(message):
    if not message:
        raise ValueError("Write a message")
    api.request("POST", f"/bot/{api.channel_id()}/say", json={"message": message[:500]})


def bot_join():
    api.request("POST", f"/bot/{api.channel_id()}/join")


def bot_leave():
    api.request("POST", f"/bot/{api.channel_id()}/part")


def toggle_bot_mute():
    muted = live.state["bot_muted"]
    api.request("POST", f"/bot/{api.channel_id()}/{'unmute' if muted else 'mute'}")
    live.state["bot_muted"] = not muted


# ---- timers and commands

def _list(kind, key):
    return api.cached(f"{kind}", 15, lambda: items(
        api.request("GET", f"/bot/{kind}/{api.channel_id()}"), key))


def options(kind) -> dict:
    """{id: name} for a dropdown."""
    return {entry["_id"]: entry.get("name") or entry.get("command") or entry["_id"]
            for entry in _list(kind, kind) if entry.get("_id")}


def _find(kind, entry_id):
    for entry in _list(kind, kind):
        if entry.get("_id") == entry_id:
            return entry
    raise ValueError("Choose one that still exists")


def is_enabled(kind, entry_id) -> bool:
    return bool(_find(kind, _safe(entry_id)).get("enabled"))


def toggle_enabled(kind, entry_id):
    entry_id = _safe(entry_id)
    api.forget(kind)
    entry = _find(kind, entry_id)
    # the whole object goes back: a partial one might replace the rest
    api.request("PUT", f"/bot/{kind}/{api.channel_id()}/{entry_id}",
                json={**entry, "enabled": not entry.get("enabled")})
    api.forget(kind)


# ---- song requests

def toggle_song():
    playing = live.state["song_playing"]
    api.request("POST", f"/songrequest/{api.channel_id()}/player/{'pause' if playing else 'play'}")
    live.state["song_playing"] = not playing


def add_song(video):
    text = str(video or "").strip()
    found = _VIDEO.search(text)
    video_id = found.group(1) if found else text
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
        raise ValueError("Give a YouTube link or video id")
    api.request("POST", f"/songrequest/{api.channel_id()}/queue", json={"video": video_id})
    api.forget("song")


def remove_song(song_id):
    api.request("DELETE", f"/songrequest/{api.channel_id()}/queue/{_safe(song_id)}")
    api.forget("song")


# ---- activities and store

def replay(activity_id):
    api.request("POST", f"/activities/{api.channel_id()}/{_safe(activity_id)}/replay")


def complete_redemption(redemption_id):
    api.request("PUT", f"/store/{api.channel_id()}/redemptions/{_safe(redemption_id)}",
                json={"completed": True})
    api.forget("redemptions")


# ---- contests and giveaways

def contest(operation, contest_id, option_id=None):
    path = f"/contests/{api.channel_id()}/{_safe(contest_id)}"
    if operation == "start":
        api.request("PUT", f"{path}/start")
    elif operation == "close":
        api.request("DELETE", f"{path}/close")
    elif operation == "refund":
        api.request("DELETE", f"{path}/refund")
    elif operation == "winner":
        api.request("PUT", f"{path}/winner", json={"winnerId": _safe(option_id, "option")})
    else:
        raise ValueError("Unknown contest operation")
    api.forget("contests")


def giveaway(operation, giveaway_id):
    path = f"/giveaways/{api.channel_id()}/{_safe(giveaway_id)}"
    methods = {"start": "PUT", "winner": "PUT", "complete": "PUT", "close": "DELETE", "refund": "DELETE"}
    if operation not in methods:
        raise ValueError("Unknown giveaway operation")
    api.request(methods[operation], f"{path}/{operation}", version="v3")
    api.forget("giveaways")


# ---- monitors: these never raise, or every monitor on the deck would stop.
# The deck puts their text into the page as HTML, and viewers choose names and
# song titles, so text is escaped.

def read_session() -> dict:
    result = dict.fromkeys(("follower_latest", "subscriber_latest", "tip_latest",
                            "followers_session", "subscribers_session", "tips_session"), "-")
    try:
        answer = api.cached("session", 10, lambda: api.request("GET", f"/sessions/{api.channel_id()}"))
        data = answer.get("data", answer)

        def field(key, name):
            return (data.get(key) or {}).get(name)

        for result_key, key in (("follower_latest", "follower-latest"),
                                ("subscriber_latest", "subscriber-latest")):
            result[result_key] = field(key, "name") or "-"
        if field("tip-latest", "name"):
            result["tip_latest"] = f"{field('tip-latest', 'name')} {field('tip-latest', 'amount')}"
        for result_key, key, name in (("followers_session", "follower-session", "count"),
                                      ("subscribers_session", "subscriber-session", "count"),
                                      ("tips_session", "tip-session", "amount")):
            value = field(key, name)
            result[result_key] = "-" if value is None else value
    except Exception:
        pass
    return {key: html.escape(value) if isinstance(value, str) else value
            for key, value in result.items()}


def playing_song():
    def read():
        answer = api.request("GET", f"/songrequest/{api.channel_id()}/playing")
        return answer if isinstance(answer, dict) else {}

    return api.cached("song_playing_now", 5, read)


def read_song() -> dict:
    try:
        return {"title": html.escape(str(playing_song().get("title") or "-"))}
    except Exception:
        return {"title": "-"}
