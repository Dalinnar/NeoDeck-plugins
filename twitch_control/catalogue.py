from app.buttons.registry import Checkbox, Number, Registry, Text
from twitch_control import functions

# Not live: every read is one or more calls to Twitch.
buttons = Registry("twitch_control")

CATEGORY = "twitch_control"


@buttons.action("/twitch_control_send_message", category=CATEGORY, name="send_message",
                inputs=[Text("message")])
def send_message(message=None):
    if not message:
        raise ValueError("Write a message")
    return functions.send_message(message)


# ---- monitors

def read_viewers():
    return functions.get_viewer_count()


def read_supporters():
    return functions.get_latest_supporters()


buttons.monitor("twitch_live_viewers", read_viewers,
                category=CATEGORY).value(name="viewers_count")
supporters = buttons.monitor("latest_supporters", read_supporters, category=CATEGORY)
supporters.value("last_follower")
supporters.value("last_subscriber")


# ---- chat modes and ads

emotes = buttons.toggle("/twitch_control_emote_mode", category=CATEGORY, name="emote_mode")


@emotes.run
def toggle_emote_mode():
    return functions.toggle_emote_mode()


@emotes.state
def is_emote_mode():
    return functions.get_emote_mode_status()


@buttons.action("/twitch_control_execute_add", category=CATEGORY, name="execute_ad")
def execute_ad():
    return functions.execute_ad()


@buttons.action(
    "/twitch_control_make_poll", category=CATEGORY, name="make_a_poll",
    inputs=[
        Text("title", required=True),
        Text("opt1", required=True),
        Text("opt2", required=True),
        Text("opt3"),
        Text("opt4"),
        Checkbox("enable_channel_points"),
        Number("channel_points_cost", show_when="enable_channel_points"),
    ],
    format="[{title}] [{opt1}] [{opt2}] [{opt3}] [{opt4}] "
           "({enable_channel_points}) ({channel_points_cost})",
)
def make_poll(title, opt1, opt2, opt3=None, opt4=None,
              enable_channel_points=False, channel_points_cost=200):
    return functions.create_poll(
        title=title,
        choices=[choice for choice in (opt1, opt2, opt3, opt4) if choice],
        duration_sec=180,
        enable_channel_points=enable_channel_points,
        points_per_vote=int(channel_points_cost),
    )


@buttons.action("/twitch_control_end_poll", category=CATEGORY, name="end_poll")
def end_poll():
    return functions.end_active_poll()


@buttons.action("/twitch_control_toggle_slow", category=CATEGORY, name="toggle_slow_mode",
                toggleable=True, inputs=[Number("seconds")])
def toggle_slow_mode(seconds=None):
    if seconds is None:
        raise ValueError("Set the seconds between messages")
    return functions.toggle_slow_mode(int(seconds))


@buttons.action("/twitch_control_toggle_follow_mode", category=CATEGORY,
                name="toggle_follower_mode", toggleable=True)
def toggle_follower_mode():
    return functions.toggle_follow_mode()


@buttons.action("/twitch_control_toggle_sub_mode", category=CATEGORY,
                name="toggle_sub_mode", toggleable=True)
def toggle_sub_mode():
    return functions.toggle_sub_mode()
