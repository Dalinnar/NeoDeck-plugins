from app.buttons.registry import Registry, Select
from voicemod import functions

buttons = Registry("voicemod")

# open_soundboard() and open_voices() are in assets/voicemod.js
buttons.frontend("$open_soundboard('{soundboard}')", category="voicemod", name="open_soundboard",
                 inputs=[Select("soundboard", url="/voicemod/soundboards_list")])
buttons.frontend("$open_voices()", category="voicemod", name="open_voices")


@buttons.action("/voicemod_toggleBackground", category="voicemod", name="toggleBackground")
def toggle_background():
    functions.toggleBackground()


@buttons.action("/voicemod_toggleVoiceChanger", category="voicemod", name="toggleVoiceChanger")
def toggle_voice_changer():
    functions.toggleVoiceChanger()


@buttons.action("/voicemod_toggleHearMyVoice", category="voicemod", name="toggleHearMyVoice")
def toggle_hear_my_voice():
    functions.toggleHearMyVoice()
