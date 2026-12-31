# discord_control (plugin de NeoDeck)

Controla mute/deafen, canal de voz, y volumen/mute de otros
participantes de la llamada actual, directamente desde botones de
NeoDeck, usando el protocolo RPC local oficial de Discord (via la
libreria [`pypresence`](https://github.com/qwertyquerty/pypresence)).

---

## 1. Como crear la app en el Discord Developer Portal (paso a paso)

Este paso lo tenes que hacer una sola vez.

1. Entra a <https://discord.com/developers/applications> y logueate con
   tu cuenta de Discord.
2. Click en **New Application**, ponele un nombre (ej. "NeoDeck") y
   aceptá los terminos.
3. En el menu lateral, entra a **OAuth2 > General**.
4. En **Redirects**, click en **Add Redirect** y agrega exactamente:
   ```
   https://localhost/
   ```
   (con la barra final incluida — tiene que matchear byte a byte con lo
   que configures en `discord_redirect_uri` en los settings del
   plugin).
5. Guarda los cambios (**Save Changes**).
6. En la misma pantalla de **OAuth2 > General** (o en **General
   Information**) vas a encontrar:
   - **Client ID** → copialo en el setting `discord_client_id` del
     plugin, dentro de NeoDeck.
   - **Client Secret** → click en "Reset Secret" si nunca lo generaste,
     copialo en `discord_client_secret`. **Tratalo como una contrasena**:
     no lo compartas ni lo pegues en chats/capturas.
7. Guarda los settings del plugin en NeoDeck.

> El plugin pide la autorizacion **una sola vez**. Si la rechazas o falla,
> usa el boton **Authorize in Discord** en los settings del plugin.

La primera vez que el plugin intente conectarse, Discord te va a
mostrar un **prompt de autorizacion dentro del cliente de Discord**
pidiendote que aceptes que esta aplicacion controle tu configuracion de
voz. Tenes que aceptarlo manualmente ahi. Una vez aceptado, el plugin
guarda el token de forma persistente y no te lo va a volver a pedir
(salvo que borres el archivo de tokens o revoques el acceso desde
Discord).

---

## 2. Limitaciones (son de Discord, no del plugin)

- **Solo una aplicacion a la vez puede controlar la configuracion de
  voz de Discord.** Si tenes otra app similar corriendo (Logitech G
  HUB, otro plugin de Stream Deck con integracion de Discord, etc.),
  desactivala antes de usar este plugin — si no, las llamadas RPC van a
  fallar o ser ignoradas.
- **El estado de mute/deafen aplicado por RPC solo persiste mientras
  el plugin sigue corriendo.** Si cerras NeoDeck, Discord no garantiza
  que el estado se mantenga tal cual quedo.
- **Si Discord no esta abierto**, la conexion IPC va a fallar. El
  plugin no se cae por esto: reintenta la conexion en background cada
  10 segundos (tambien si Discord se cierra o reinicia), y cualquier
  comando ejecutado mientras tanto **falla** en NeoDeck (el boton parpadea
  y las multi-acciones se detienen).

---

## 3. Comandos expuestos

| Comando | Descripcion |
|---|---|
| `/discord_toggle_mute` | Alterna mute |
| `/discord_toggle_deafen` | Alterna deafen |
| `/discord_set_mute <true\|false>` | Fija el estado de mute |
| `/discord_set_deafen <true\|false>` | Fija el estado de deafen |
| `/discord_join_voice_channel <channel_id>` | Se une a un canal de voz por ID (fuerza el cambio si ya estas en otro) |
| `/discord_leave_voice_channel` | Sale del canal de voz actual |
| `/discord_set_user_volume <user_id> <0-200>` | Ajusta el volumen local de un usuario en la llamada |
| `/discord_set_user_mute <user_id> <true\|false>` | Mutea/desmutea localmente a un usuario en la llamada |
| `/discord_toggle_user_mute <user_id>` | Alterna el mute local de un usuario |
| `!discord_set_user_volume <user_id> <0-200>` | Volumen de un usuario (slider) |
| `!discord_input_volume <0-100>` | Volumen del microfono (slider) |
| `!discord_output_volume <0-200>` | Volumen de salida (slider) |

### Sobre `join`/`leave` y `force`

`pypresence.Client.select_voice_channel()` tiene dos bugs que lo hacen
inutilizable para esto: nunca manda `force` (Discord rechaza cambiar de
canal, o salir, si ya estas en uno, con el error *"User is already
joined to a voice channel."*), y convierte `None` al string literal
`"None"` en vez de `null`. Por eso `join_voice_channel`/
`leave_voice_channel` arman el payload RPC a mano
(`_select_voice_channel_raw` en `functions.py`) en vez de usar el
wrapper de la libreria.

### Sobre los IDs de usuario/canal

`/discord_join_voice_channel` pide un `channel_id` numerico (snowflake
de Discord), no un nombre. Para copiarlo: en Discord, andá a
**Ajustes de Usuario > Avanzado**, activá **Modo de Desarrollador**, y
click derecho sobre el canal → **Copiar ID de canal**.

Para mute/volumen de un usuario especifico usá la carpeta **"Current
Call"** (ver seccion 4) en vez de escribir el `user_id` a mano — ya
viene resuelto con foto y nombre. El comando manual
`/discord_set_user_mute`/`/discord_set_user_volume` sigue disponible
por si preferis un boton fijo para alguien puntual.

### Funciones que NO se implementaron (a proposito)

El plugin Discord de Elgato/Stream Deck tambien ofrece **toggle de
camara**, **toggle de screen share**, **cambio de dispositivo de
audio**, y **Rich Presence**. Evaluamos varias y decidimos NO
implementar camara/screen share:

- La libreria `pypresence` **no expone metodos** para `TOGGLE_VIDEO` ni
  `TOGGLE_SCREENSHARE` — solo estan documentados en una referencia no
  oficial del protocolo RPC (`docs.discord.food`, "Discord
  Userdoccers"), no en la documentacion oficial de Discord.
- Esos comandos requieren los scopes `rpc.video.write` y
  `rpc.screenshare.write`, que no forman parte del set estandar de
  scopes OAuth2 que Discord otorga a aplicaciones de terceros. Es
  probable que Elgato tenga un permiso especial como partner oficial
  que una app comun no puede conseguir.
- Implementarlos requeriria armar paquetes RPC "a mano" sin garantia de
  que Discord los acepte. Preferimos no enviar algo que probablemente
  falle en silencio o rompa la conexion RPC para todo lo demas.

Cambio de dispositivo de audio y Rich Presence si estaban implementados
en una version anterior de este plugin, pero se sacaron por decision
del usuario (no se usaban). El codigo de referencia sigue disponible en
el historial de versiones si hace falta reincorporarlos.

## 4. "Current Call" — carpeta dinamica de participantes

El boton **Current Call** abre una carpeta generada al vuelo (no vive en
`buttons.json`). Por cada persona en tu canal de voz (sin contarte) hay **un solo control de
volumen** (0-200) con su avatar y nombre: knob o slider vertical segun el
setting `call_volume_format`. Tocar un knob la mutea (volumen 0) y volver a
tocarlo recupera el volumen. En formato slider se arrastra a 0.

Color de fondo: verde = se la puede oir; amarillo = esta muteada o
ensordecida de su lado; rojo = la muteaste desde Discord (subirle el
volumen la desmutea).

Abajo a la derecha estan tus botones de deafen, mute y volver. El tamano de
la grilla se calcula segun la cantidad de gente para que los botones queden
cuadrados (`square_cells`) y la carpeta sea apaisada.

La carpeta se **actualiza sola** cuando alguien entra, sale o se mutea: la
respuesta incluye `refresh_url`, y NeoDeck la vuelve a pedir mientras la
carpeta esta abierta. Requiere una version de NeoDeck con soporte para
`refresh_url`.

El estado de toggles y sliders se actualiza en vivo gracias a
`plugin.live_getters`; las lecturas se cachean 0.8 s para no consultar a
Discord una vez por boton.

Si no estas conectado o no estas en un canal de voz, la carpeta muestra un
mensaje y se actualiza sola cuando eso cambia.

### Por que el slider usa "!" y no "/"

NeoDeck solo dibuja un slider o knob si el comando empieza con `!`. Pide el
valor actual con el getter (el comando sin valor) y agrega el valor al
final al soltar.

### Fotos de perfil

Las fotos pasan por `GET /discord_control/avatar_proxy?url=<cdn_url>`, que
solo permite `https://cdn.discordapp.com` y las sirve desde NeoDeck.

## 5. Monitors expuestos

- `discord_mute_state` — estado real de mute, leido via
  `GET_VOICE_SETTINGS` (nunca asumido localmente).
- `discord_deafen_state` — estado real de deafen.

## 6. Settings del plugin

- `discord_client_id` (texto, obligatorio)
- `discord_client_secret` (texto, obligatorio, oculto en la UI)
- `discord_redirect_uri` (texto, default `https://localhost/`, casi
  nunca hace falta cambiarlo)
- `connection_status` — indicador de estado (conectado o no)
- `authorize` — boton para volver a pedir la autorizacion en Discord
- `call_volume_format` — `knob` o `slider` en Current Call

---

## 7. Seguridad de las credenciales

- `discord_client_secret` nunca se imprime en logs ni consola.
- Los tokens de acceso/refresh se guardan en
  `plugin_data/discord_control/discord_control_tokens.dat`, relativo
  al directorio de trabajo raiz desde donde se ejecuta NeoDeck,
  ofuscados en base64. **Esto no es cifrado fuerte** — solo evita que
  queden a simple vista si alguien abre el archivo por error.
  Cualquiera con acceso al filesystem de la maquina donde corre
  NeoDeck podria recuperarlos igual. Trata esa maquina como confiable.
  (En versiones anteriores del plugin se guardaban junto al codigo del
  plugin, pero como NeoDeck lo carga via `importlib` esa ruta no era
  estable entre reinicios y el token se perdia cada vez — por eso se
  movio a una carpeta anclada al directorio raiz de la app.)
- Todo el acceso al `Client` de `pypresence` esta serializado con un
  `threading.RLock()` (`_client_lock` en `functions.py`), porque no es
  thread-safe: si el servidor de NeoDeck atiende varios `get`/comando
  en paralelo (tipico al abrir "Current Call", que dispara un `get`
  por cada slider de participante casi al mismo tiempo), dos threads
  llamando al mismo `Client` a la vez hacian que uno reventara con
  `RuntimeError: This event loop is already running`, y esa accion de
  boton se perdia en silencio. Ahora esas llamadas se serializan y
  cualquier error se devuelve como mensaje ("Discord RPC ocupado,
  reintenta.") en vez de tirar la excepcion.

---

## 8. Notas de desarrollo

- Los settings se leen en runtime via `current_app.get_settings(plugin_name)`
  (no via un import directo — no existe un modulo `app.utils.settings`
  importable desde codigo de plugin; ver `settings.md` de NeoDeck para
  el detalle). El loader de NeoDeck registra el schema (`plugin.settings`)
  automaticamente bajo la categoria `discord_control` al cargar el
  plugin, en una segunda pasada despues de que TODOS los plugins
  terminaron de cargar — por eso el arranque de la conexion en
  background se hace desde `plugin.init`, no a nivel de modulo.
- `buttons.json` sigue la convencion confirmada: la clave del boton ES
  el texto mostrado (sin `label`/`name` como campo separado).
- `scripts/discord_control.js` se copia automaticamente por el loader
  de NeoDeck (cualquier carpeta llamada `scripts` o `assets` en la raiz
  del plugin se copia a `/temp` con el nombre prefijado).
- Solo se incluye `languages/en_US.lang` a proposito (sin otros idiomas
  por ahora).
