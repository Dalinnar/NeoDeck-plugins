# __init__.py

from flask import Blueprint
from obs_studio.routes import *
from obs_studio.catalogue import buttons

plugin_name = 'obs_studio'
plugin_version = "1.4.0"
creators = ["Dalinnar"]
description = "A powerful NeoDeck plugin for OBS Studio that lets you control scenes, sources, audio, and more with a single press."

plugin = Blueprint(plugin_name, __name__)

plugin.metadata = {
    "name": plugin_name,
    "version": plugin_version,
    "creators": creators,
    "description": description,
    "icon": "assets/icon.jpg"
}

plugin.settings = {
    "check_connection": {
        "type": "status",
        "endpoint": "/obs/check_connection",
    },
    "obs_guide": {
        "type": "link",
        "href": "https://github.com/obsproject/obs-websocket/blob/master/docs/generated/protocol.md",
    },
    "server_port": {
        "type": "number",
        "default": 4455,
    },
    "server_password": {
        "type": "text",
        "default": "",
        "secret": True,
    },
}

# Buttons and their commands: see catalogue.py
plugin.buttons = buttons

plugin.monitors = {}

# ── routes ────────────────────────────────────────────────────────────────────
plugin.add_url_rule('/obs/get_scenes',        view_func=get_scene_list_page)
plugin.add_url_rule('/obs/get_sources',       view_func=get_source_list_page)
plugin.add_url_rule('/obs/get_audio_sources', view_func=get_audio_source_list_page)
plugin.add_url_rule('/obs/sources',           view_func=dynamic_sources)
plugin.add_url_rule('/obs/scenes',            view_func=dynamic_scenes)
plugin.add_url_rule('/obs/check_connection',  view_func=check_connection)