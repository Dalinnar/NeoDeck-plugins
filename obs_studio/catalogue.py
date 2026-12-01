from app.buttons.registry import Registry, Select, Text, TextArea
from obs_studio import functions

# Not live: each call opens its own connection to OBS.
buttons = Registry("obs_studio")


def _obs():
    return functions.get_obs_manager()


def _required(value, what):
    if not value:
        raise ValueError(f"Choose {what}")
    return value


@buttons.action("/obs_change_scene", category="obs_studio", name="change_screne",
                inputs=[Select("obs_scene", url="/obs/get_scenes")])
def change_scene(obs_scene=None):
    _obs().change_scene(_required(obs_scene, "a scene"))


# open_scenes() and open_sources() are in assets/obs_studio.js
buttons.frontend("$open_scenes()", category="obs_studio", name="open scenes")
buttons.frontend("$open_sources()", category="obs_studio", name="open sources")


@buttons.action("/obs_trigger_hotkey", category="obs_studio", name="trigger_hotkey",
                inputs=[Text("obs_hotkey")])
def trigger_hotkey(obs_hotkey=None):
    _obs().trigger_hotkey(_required(obs_hotkey, "a hotkey"))


@buttons.action("/obs_toggle_recording", category="obs_studio", name="toggle_recording",
                toggleable=True)
def toggle_recording():
    _obs().toggle_recording()


@buttons.action("/obs_start_recording", category="obs_studio", name="start_recording")
def start_recording():
    _obs().start_recording()


@buttons.action("/obs_stop_recording", category="obs_studio", name="stop_recording")
def stop_recording():
    _obs().stop_recording()


@buttons.action("/obs_toggle_streaming", category="obs_studio", name="toggle_streaming",
                toggleable=True)
def toggle_streaming():
    _obs().toggle_streaming()


@buttons.action("/obs_start_streaming", category="obs_studio", name="start_streaming")
def start_streaming():
    _obs().start_streaming()


@buttons.action("/obs_stop_streaming", category="obs_studio", name="stop_streaming")
def stop_streaming():
    _obs().stop_streaming()


@buttons.action("/obs_toggle_source", category="obs_studio", name="toggle_source",
                toggleable=True, inputs=[Select("obs_source", url="/obs/get_sources")])
def toggle_source(obs_source=None):
    _obs().toggle_source(_required(obs_source, "a source"))


volume = buttons.slider("!obs_set_volume", category="obs_studio", name="set_volume",
                        inputs=[Select("obs_source", url="/obs/get_audio_sources")])


@volume.set
def set_volume(value, obs_source=None):
    _obs().set_source_volume(_required(obs_source, "a source"), int(value))


@volume.get
def get_volume(obs_source=None):
    return _obs().get_source_volume(_required(obs_source, "a source"))


@buttons.action("/obs_toggle_virtual_camera", category="obs_studio",
                name="toggle_virual_camera", toggleable=True)
def toggle_virtual_camera():
    _obs().toggle_virtual_camera()


@buttons.action("/obs_raw_request", category="obs_studio", name="raw_ws_request",
                inputs=[Text("requestType"), TextArea("requestData")],
                format="|{requestType}| |{requestData}|")
def raw_request(requestType=None, requestData=""):
    return functions.raw_request(_required(requestType, "a request type"), requestData)
