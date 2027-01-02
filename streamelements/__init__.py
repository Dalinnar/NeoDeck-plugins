"""streamelements - NeoDeck plugin: alerts, overlays, chat bot, song requests,
store, contests and giveaways of a StreamElements channel."""
from flask import Blueprint, current_app

from . import api, functions, live, routes
from .catalogue import buttons

plugin_name = "streamelements"
plugin_version = "1.0.0"
creators = ["Dalinnar"]
description = "Control StreamElements: alerts, overlays, chat bot, song requests, redemptions, contests and giveaways."

plugin = Blueprint(plugin_name, __name__)

plugin.metadata = {
    "name": "StreamElements",
    "version": plugin_version,
    "creators": creators,
    "description": description,
    "icon": "assets/icon.jpg",
}

plugin.settings = {
    "connection_status": {"type": "status", "endpoint": "/streamelements/status"},
    "jwt_token": {"type": "password", "default": "", "secret": True},
    "token_page": {"type": "link", "url": "https://streamelements.com/dashboard/account/channels"},
}

plugin.buttons = buttons

# Commands without a button: the live folders create them.
plugin.command_map = {
    "/streamelements_replay": lambda message: functions.replay(*_arguments(message, 1)),
    "/streamelements_song_remove": lambda message: functions.remove_song(*_arguments(message, 1)),
    "/streamelements_redemption_done":
        lambda message: functions.complete_redemption(*_arguments(message, 1)),
    "/streamelements_contest": lambda message: functions.contest(*_arguments(message, 2, 3)),
    "/streamelements_giveaway": lambda message: functions.giveaway(*_arguments(message, 2)),
}


def _arguments(message, fewest, most=None):
    arguments = message.split()[1:]
    if not fewest <= len(arguments) <= (most or fewest):
        raise ValueError("Wrong number of values")
    return arguments


plugin.add_url_rule("/streamelements/status", view_func=routes.status)
plugin.add_url_rule("/streamelements/folder/<name>", view_func=routes.folder)
plugin.add_url_rule("/streamelements/options/<kind>", view_func=routes.options)
plugin.add_url_rule("/streamelements/diagnose", view_func=routes.diagnose)


def init():
    api.bind(current_app._get_current_object())
    live.start()


plugin.init = init
