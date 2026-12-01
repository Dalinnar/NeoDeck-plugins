"""
discord_control - NeoDeck plugin
...
"""

from flask import Blueprint, current_app

from . import functions
from . import routes

plugin_name = "discord_control"
plugin_version = "1.4.0"
creators = ["Dalinnar"]
description = "Discord voice control: mute, deafen, volumes and a live current-call folder."

plugin = Blueprint(plugin_name, __name__)

plugin.metadata = {
    "name": "Discord Control",
    "version": plugin_version,
    "creators": creators,
    "description": description,
    "icon": "assets/icon.jpg",
}

# ---------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------
plugin.settings = {
    "connection_status": {
        "type": "status",
        "endpoint": "/discord_control/status",
    },
    "authorize": {
        "type": "button",
        "action": "/discord_control/authorize",
    },
    "discord_client_id": {
        "type": "text",
        "default": "",
    },
    "discord_client_secret": {
        "type": "text",
        "default": "",
        "secret": True,
    },
    "discord_redirect_uri": {
        "type": "text",
        "default": "https://localhost/",
    },
    "developer_portal_link": {
        "type": "link",
        "url": "https://discord.com/developers/applications",
    },
    "call_volume_format": {
        "type": "select",
        "default": "knob",
        "options": {
            "knob": "Knob",
            "slider": "Slider",
        },
    },
}

# ---------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------
plugin.command_map = {
    "/discord_toggle_mute": lambda: functions.toggle_mute(),
    "/discord_toggle_deafen": lambda: functions.toggle_deafen(),
    "/discord_set_mute": lambda message: functions.set_mute(message),
    "/discord_set_deafen": lambda message: functions.set_deafen(message),
    "/discord_join_voice_channel": lambda message: functions.join_voice_channel(message),
    "/discord_leave_voice_channel": lambda: functions.leave_voice_channel(),
    "/discord_set_user_volume": lambda message: functions.set_user_volume(message),
    "/discord_set_user_mute": lambda message: functions.set_user_mute(message),
    "/discord_toggle_user_mute": lambda message: functions.toggle_user_mute(message),
    # "!" commands are drawn as sliders or knobs.
    "!discord_set_user_volume": lambda message: functions.set_user_volume(message),
    "!discord_input_volume": lambda message: functions.set_input_volume(message),
    "!discord_output_volume": lambda message: functions.set_output_volume(message),
}

# ---------------------------------------------------------------------
# Getters: current state of toggles and sliders
# ---------------------------------------------------------------------
plugin.getters = {
    "/discord_toggle_mute": lambda: functions.get_mute_state(),
    "/discord_toggle_deafen": lambda: functions.get_deafen_state(),
    "/discord_toggle_user_mute": lambda message: functions.get_user_mute(message),
    "!discord_set_user_volume": lambda message: functions.get_user_volume(message),
    "!discord_input_volume": lambda: functions.get_input_volume(),
    "!discord_output_volume": lambda: functions.get_output_volume(),
}

# NeoDeck polls these every second. All of them use the one open connection
# and a short cache, so polling is cheap.
plugin.live_getters = list(plugin.getters)

# ---------------------------------------------------------------------
# Monitors
# ---------------------------------------------------------------------
plugin.monitors = {
    "discord_mute_state": functions.get_mute_state,
    "discord_deafen_state": functions.get_deafen_state,
}

# ---------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------
plugin.add_url_rule(
    "/discord_control/status",
    view_func=routes.status,
)
plugin.add_url_rule(
    "/discord_control/call_participants",
    view_func=routes.call_participants,
)
plugin.add_url_rule(
    "/discord_control/authorize",
    view_func=routes.authorize,
    methods=["POST"],
)
plugin.add_url_rule(
    "/discord_control/avatar_proxy",
    view_func=routes.avatar_proxy,
)

# ---------------------------------------------------------------------
# Inicializacion
# ---------------------------------------------------------------------


def _make_current_settings(app):
    """
    Devuelve un callable que resuelve los settings GUARDADOS de este plugin
    usando current_app, empujando un app_context propio en cada llamada.

    Esto es necesario porque el callable se usa desde un thread en
    background (start_background_connection), donde no hay contexto de
    Flask activo por defecto — 'app' es el objeto real (no el proxy
    current_app), capturado durante bp.init() mientras el contexto
    todavia estaba vivo.
    """
    def _current_settings():
        try:
            with app.app_context():
                return app.get_settings(plugin_name) or {}
        except Exception as exc:  # noqa: BLE001 - nunca crashear el loop
            functions._log(f"No se pudo leer settings: {exc}")
            return {}

    return _current_settings


def init():
    """
    Se llama desde CustomFlask.run(), ya con app_context activo y despues
    de que load_plugins() registro los settings de TODOS los plugins
    (incluido este). Esto evita el problema de orden que existia al
    arrancar el background loop durante el import del modulo, cuando
    register_plugin_settings todavia no habia corrido para este plugin.
    """
    app = current_app._get_current_object()
    functions.start_background_connection(_make_current_settings(app))


plugin.init = init