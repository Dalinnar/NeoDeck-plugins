from app.buttons.registry import Checkbox, Registry, SystemFile, SystemFolder
from soundboard import functions

buttons = Registry("soundboard")


# The "Open soundboard" folder creates buttons with this command too.
@buttons.action("/soundboard_playsound", category="Soundboard", name="play_sound",
                inputs=[SystemFile("path"), Checkbox("repeat")], format="[{path}] {repeat}")
def play_sound(path=None, repeat=False):
    if not path:
        raise ValueError("Choose a sound file")
    functions.playsound(path, repeat)


# open_sounds_folder() is in assets/soundboard_functions.js
buttons.frontend("$open_sounds_folder('{path}')", category="Soundboard", name="open_soundboard",
                 inputs=[SystemFolder("path")])
