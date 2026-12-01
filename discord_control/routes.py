"""
routes.py

Rutas Flask del plugin discord_control.
"""

from flask import Response, jsonify, request

from . import functions


def status():
    """
    For the "status" setting: HTTP 200 only while connected, which is what
    NeoDeck shows as "Connected".
    """
    state = functions.get_connection_status()
    return jsonify(state), 200 if state["connected"] else 503


def authorize():
    """For the "Authorize" button: show Discord's prompt again."""
    functions.request_authorization()
    return jsonify({"success": True})


def call_participants():
    """
    Genera la carpeta dinamica "Current Call" (mismo patron que
    /obs/scenes y /obs/sources del plugin obs_studio: el frontend
    llama a esta ruta al abrir la carpeta y renderiza el grid
    devuelto en "data").
    """
    return jsonify({"success": True, "data": functions.generate_call_folder()})


def avatar_proxy():
    """
    Reenvia una imagen de avatar desde cdn.discordapp.com. El frontend
    nunca apunta directo al CDN de Discord (evita problemas de CSP en
    el webview de NeoDeck); en cambio usa esta ruta con ?url=<cdn_url>,
    y functions.fetch_avatar_proxy valida que el host sea realmente
    cdn.discordapp.com antes de reenviar nada.
    """
    target_url = request.args.get("url", "")
    content, content_type = functions.fetch_avatar_proxy(target_url)
    if content is None:
        return ("", 502)
    return Response(content, mimetype=content_type)
