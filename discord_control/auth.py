"""
auth.py

Maneja el intercambio OAuth2 (codigo -> access_token/refresh_token) y la
persistencia de esos tokens, para que el usuario no tenga que repetir el
prompt de autorizacion de Discord en cada inicio de NeoDeck.

Flujo:
1. client.authorize(client_id, scopes) hace que Discord muestre un
   prompt en la app pidiendole al usuario que autorice esta aplicacion,
   y devuelve un `code`.
2. Ese code se intercambia por un access_token / refresh_token via el
   endpoint OAuth2 estandar de Discord (https://discord.com/api/oauth2/token).
3. El access_token se pasa a client.authenticate() en cada nueva
   conexion RPC.

Persistencia de tokens:
Los tokens se guardan en `plugin_data/discord_control/` relativo al
directorio de trabajo raiz desde donde corre NeoDeck (os.getcwd()),
ofuscados en base64 (NO es cifrado fuerte, solo evita que queden a la
vista en texto plano si alguien abre el archivo por casualidad o si
termina en un log). Cualquiera con acceso al filesystem de la
instalacion de NeoDeck todavia puede recuperarlos. Trata
discord_client_secret y los tokens guardados como informacion sensible.

NOTA: antes se guardaban junto a este mismo archivo
(os.path.dirname(__file__)), pero como NeoDeck carga los plugins via
importlib esa ruta no es persistente entre reinicios de la app, asi
que el token se "perdia" y el plugin volvia a pedir autorizacion cada
vez. Se puede sobreescribir la carpeta de destino con la variable de
entorno NEODECK_PLUGIN_DATA_DIR si hace falta.
"""

import base64
import json
import os
import time

import requests

TOKEN_FILE_NAME = "discord_control_tokens.dat"
DISCORD_TOKEN_URL = "https://discord.com/api/oauth2/token"

# Scopes necesarios para leer/escribir configuracion de voz via RPC.
RPC_SCOPES = ["rpc", "rpc.voice.read", "rpc.voice.write"]

# NOTA IMPORTANTE sobre la ubicacion del archivo de tokens:
#
# NeoDeck carga los plugins dinamicamente via importlib, asi que
# `__file__` NO apunta de forma confiable a una carpeta persistente del
# plugin instalado (puede resolver a una copia temporal que se vuelve a
# extraer/borra en cada arranque de la app). Guardar el archivo de
# tokens ahi hacia que se perdiera en cada reinicio, y por eso el plugin
# pedia autorizacion de Discord cada vez.
#
# En vez de eso, igual que hace el plugin de macros con MACRO_FOLDER,
# anclamos la carpeta de datos al directorio de trabajo raiz de la app
# (os.getcwd()) — que es estable entre reinicios porque es desde donde
# se lanza el proceso principal de NeoDeck — dentro de una subcarpeta
# propia para no ensuciar la raiz ni pisar archivos de otros plugins.
DATA_FOLDER_NAME = os.path.join("plugin_data", "discord_control")


def _token_path():
    base_dir = os.environ.get("NEODECK_PLUGIN_DATA_DIR")

    if not base_dir:
        base_dir = os.path.join(os.getcwd(), DATA_FOLDER_NAME)

    os.makedirs(base_dir, exist_ok=True)
    return os.path.join(base_dir, TOKEN_FILE_NAME)


def _obfuscate(data):
    raw = json.dumps(data).encode("utf-8")
    return base64.b64encode(raw)


def _deobfuscate(blob):
    raw = base64.b64decode(blob)
    return json.loads(raw)


def save_tokens(access_token, refresh_token, expires_in):
    data = {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "obtained_at": time.time(),
        "expires_in": expires_in,
    }
    path = _token_path()
    with open(path, "wb") as f:
        f.write(_obfuscate(data))
    try:
        os.chmod(path, 0o600)
    except OSError:
        # chmod puede no aplicar en algunos filesystems (ej. Windows); no es fatal.
        pass
    print(f"[INFO] discord_control: tokens guardados en {path}")


def load_tokens():
    path = _token_path()
    if not os.path.exists(path):
        return None
    try:
        with open(path, "rb") as f:
            data = _deobfuscate(f.read())
        return data
    except (ValueError, json.JSONDecodeError, OSError) as exc:
        print(f"[WARN] discord_control: no se pudo leer el archivo de tokens ({exc}), se pedira autorizacion de nuevo")
        return None


def clear_tokens():
    path = _token_path()
    if os.path.exists(path):
        os.remove(path)


def is_token_expired(token_data, leeway_seconds=60):
    if not token_data:
        return True
    expires_at = token_data["obtained_at"] + token_data["expires_in"]
    return time.time() > (expires_at - leeway_seconds)


def exchange_code_for_token(client_id, client_secret, redirect_uri, code):
    """
    Intercambia el authorization code devuelto por client.authorize()
    por un par access_token/refresh_token. Nunca loguea client_secret
    ni los tokens resultantes.
    """
    data = {
        "client_id": client_id,
        "client_secret": client_secret,
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": redirect_uri,
    }
    response = requests.post(DISCORD_TOKEN_URL, data=data, timeout=10)
    response.raise_for_status()
    token_data = response.json()
    save_tokens(
        token_data["access_token"],
        token_data["refresh_token"],
        token_data["expires_in"],
    )
    return token_data["access_token"]


def refresh_access_token(client_id, client_secret):
    token_data = load_tokens()
    if not token_data:
        return None

    data = {
        "client_id": client_id,
        "client_secret": client_secret,
        "grant_type": "refresh_token",
        "refresh_token": token_data["refresh_token"],
    }
    try:
        response = requests.post(DISCORD_TOKEN_URL, data=data, timeout=10)
        response.raise_for_status()
    except requests.RequestException as exc:
        print(f"[WARN] discord_control: fallo al refrescar el token ({exc}); se pedira autorizacion de nuevo")
        raise

    new_token_data = response.json()
    save_tokens(
        new_token_data["access_token"],
        new_token_data["refresh_token"],
        new_token_data["expires_in"],
    )
    return new_token_data["access_token"]
