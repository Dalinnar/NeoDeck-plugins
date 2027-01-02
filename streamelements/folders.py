"""The live folders: recent activity, the song queue, store redemptions,
contests and giveaways. Each is read again every second while open, so the
answers behind them are cached."""
from datetime import datetime, timedelta, timezone

from . import api, functions

COLUMNS = 4
_BACK = "/temp/streamelements__back.svg"
_COLORS = {"item": "#26262e", "title": "#3b2a6b", "action": "#2d4a86",
           "danger": "#8f2d32", "back": "#26262e"}
_FINISHED = {"completed", "refunded", "cancelled", "canceled"}


def _button(column, row, text, command="", *, width=1, color="item", image="", size="0", **extra):
    return {
        "column": column, "row": row, "endcolumn": column + width, "endrow": row + 1,
        "command": command, "btn_text": text, "background_color": _COLORS[color],
        "text_color": "#ffffff", "image": image, "image_size": size, **extra,
    }


def _folder(name, buttons, rows):
    """`buttons` fill `rows` rows; the back button gets its own row."""
    buttons.append(_button(1, rows + 1, "", "$folder()", color="back", image=_BACK, size="70"))
    return {"background": "#1b1b20", "columns": COLUMNS, "rows": max(rows + 1, 3),
            "square_cells": True, "refresh_url": f"/streamelements/folder/{name}", "buttons": buttons}


def _grid(name, entries, empty):
    """One button per (text, command, extra) entry."""
    if not entries:
        return _folder(name, [_button(1, 1, empty, width=COLUMNS)], 1)
    buttons = [_button(index % COLUMNS + 1, index // COLUMNS + 1, text, command, **extra)
               for index, (text, command, extra) in enumerate(entries)]
    return _folder(name, buttons, (len(entries) - 1) // COLUMNS + 1)


def activity_query() -> dict:
    """The last year: without a range the list can come back empty."""
    now = datetime.now(timezone.utc)
    stamp = "%Y-%m-%dT%H:%M:%SZ"
    return {"after": (now - timedelta(days=365)).strftime(stamp),
            "before": (now + timedelta(days=1)).strftime(stamp),
            "types": ["follow", "subscriber", "tip", "cheer", "raid"],
            "mincheer": 0, "minhost": 0, "minsub": 0, "mintip": 0, "limit": 11}


def activities():
    answer = api.cached("activities", 10, lambda: api.request(
        "GET", f"/activities/{api.channel_id()}", params=activity_query()))
    entries = []
    for activity in functions.items(answer, "activities"):
        data = activity.get("data") or {}
        who = data.get("displayName") or data.get("username") or "?"
        # tips and cheers have an amount, others a quantity; neither matters for a follow
        count = None if activity.get("type") == "follow" else data.get("amount") or data.get("quantity")
        what = " ".join(str(part) for part in (activity.get("type"), count) if part)
        entries.append((f"{who} · {what}", f"/streamelements_replay {activity.get('_id')}", {}))
    return _grid("activities", entries[:11], "No recent activity")


def songs():
    answer = api.cached("song_queue", 5, lambda: api.request(
        "GET", f"/songrequest/{api.channel_id()}/queue"))
    entries = [(song.get("title") or "?", f"/streamelements_song_remove {song.get('_id')}",
                {"hold_to_confirm": True})
               for song in functions.items(answer, "queue", "songs")]
    return _grid("songs", entries[:11], "The queue is empty")


def redemptions():
    answer = api.cached("redemptions", 10, lambda: api.request(
        "GET", f"/store/{api.channel_id()}/redemptions", params={"pending": "true", "limit": 11}))
    entries = []
    for redemption in functions.items(answer, "redemptions"):
        item = redemption.get("item") or {}
        redeemer = redemption.get("redeemer") or redemption.get("user") or {}
        who = redeemer.get("username") or redemption.get("username") or "?"
        entries.append((f"{who} · {item.get('name') or 'item'}",
                        f"/streamelements_redemption_done {redemption.get('_id')}",
                        {"hold_to_confirm": True}))
    return _grid("redemptions", entries[:11], "Nothing waiting")


def _open_ones(kind, key, version):
    answer = api.cached(kind, 10, lambda: api.request(
        "GET", f"/{kind}/{api.channel_id()}", version=version))
    found = functions.items(answer, key)
    active = answer.get("active") if isinstance(answer, dict) else None
    if isinstance(active, dict) and active.get("_id") not in {e.get("_id") for e in found}:
        found = [active, *found]
    return [entry for entry in found
            if str(entry.get("state", "")).lower() not in _FINISHED][:3]


def _rows(name, kind, entries, actions_of, empty):
    """A title per entry, then its actions, four to a row."""
    if not entries:
        return _folder(name, [_button(1, 1, empty, width=COLUMNS)], 1)
    buttons, row = [], 1
    for entry in entries:
        buttons.append(_button(1, row, f"{entry.get('title') or '?'} ({entry.get('state') or '?'})",
                               width=COLUMNS, color="title"))
        row += 1
        actions = actions_of(entry)
        for index, (text, command, color) in enumerate(actions):
            buttons.append(_button(index % COLUMNS + 1, row + index // COLUMNS, text,
                                   f"/streamelements_{kind} {command}",
                                   color=color, hold_to_confirm=True))
        row += (len(actions) - 1) // COLUMNS + 1
    return _folder(name, buttons, row - 1)


def contests():
    def actions(entry):
        key = entry.get("_id")
        winners = [(f"Winner: {option.get('title')}", f"winner {key} {option.get('_id')}", "action")
                   for option in entry.get("options") or []]
        return [("Start", f"start {key}", "action"), ("Close bets", f"close {key}", "action"),
                *winners, ("Refund", f"refund {key}", "danger")]

    return _rows("contests", "contest", _open_ones("contests", "contests", "v2"),
                 actions, "No open contests")


def giveaways():
    def actions(entry):
        key = entry.get("_id")
        return [("Start", f"start {key}", "action"), ("Draw winner", f"winner {key}", "action"),
                ("Complete", f"complete {key}", "action"), ("Refund", f"refund {key}", "danger")]

    return _rows("giveaways", "giveaway", _open_ones("giveaways", "giveaways", "v3"),
                 actions, "No open giveaways")


FOLDERS = {"activities": activities, "songs": songs, "redemptions": redemptions,
           "contests": contests, "giveaways": giveaways}


def build(name):
    try:
        return FOLDERS[name]()
    except Exception as error:
        return _folder(name, [_button(1, 1, str(error)[:120], width=COLUMNS, color="danger")], 1)
