"""Talking to Spotify: connecting an account and what the buttons do."""
import html
import os
import re
import secrets

import spotipy
from flask import jsonify, redirect, request, url_for
from spotipy.cache_handler import CacheFileHandler
from spotipy.oauth2 import SpotifyOAuth, SpotifyOauthError

from app.server.security import is_this_pc
from app.utils.logger import log
from settings import BASE_DIR, get_port, get_settings

PLUGIN_NAME = "spotify_connect"
# the login token; plugin_data is never committed or sent to the deck
TOKEN_PATH = os.path.join(BASE_DIR, "plugin_data", PLUGIN_NAME, "token.json")

SCOPES = (
    "user-library-modify user-library-read "
    "user-read-playback-state user-modify-playback-state user-read-currently-playing "
    "playlist-read-private playlist-read-collaborative "
    "playlist-modify-private playlist-modify-public "
    "user-follow-modify user-follow-read"
)

NOT_CONNECTED = ("Spotify is not connected. On the PC, open NeoDeck's settings "
                 "and use 'Connect to Spotify'.")

_login_state = None  # proves that a login answer belongs to a login started here


# =========================
# ACCOUNT
# =========================

def get_oauth() -> SpotifyOAuth:
    settings = get_settings(PLUGIN_NAME)
    client_id = (settings.get("client_id") or "").strip()
    client_secret = (settings.get("client_secret") or "").strip()
    if not client_id or not client_secret:
        raise RuntimeError("Enter your Spotify app's Client ID and Client Secret in the settings.")

    os.makedirs(os.path.dirname(TOKEN_PATH), exist_ok=True)
    return SpotifyOAuth(
        client_id=client_id,
        client_secret=client_secret,
        # must be added, exactly like this, to the app on Spotify's dashboard
        redirect_uri=f"http://127.0.0.1:{get_port()}/callback",
        scope=SCOPES,
        cache_handler=CacheFileHandler(cache_path=TOKEN_PATH),
        open_browser=False,
    )


def get_spotify_client() -> spotipy.Spotify:
    oauth = get_oauth()
    try:
        # also renews the token when it has expired
        token = oauth.validate_token(oauth.cache_handler.get_cached_token())
    except SpotifyOauthError as e:
        log.error(f"Spotify refused to renew the login: {e}")
        raise RuntimeError(NOT_CONNECTED) from e
    if not token:
        # without this check spotipy would wait for input in a console
        raise RuntimeError(NOT_CONNECTED)
    return spotipy.Spotify(auth_manager=oauth)


def _page(title, text=""):
    return (f"<h1>{html.escape(title)}</h1><p>{html.escape(text)}</p>"
            '<a href="/">Go back</a>')


def spotyconect():
    global _login_state
    if not is_this_pc():
        return _page("Connect Spotify on the PC",
                     "Spotify only sends the login back to the PC NeoDeck runs on."), 403
    _login_state = secrets.token_urlsafe(24)
    try:
        return redirect(get_oauth().get_authorize_url(state=_login_state))
    except RuntimeError as e:
        return _page("Spotify is not set up yet", str(e))


def callback():
    global _login_state
    expected, _login_state = _login_state, None  # a login answer is used once
    state = request.args.get("state", "")
    if not is_this_pc() or not expected or not secrets.compare_digest(state, expected):
        return _page("That login can't be used",
                     "Start again with 'Connect to Spotify' in NeoDeck's settings."), 403

    code = request.args.get("code")
    if not code:
        return _page("Spotify was not connected", request.args.get("error", ""))
    try:
        get_oauth().get_access_token(code, as_dict=False, check_cache=False)
    except Exception as e:
        log.exception(e, "Could not log in to Spotify")
        return _page("Spotify was not connected", str(e))
    return redirect(url_for(f"{PLUGIN_NAME}.status"))


def status():
    try:
        user = get_spotify_client().current_user()
    except Exception as e:
        return _page("Spotify is not connected", str(e))
    return _page(f"Connected to Spotify as {user.get('display_name') or user.get('id')}")


# =========================
# HELPERS
# =========================

def _device_id(sp):
    """The device that is playing, or any that Spotify is open on."""
    devices = sp.devices()["devices"]
    if not devices:
        raise RuntimeError("Open Spotify on a device first.")
    return next((d for d in devices if d.get("is_active")), devices[0])["id"]


def _playback(sp):
    playback = sp.current_playback()
    if not playback:
        raise RuntimeError("Nothing is playing on Spotify.")
    return playback


def _current_song(sp):
    playing = sp.current_user_playing_track()
    song = playing and playing.get("item")
    if not song or song.get("type") != "track" or not song.get("id"):
        raise RuntimeError("No song from Spotify is playing.")
    return song


def playlist_id(value):
    """The id in a playlist link or Spotify URI; a plain id is returned as is."""
    match = re.fullmatch(
        r"(?:spotify:playlist:|https?://open\.spotify\.com/(?:[\w-]+/)?playlist/)?"
        r"([0-9A-Za-z]+)/?(?:[?#].*)?",
        value.strip())
    if not match:
        raise ValueError("That is not a Spotify playlist link.")
    return match.group(1)


# =========================
# BUTTONS
# =========================

def get_user_playlists():
    """{id: name} of the user's playlists, for the button's list."""
    try:
        sp = get_spotify_client()
        playlists, page = {}, sp.current_user_playlists()
        while page:
            playlists.update((p["id"], p["name"]) for p in page["items"] if p)
            page = sp.next(page) if page.get("next") else None
        return jsonify(playlists)
    except Exception as e:
        log.error(f"Could not list the Spotify playlists: {e}")
        return jsonify({})


def add_to_playlist(playlist):
    sp = get_spotify_client()
    sp.playlist_add_items(playlist_id(playlist), [_current_song(sp)["id"]])


def remove_from_playlist(playlist):
    sp = get_spotify_client()
    sp.playlist_remove_all_occurrences_of_items(playlist_id(playlist), [_current_song(sp)["id"]])


def play_playlist(playlist):
    sp = get_spotify_client()
    sp.start_playback(device_id=_device_id(sp),
                      context_uri=f"spotify:playlist:{playlist_id(playlist)}")


def play_pause():
    sp = get_spotify_client()
    playback = sp.current_playback()
    if playback and playback["is_playing"]:
        sp.pause_playback(device_id=_device_id(sp))
    else:
        sp.start_playback(device_id=_device_id(sp))


def next_track():
    sp = get_spotify_client()
    sp.next_track(device_id=_device_id(sp))


def previous_track():
    sp = get_spotify_client()
    sp.previous_track(device_id=_device_id(sp))


def shuffle_toggle():
    sp = get_spotify_client()
    sp.shuffle(not _playback(sp).get("shuffle_state"), device_id=_device_id(sp))


def repeat_toggle():
    """off -> the playlist -> the song -> off"""
    sp = get_spotify_client()
    following = {"off": "context", "context": "track", "track": "off"}
    mode = following.get(_playback(sp).get("repeat_state"), "off")
    sp.repeat(mode, device_id=_device_id(sp))


def set_volume(volume):
    sp = get_spotify_client()
    sp.volume(max(0, min(100, int(float(volume)))), device_id=_device_id(sp))


def follow_artist():
    sp = get_spotify_client()
    sp.user_follow_artists([_current_song(sp)["artists"][0]["id"]])


def unfollow_artist():
    sp = get_spotify_client()
    sp.user_unfollow_artists([_current_song(sp)["artists"][0]["id"]])


def toggle_like_song():
    sp = get_spotify_client()
    song = [_current_song(sp)["id"]]
    if sp.current_user_saved_tracks_contains(song)[0]:
        sp.current_user_saved_tracks_delete(song)
    else:
        sp.current_user_saved_tracks_add(song)
