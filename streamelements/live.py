"""The connection StreamElements pushes events over (Astro), and what they say
about the channel right now. Toggles read `state`, so asking costs nothing.

StreamElements reports changes only, so everything starts as "off" until the
first change or button press.
"""
import json
import threading
import time
import uuid

import websocket

from app.utils.logger import log

from . import api

URL = "wss://astro.streamelements.com/"
TOPICS = ("channel.overlay.action", "channel.songrequest", "channel.activities")
SILENCE_LIMIT = 75  # the server pings every 30 s
RETRY = 10

state = {"alerts_paused": False, "alerts_muted": False, "bot_muted": False, "song_playing": False}
connected = False

_OVERLAY_ACTIONS = {
    "pause": ("alerts_paused", True),
    "unpause": ("alerts_paused", False),
    "play": ("alerts_paused", False),
    "mute": ("alerts_muted", True),
    "unmute": ("alerts_muted", False),
}
_started = False


def apply_overlay_action(action):
    change = _OVERLAY_ACTIONS.get(action)
    if change:
        state[change[0]] = change[1]


def handle(message: dict):
    if message.get("type") == "response" and message.get("error"):
        log.warning(f"StreamElements refused a subscription: {message.get('error')}")
        return
    if message.get("type") != "message":
        return

    topic, data = message.get("topic"), message.get("data") or {}
    if topic == "channel.overlay.action":
        apply_overlay_action(data.get("action"))
    elif topic == "channel.songrequest":
        event, payload = data.get("event"), data.get("payload") or {}
        if event in ("play", "pause"):
            state["song_playing"] = event == "play"
        elif event == "player.update" and payload.get("state"):
            state["song_playing"] = payload["state"] == "playing"
        api.forget("song")
    elif topic == "channel.activities":
        api.forget("activities")
        api.forget("session")


def _listen(token, room):
    global connected
    socket = websocket.create_connection(URL, timeout=5)
    try:
        for topic in TOPICS:
            socket.send(json.dumps({
                "type": "subscribe", "nonce": uuid.uuid4().hex,
                "data": {"topic": topic, "room": room, "token": token, "token_type": "jwt"},
            }))
        connected = True
        heard = time.monotonic()
        # a token changed in the settings ends the connection
        while api.token() == token and time.monotonic() - heard < SILENCE_LIMIT:
            try:
                # control frames too, to notice the server's pings
                opcode, frame = socket.recv_data_frame(control_frame=True)
            except websocket.WebSocketTimeoutException:
                continue
            heard = time.monotonic()
            if opcode == websocket.ABNF.OPCODE_CLOSE:
                return
            if opcode == websocket.ABNF.OPCODE_TEXT:
                message = json.loads(frame.data)
                if message.get("type") == "reconnect":
                    return
                handle(message)
    finally:
        connected = False
        socket.close()


def _run():
    last_problem = None
    while True:
        try:
            token = api.token()
            if token:
                _listen(token, api.channel_id())
            last_problem = None
        except Exception as error:  # the thread must survive anything
            problem = f"{type(error).__name__}: {error}"
            if problem != last_problem:
                log.warning(f"StreamElements live events: {problem}")
                last_problem = problem
        time.sleep(RETRY)


def start():
    global _started
    if not _started:
        _started = True
        threading.Thread(target=_run, name="streamelements-live", daemon=True).start()
