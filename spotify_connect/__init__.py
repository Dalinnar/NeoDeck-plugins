from flask import Blueprint
import os
from spotify_connect.catalogue import buttons
from spotify_connect.functions import (
    PLUGIN_NAME, callback, get_user_playlists, spotyconect, status)

# === METADATOS DEL PLUGIN ===
plugin_name = PLUGIN_NAME
plugin_version = "1.2.0"
creators = ["Dalinnar"]
description = "Control Spotify and manage your playlists directly from your deck."

plugin = Blueprint(plugin_name, __name__)
plugin.BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Spotify
plugin.settings = {
    "conect_to_spotify": {
        "type": "link",
        "href": "/spotyconect",
    },
    "make_your_app": {
        "type": "link",
        "href": "https://developer.spotify.com/dashboard",
    },
    "client_id": {
        "type": "text",
        "default": "",
        "secret": True,
    },
    "client_secret": {
        "type": "text",
        "default": "",
        "secret": True,
    },
}

plugin.metadata = {
    "name": plugin_name,
    "version": plugin_version,
    "creators": creators,
    "description": description,
    "icon": "assets/icon.jpg"
}

# Buttons and their commands: see catalogue.py
plugin.buttons = buttons

plugin.add_url_rule("/spotyconect", view_func=spotyconect)
plugin.add_url_rule("/callback", view_func=callback)
plugin.add_url_rule("/status", view_func=status)
plugin.add_url_rule("/spotyfy_connect/get_playlists", view_func=get_user_playlists)


def init():
    pass
plugin.init = init