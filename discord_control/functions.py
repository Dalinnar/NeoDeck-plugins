"""
functions.py

Discord RPC connection and the logic behind the plugin's commands, getters
and dynamic folder.

Design notes (see also README.md):

- Discord lets only ONE application control the voice settings at a time.
  Close other integrations (Logitech G HUB, another Stream Deck plugin...).
- pypresence.Client is not thread-safe, so every call goes through _call(),
  which serializes access with _client_lock.
- Any failure other than Discord rejecting a request means the connection is
  gone: _call() drops it and the background loop reconnects.
- Commands raise DiscordUnavailable when they cannot do their job, so
  NeoDeck reports the failure (error flash, multi-actions stop).
- Getters return None when the state is unknown.
- Discord's authorization prompt is shown once. If it fails or is rejected,
  it is only shown again after pressing "Authorize" in the plugin settings
  or changing the credentials.
"""

import asyncio
import math
import threading
import time
from urllib.parse import quote, urlparse

import requests
from flask import current_app
from pypresence import Client
from pypresence.exceptions import DiscordError, ServerError

from . import auth

# Must match plugin_name in __init__.py (importing it would be circular).
PLUGIN_NAME = "discord_control"

RECONNECT_INTERVAL_SECONDS = 10
HEALTH_INTERVAL_SECONDS = 5
AUTHORIZE_TIMEOUT_SECONDS = 120  # time the user has to accept the prompt
RESPONSE_TIMEOUT_SECONDS = 10
CACHE_SECONDS = 0.8  # the deck polls every second, once per button

_client = None
_client_lock = threading.RLock()
_connected = False
_last_error = None
_credentials = None            # credentials of the live connection
_blocked_credentials = None    # do not prompt again for these
_own_user_id = None
_cache = {}
_stop_event = threading.Event()
_wake_event = threading.Event()


class DiscordUnavailable(RuntimeError):
    """A command or getter could not be completed."""


def _log(message):
    # NEVER log client_secret, access_token or refresh_token.
    print(f"[discord_control] {message}")


def _set_error(message):
    global _last_error
    if message != _last_error:
        _log(message)
    _last_error = message


def _extract(response, *path):
    """Read a nested value from an RPC response (dict or object)."""
    value = response
    for key in path:
        if isinstance(value, dict):
            value = value.get(key)
        else:
            value = getattr(value, key, None)
    return value


# ---------------------------------------------------------------------
# Connection
# ---------------------------------------------------------------------

def start_background_connection(get_settings_func):
    """Start the thread that connects, reconnects and watches the link."""
    threading.Thread(
        target=_connection_loop, args=(get_settings_func,), daemon=True
    ).start()


def _connection_loop(get_settings_func):
    while not _stop_event.is_set():
        try:
            _connection_step(get_settings_func() or {})
        except Exception as exc:  # noqa: BLE001 - never kill the loop
            _set_error(str(exc) or type(exc).__name__)

        _wake_event.wait(HEALTH_INTERVAL_SECONDS if _connected else RECONNECT_INTERVAL_SECONDS)
        _wake_event.clear()


def _connection_step(settings):
    credentials = (
        settings.get("discord_client_id"),
        settings.get("discord_client_secret"),
        settings.get("discord_redirect_uri") or "https://localhost/",
    )

    if _connected:
        if credentials != _credentials:
            _disconnect("Plugin settings changed, reconnecting.")
        else:
            # Notices that Discord was closed even if no button is pressed.
            _call(lambda client: client.get_voice_settings())
        return

    if not credentials[0] or not credentials[1]:
        _set_error("Missing Client ID / Client Secret in the plugin settings.")
        return

    _connect(credentials)


def _close(client):
    try:
        client.close()
    except Exception:  # noqa: BLE001 - the pipe may already be broken
        pass


def _disconnect(reason):
    global _client, _connected
    with _client_lock:
        client, _client, _connected = _client, None, False
        _cache.clear()
        if client is not None:
            _close(client)
    _set_error(reason)


def _saved_access_token(client_id, client_secret):
    """A usable stored token, or None if the user has to authorize again."""
    tokens = auth.load_tokens()
    if not tokens:
        return None
    if not auth.is_token_expired(tokens):
        return tokens["access_token"]

    try:
        return auth.refresh_access_token(client_id, client_secret)
    except requests.HTTPError as exc:
        if exc.response is not None and exc.response.status_code in (400, 401):
            auth.clear_tokens()  # revoked or invalid: it will never refresh
            return None
        raise  # temporary: keep the token and retry later


def _authorize(client, credentials):
    """Show Discord's prompt and exchange the answer for a token."""
    global _blocked_credentials

    if _blocked_credentials == credentials:
        raise DiscordUnavailable(
            "Not authorized. Press 'Authorize' in the plugin settings."
        )
    # Blocked until it succeeds, so a rejection is not asked again.
    _blocked_credentials = credentials

    client_id, client_secret, redirect_uri = credentials
    _log("Accept the authorization prompt in Discord.")
    client.response_timeout = AUTHORIZE_TIMEOUT_SECONDS
    try:
        response = client.authorize(client_id=client_id, scopes=auth.RPC_SCOPES)
    finally:
        client.response_timeout = RESPONSE_TIMEOUT_SECONDS

    code = _extract(response, "data", "code")
    if not code:
        raise DiscordUnavailable("Discord did not return an authorization code.")
    return auth.exchange_code_for_token(client_id, client_secret, redirect_uri, code)


def _connect(credentials):
    global _client, _connected, _credentials, _blocked_credentials, _own_user_id, _last_error

    client = Client(credentials[0], loop=asyncio.new_event_loop())
    try:
        client.start()  # raises if Discord is not running

        token = _saved_access_token(credentials[0], credentials[1])
        if token is None:
            token = _authorize(client, credentials)

        try:
            response = client.authenticate(token)
        except (ServerError, DiscordError):
            auth.clear_tokens()  # revoked: authorize again on the next attempt
            raise
    except Exception:
        _close(client)
        raise

    with _client_lock:
        _client = client
        _connected = True
        _credentials = credentials
        _blocked_credentials = None
        _own_user_id = _extract(response, "data", "user", "id")
        _last_error = None
        _cache.clear()
    _log("Connected and authenticated.")


def request_authorization():
    """Forget the stored login and show Discord's prompt again."""
    global _blocked_credentials
    auth.clear_tokens()
    _disconnect("Authorizing...")
    _blocked_credentials = None
    _wake_event.set()


def _call(action):
    """Run action(client) on the live connection."""
    with _client_lock:
        if not _connected or _client is None:
            raise DiscordUnavailable(_last_error or "Discord is not connected.")
        try:
            return action(_client)
        except ServerError as exc:
            raise DiscordUnavailable(f"Discord rejected the request: {exc}") from exc
        except Exception as exc:  # noqa: BLE001 - broken pipe, timeout...
            _disconnect(f"Lost the connection to Discord: {exc or type(exc).__name__}")
            raise DiscordUnavailable(_last_error) from exc


def _change(action):
    """Like _call, for requests that change something."""
    with _client_lock:
        _call(action)
        _cache.clear()
    return "ok"


def _read(key, action):
    """The "data" of a read request, shared between callers for a moment."""
    with _client_lock:
        entry = _cache.get(key)
        if entry and time.monotonic() - entry[0] < CACHE_SECONDS:
            return entry[1]
        data = _extract(_call(action), "data")
        _cache[key] = (time.monotonic(), data)
        return data


def get_connection_status():
    return {"connected": _connected, "last_error": _last_error}


# ---------------------------------------------------------------------
# Arguments
# ---------------------------------------------------------------------

def _parse_args(message, expected):
    """The arguments after the command name, padded with None."""
    args = message.split(" ", expected)[1:]
    return args + [None] * (expected - len(args))


def _parse_bool(text):
    return str(text).strip().lower() in ("true", "1", "yes", "on", "si")


def _parse_volume(text, maximum):
    try:
        return max(0, min(maximum, round(float(text))))
    except (TypeError, ValueError):
        raise ValueError(f"Volume must be a number between 0 and {maximum}.")


# ---------------------------------------------------------------------
# My voice settings
# ---------------------------------------------------------------------

def _voice_settings():
    return _read("voice", lambda client: client.get_voice_settings()) or {}


def _toggle_voice_flag(flag):
    with _client_lock:
        _cache.clear()
        value = bool(_voice_settings().get(flag))
        return _change(lambda client: client.set_voice_settings(**{flag: not value}))


def toggle_mute():
    return _toggle_voice_flag("mute")


def toggle_deafen():
    return _toggle_voice_flag("deaf")


def set_mute(message):
    value = _parse_bool(_parse_args(message, 1)[0])
    return _change(lambda client: client.set_voice_settings(mute=value))


def set_deafen(message):
    value = _parse_bool(_parse_args(message, 1)[0])
    return _change(lambda client: client.set_voice_settings(deaf=value))


def _voice_flag(flag):
    try:
        value = _voice_settings().get(flag)
    except DiscordUnavailable:
        return None
    return None if value is None else bool(value)


def get_mute_state():
    return _voice_flag("mute")


def get_deafen_state():
    return _voice_flag("deaf")


# Microphone (0-100) and output (0-200) volume

def set_input_volume(message):
    volume = _parse_volume(_parse_args(message, 1)[0], 100)
    return _change(lambda client: client.set_voice_settings(_input={"volume": volume}))


def set_output_volume(message):
    volume = _parse_volume(_parse_args(message, 1)[0], 200)
    return _change(lambda client: client.set_voice_settings(output={"volume": volume}))


def _device_volume(device):
    try:
        volume = (_voice_settings().get(device) or {}).get("volume")
    except DiscordUnavailable:
        return None
    return None if volume is None else round(volume)


def get_input_volume():
    return _device_volume("input")


def get_output_volume():
    return _device_volume("output")


# ---------------------------------------------------------------------
# Voice channel
# ---------------------------------------------------------------------
# pypresence.Client.select_voice_channel() cannot be used: it never sends
# "force" (so Discord refuses to switch or leave channels) and turns None
# into the string "None". The payload is built here instead.

def _select_voice_channel(channel_id):
    payload = {
        "cmd": "SELECT_VOICE_CHANNEL",
        "args": {"channel_id": channel_id, "force": True},
        "nonce": "{:.20f}".format(time.time()),
    }

    def action(client):
        client.send_data(1, payload)
        return client.loop.run_until_complete(client.read_output())

    return _change(action)


def join_voice_channel(message):
    channel_id, = _parse_args(message, 1)
    if not channel_id:
        raise ValueError("Usage: /discord_join_voice_channel <channel_id>")
    return _select_voice_channel(channel_id)


def leave_voice_channel():
    return _select_voice_channel(None)


# ---------------------------------------------------------------------
# Other people in the call
# ---------------------------------------------------------------------

def _current_channel():
    """The selected voice channel, or None when not in one."""
    data = _read("channel", lambda client: client.get_selected_voice_channel())
    return data if isinstance(data, dict) else None


def _voice_states():
    channel = _current_channel() or {}
    return [vs for vs in channel.get("voice_states", [])
            if isinstance(vs, dict) and (vs.get("user") or {}).get("id")]


def _voice_state_of(user_id):
    try:
        states = _voice_states()
    except DiscordUnavailable:
        return None
    return next((vs for vs in states if vs["user"]["id"] == user_id), None)


def set_user_volume(message):
    """"!discord_set_user_volume <user_id> <0-200>". The "!" prefix makes
    NeoDeck draw it as a slider or knob."""
    user_id, volume = _parse_args(message, 2)
    if not user_id or volume is None:
        raise ValueError("Usage: !discord_set_user_volume <user_id> <0-200>")
    volume = _parse_volume(volume, 200)
    with _client_lock:
        muted = (_voice_state_of(user_id) or {}).get("mute")
        unmute = False if muted and volume > 0 else None
        return _change(lambda client: client.set_user_voice_settings(
            user_id, volume=volume, mute=unmute))


def get_user_volume(message):
    user_id, = _parse_args(message, 1)
    voice_state = _voice_state_of(user_id)
    if voice_state is None:
        return None
    return max(0, min(200, round(voice_state.get("volume", 100))))


def set_user_mute(message):
    """"/discord_set_user_mute <user_id> <true|false>" (only for me)."""
    user_id, value = _parse_args(message, 2)
    if not user_id or value is None:
        raise ValueError("Usage: /discord_set_user_mute <user_id> <true|false>")
    mute = _parse_bool(value)
    return _change(lambda client: client.set_user_voice_settings(user_id, mute=mute))


def toggle_user_mute(message):
    user_id, = _parse_args(message, 1)
    with _client_lock:
        _cache.clear()
        voice_state = _voice_state_of(user_id)
        if voice_state is None:
            raise DiscordUnavailable("That person is not in your voice channel.")
        mute = not voice_state.get("mute")
        return _change(lambda client: client.set_user_voice_settings(user_id, mute=mute))


def get_user_mute(message):
    """Whether I have muted that person locally."""
    user_id, = _parse_args(message, 1)
    voice_state = _voice_state_of(user_id)
    return None if voice_state is None else bool(voice_state.get("mute"))


# ---------------------------------------------------------------------
# "Current Call" dynamic folder
# ---------------------------------------------------------------------
# Same pattern as the obs_studio folders: the browser fetches this grid and
# passes it to updateGrid(). Its "refresh_url" makes NeoDeck fetch it again
# while it is open and redraw it when people join, leave or mute.

REFRESH_URL = "/discord_control/call_participants"
AVATAR_ALLOWED_HOSTS = {"cdn.discordapp.com"}

TARGET_ASPECT = 16 / 9  # shape the folder aims for, with square buttons
ACTION_COUNT = 3        # deafen, mute and back, in the bottom-right corner

COLOR_OPEN = "#1a6b2e"       # can be heard
COLOR_SILENT = "#7a5c14"     # muted or deafened on their side
COLOR_I_MUTED = "#8b1a1a"    # muted by me in Discord


def _default_avatar_url(user_id):
    """Discord's default avatar, chosen the way the official client does."""
    try:
        index = (int(user_id) >> 22) % 6
    except (TypeError, ValueError):
        index = 0
    return f"https://cdn.discordapp.com/embed/avatars/{index}.png"


def _proxied_avatar_url(user_id, avatar_hash):
    """Avatars are served through NeoDeck, so the browser never needs to
    load images from an external domain."""
    if avatar_hash:
        url = f"https://cdn.discordapp.com/avatars/{user_id}/{avatar_hash}.png?size=128"
    else:
        url = _default_avatar_url(user_id)
    return f"/discord_control/avatar_proxy?url={quote(url, safe='')}"


def fetch_avatar_proxy(target_url):
    """Return (content, content_type), or (None, None). Only Discord's CDN is
    allowed, so the route cannot be used as a generic proxy."""
    try:
        parsed = urlparse(target_url)
    except ValueError:
        return None, None

    if parsed.scheme != "https" or parsed.hostname not in AVATAR_ALLOWED_HOSTS:
        return None, None

    try:
        response = requests.get(target_url, timeout=5, allow_redirects=False)
        response.raise_for_status()
    except requests.RequestException as exc:
        _log(f"Could not get an avatar: {exc}")
        return None, None

    return response.content, response.headers.get("Content-Type", "image/png")


def get_call_participants():
    """Return (participants, message). I am not included."""
    try:
        if _current_channel() is None:
            return [], "You are not in a voice channel."
        voice_states = _voice_states()
    except DiscordUnavailable as exc:
        return [], str(exc)

    participants = []
    for vs in voice_states:
        user = vs["user"]
        if user["id"] == _own_user_id:
            continue
        theirs = vs.get("voice_state") or {}
        participants.append({
            "id": user["id"],
            "name": vs.get("nick") or user.get("global_name") or user.get("username") or user["id"],
            "avatar_url": _proxied_avatar_url(user["id"], user.get("avatar")),
            "silent": any(theirs.get(k) for k in ("self_mute", "self_deaf", "mute", "deaf", "suppress")),
            "muted_by_me": bool(vs.get("mute")),
        })

    if not participants:
        return [], "Nobody else is in the voice channel."

    # A stable order keeps people in place between refreshes.
    participants.sort(key=lambda p: (p["name"].lower(), p["id"]))
    return participants, None


def _get_volume_format():
    try:
        settings = current_app.get_settings(PLUGIN_NAME) or {}
    except Exception as exc:  # noqa: BLE001 - outside an app context
        _log(f"Could not read call_volume_format: {exc}")
        return "knob"
    return settings.get("call_volume_format", "knob")


def _button(column, row, width=1, height=1, **extra):
    """A grid button; endrow/endcolumn are exclusive grid lines."""
    return {
        "column": column, "row": row,
        "endcolumn": column + width, "endrow": row + height,
        "image": "", "image_size": "0", "btn_text": "",
        "text_color": "#ffffff", "background_color": "#3a3a3a",
        **extra,
    }


def _participant_button(participant, column, row, is_slider):
    """One volume control per person, with their avatar and name. Tapping a
    knob mutes them (volume 0) and tapping again restores the volume."""
    if participant["muted_by_me"]:
        color = COLOR_I_MUTED
    elif participant["silent"]:
        color = COLOR_SILENT
    else:
        color = COLOR_OPEN

    return _button(
        column, row,
        height=2 if is_slider else 1,
        command=f"!discord_set_user_volume {participant['id']}",
        min="0",
        max="200",
        btn_text=participant["name"],
        label_backdrop=True,  # keeps the name readable over the control
        image=participant["avatar_url"],
        image_size="80" if is_slider else "100",
        background_color=color,
    )


def _action_buttons(columns, row):
    """My own deafen and mute, and the way back, ending at the last column."""
    def toggle(column, command, image_off, image_on):
        return _button(
            column, row,
            command=command,
            toggleable=True,
            image=f"/temp/{PLUGIN_NAME}__{image_off}",
            image_size="70",
            background_color="#4e5058",
            on_appearance={
                "image": f"/temp/{PLUGIN_NAME}__{image_on}",
                "background_color": "#da373c",
                "text_color": "#ffffff",
            },
        )

    return [
        toggle(columns - 2, "/discord_toggle_deafen", "headphones.svg", "headphones_off.svg"),
        toggle(columns - 1, "/discord_toggle_mute", "mic.svg", "mic_off.svg"),
        _button(columns, row, command="$folder()", image="/static/img/back11.svg",
                image_size="95", background_color="#002396"),
    ]


def _columns_for(cells):
    """Columns that give `cells` square buttons a landscape shape."""
    return max(ACTION_COUNT, math.ceil(math.sqrt(cells * TARGET_ASPECT)))


def generate_call_folder():
    """The grid for "Current Call": a volume control per person, then my
    deafen, mute and back buttons. Its size follows the number of people."""
    participants, message = get_call_participants()

    if message:
        columns, rows = ACTION_COUNT, 2
        buttons = [_button(1, 1, width=columns, command="", btn_text=message)]
    else:
        is_slider = _get_volume_format() == "slider"
        height = 2 if is_slider else 1
        count = len(participants)
        columns = _columns_for(count * height + ACTION_COUNT)
        if is_slider:
            # tall sliders in bands, and a row of their own for the actions
            rows = math.ceil(count / columns) * height + 1
        else:
            rows = max(2, math.ceil((count + ACTION_COUNT) / columns))
        buttons = [
            _participant_button(participant, index % columns + 1,
                                index // columns * height + 1, is_slider)
            for index, participant in enumerate(participants)
        ]

    buttons.extend(_action_buttons(columns, rows))

    return {
        "background": "#383838",
        "columns": columns,
        "rows": rows,
        "square_cells": True,
        "refresh_url": REFRESH_URL,
        "buttons": buttons,
    }
