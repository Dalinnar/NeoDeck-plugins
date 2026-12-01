from app.buttons.registry import Number, Registry, Select, Word

from . import functions

# Live: every state is read over the one open connection, with a short cache.
buttons = Registry("discord_control", live=True)

CATEGORY = "discord_control"
ON_RED = {"background_color": "#da373c", "text_color": "#ffffff"}

mute = buttons.toggle("/discord_toggle_mute", category=CATEGORY, name="Mute",
                      image="mic.svg", image_size="60%",
                      on_appearance={"image": "mic_off.svg", **ON_RED})
mute.run(functions.toggle_mute)
mute.state(functions.get_mute_state)

deafen = buttons.toggle("/discord_toggle_deafen", category=CATEGORY, name="Deafen",
                        image="headphones.svg", image_size="60%",
                        on_appearance={"image": "headphones_off.svg", **ON_RED})
deafen.run(functions.toggle_deafen)
deafen.state(functions.get_deafen_state)

mic_volume = buttons.slider("!discord_input_volume", category=CATEGORY, name="Mic Volume")


@mic_volume.set
def set_mic_volume(value):
    return functions.set_input_volume(value)


mic_volume.get(functions.get_input_volume)

output_volume = buttons.slider("!discord_output_volume", category=CATEGORY,
                               name="Output Volume", max=200)


@output_volume.set
def set_output_volume(value):
    return functions.set_output_volume(value)


output_volume.get(functions.get_output_volume)


@buttons.action("/discord_join_voice_channel", category=CATEGORY, name="Join Voice Channel",
                inputs=[Word("channel_id", required=True,
                             label="Channel ID (Discord Dev Mode > Copy Channel ID)")])
def join_voice_channel(channel_id):
    return functions.join_voice_channel(channel_id)


@buttons.action("/discord_leave_voice_channel", category=CATEGORY, name="Leave Voice Channel")
def leave_voice_channel():
    return functions.leave_voice_channel()


@buttons.action("/discord_set_user_volume", category=CATEGORY, name="Set User Volume",
                inputs=[Word("user_id", required=True, label="User ID"),
                        Number("volume", required=True, label="Volume (0-200)")])
def set_user_volume(user_id, volume):
    return functions.set_user_volume(user_id, volume)


@buttons.action("/discord_set_user_mute", category=CATEGORY, name="Toggle Mute User",
                inputs=[Word("user_id", required=True, label="User ID"),
                        Select("mute", options={"true": "Mute", "false": "Unmute"},
                               required=True, label="Mute?")])
def set_user_mute(user_id, mute):
    return functions.set_user_mute(user_id, mute)


# open_call_participants() is in scripts/discord_control.js
buttons.frontend("$open_call_participants()", category=CATEGORY, name="Current Call")
