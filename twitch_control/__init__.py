from flask import Blueprint
from twitch_control.catalogue import buttons
from twitch_control.functions import *
from twitch_control.routes import *

plugin_name = 'twitch_control'
plugin_version = "1.2.0"
creators = ["Dalinnar"]
description = "Easily interact with your Twitch audience using powerful chat commands. Manage polls, trigger ads, send messages, and switch between chat modes. and more!"  

plugin = Blueprint(plugin_name, __name__)


# Twitch
plugin.settings = {
    "get_your_api_key_here": {
        "type": "link",
        "href": "https://twitchtokengenerator.com/",
    },
    "twitch_username": {
        "type": "text",
        "default": "",
    },
    "access_token": {
        "type": "text",
        "default": "",
        "secret": True,
    },
    "client_id": {
        "type": "text",
        "default": "",
        "secret": True,
    },
    "refresh_token": {
        "type": "text",
        "default": "",
        "secret": True,
    },
}
# PLUGIN METADATA
plugin.metadata= {
    "name": plugin_name,
    "version": plugin_version,
    "creators": creators,
    "description": description,
    "icon": "assets/icon.jpg"
}
# Buttons and their commands: see catalogue.py
plugin.buttons = buttons

def init():
    pass

plugin.init = init