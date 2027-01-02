from app.buttons.registry import Registry, Select, Text

from . import functions, live

buttons = Registry("streamelements")

CATEGORY = "streamelements"
ON_RED = {"background_color": "#da373c", "text_color": "#ffffff"}


def _look(image):
    return {"image": image, "image_size": "55%"}


# ---- alerts and overlays

def _toggle(command, name, image, state_key, run, on_image=None):
    # live: the state is kept by the events connection, so reading is free
    on = {**ON_RED, **({"image": on_image} if on_image else {})}
    button = buttons.toggle(command, category=CATEGORY, name=name, live=True,
                            on_appearance=on, **_look(image))
    button.run(run)
    button.state(lambda: live.state[state_key])


_toggle("/streamelements_alerts_pause", "Pause alerts", "pause.svg", "alerts_paused",
        functions.toggle_alerts_pause, "play.svg")
_toggle("/streamelements_alerts_mute", "Mute alerts", "sound.svg", "alerts_muted",
        functions.toggle_alerts_mute, "muted.svg")


@buttons.action("/streamelements_skip", category=CATEGORY, name="Skip alert", **_look("skip.svg"))
def skip_alert():
    functions.overlay_action("skip")


@buttons.action("/streamelements_reload", category=CATEGORY, name="Reload overlays",
                **_look("reload.svg"))
def reload_overlays():
    functions.overlay_action("reload")


@buttons.action("/streamelements_overlay", category=CATEGORY, name="Alert control",
                inputs=[Select("action", required=True, options={
                    "pause": "Pause", "unpause": "Resume", "mute": "Mute",
                    "unmute": "Unmute", "skip": "Skip", "reload": "Reload"})],
                **_look("bell.svg"))
def alert_control(action):
    functions.overlay_action(action)


# ---- chat bot

@buttons.action("/streamelements_say", category=CATEGORY, name="Say in chat",
                inputs=[Text("message", required=True)], **_look("chat.svg"))
def say(message):
    functions.say(message)


_toggle("/streamelements_bot_mute", "Mute bot", "bot.svg", "bot_muted", functions.toggle_bot_mute)


@buttons.action("/streamelements_bot_join", category=CATEGORY, name="Bot join", **_look("bot.svg"))
def bot_join():
    functions.bot_join()


@buttons.action("/streamelements_bot_leave", category=CATEGORY, name="Bot leave", **_look("leave.svg"))
def bot_leave():
    functions.bot_leave()


def _switch(command, name, kind, field, image):
    """An on/off button for one timer or chat command."""
    button = buttons.toggle(command, category=CATEGORY, name=name, live=True,
                            inputs=[Select(field, required=True,
                                           url=f"/streamelements/options/{kind}")],
                            on_appearance={"background_color": "#1f7a4d", "text_color": "#ffffff"},
                            **_look(image))

    if field == "timer":
        button.run(lambda timer: functions.toggle_enabled(kind, timer))
        button.state(lambda timer: functions.is_enabled(kind, timer))
    else:
        button.run(lambda chat_command: functions.toggle_enabled(kind, chat_command))
        button.state(lambda chat_command: functions.is_enabled(kind, chat_command))


_switch("/streamelements_timer", "Timer on or off", "timers", "timer", "timer.svg")
_switch("/streamelements_command", "Command on or off", "commands", "chat_command", "command.svg")


# ---- song requests

_toggle("/streamelements_song", "Play or pause requests", "music.svg", "song_playing",
        functions.toggle_song, "pause.svg")


@buttons.action("/streamelements_add_song", category=CATEGORY, name="Add song",
                inputs=[Text("video", required=True, placeholder="YouTube link or id")],
                **_look("add.svg"))
def add_song(video):
    functions.add_song(video)


# ---- live folders (scripts/streamelements.js)

for _name, _folder, _image in (("Activity feed", "activities", "activity.svg"),
                               ("Song queue", "songs", "queue.svg"),
                               ("Redemptions", "redemptions", "store.svg"),
                               ("Contests", "contests", "trophy.svg"),
                               ("Giveaways", "giveaways", "gift.svg")):
    buttons.frontend(f"$streamelements_folder('{_folder}')", category=CATEGORY, name=_name,
                     **_look(_image))


# ---- figures

session = buttons.monitor("streamelements_session", functions.read_session,
                          category=CATEGORY, group="stats")
for _field, _name in (("follower_latest", "Latest follower"),
                      ("subscriber_latest", "Latest subscriber"),
                      ("tip_latest", "Latest tip"),
                      ("followers_session", "Followers this stream"),
                      ("subscribers_session", "Subscribers this stream"),
                      ("tips_session", "Tips this stream")):
    session.value(_field, name=_name)

buttons.monitor("streamelements_song", functions.read_song,
                category=CATEGORY, group="stats").value("title", name="Current song")


# ---- touch presets

def _step(icon, command, **extra):
    return {"icon": icon, "actions": [{"command": command}], **extra}


def _preset(command, name, data):
    # NeoDeck versions without touch buttons don't know `data`: skip these there
    try:
        buttons.frontend(command, category=CATEGORY, group="touch", name=name, data=data,
                         blank_img=True, image="", image_size="")
    except TypeError:
        pass


_preset("#swipe", "Alerts swipe", {"gestures": {
    "tap": _step("pause", "/streamelements_overlay pause"),
    "up": _step("play", "/streamelements_overlay unpause"),
    "down": _step("mute", "/streamelements_overlay mute"),
    "left": _step("volume_up", "/streamelements_overlay unmute"),
    "right": _step("reload", "/streamelements_overlay reload"),
}})
_preset("#radial", "Stream menu", {"icon": "star", "items": [
    _step("reload", "/streamelements_reload", label="Reload"),
    _step("play", "/streamelements_say Starting soon!", label="Starting"),
    _step("pause", "/streamelements_say Be right back!", label="Break"),
    _step("mute", "/streamelements_bot_mute", label="Bot mute"),
]})
