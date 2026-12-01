from app.buttons.registry import Registry, Select, Text
from spotify_connect import functions

# Not live: reading the state means calling Spotify's web service.
buttons = Registry("spotify_connect")

CATEGORY = "spotify_connect"

playlists = buttons.gestures(
    category=CATEGORY, name="manage_playlists",
    gestures=["single_click", "double_click", "hold"],
    inputs=[
        Select("playlist_options", options=["my_playlists", "playlist_link"], shared=True),
        Select("playlist", url="/spotyfy_connect/get_playlists",
               show_when="my_playlists", shared=True),
        Text("playlist", show_when="playlist_link", shared=True),
    ],
)


def _playlist(playlist):
    if not playlist:
        raise ValueError("Choose a playlist")
    return playlist


@playlists.choice("add_to_playlist", "/spotyfy_add_to_playlist", format="{playlist}")
def add_to_playlist(playlist=None):
    functions.add_to_playlist(_playlist(playlist))


@playlists.choice("remove_from_playlist", "/spotyfy_remove_from_playlist", format="{playlist}")
def remove_from_playlist(playlist=None):
    functions.remove_from_playlist(_playlist(playlist))


@playlists.choice("play_playlist", "/spotyfy_play_playlist", format="{playlist}")
def play_playlist(playlist=None):
    functions.play_playlist(_playlist(playlist))


@buttons.action("/spotify_pp", category=CATEGORY, name="play/pause")
def play_pause():
    functions.play_pause()


@buttons.action("/spotify_next", category=CATEGORY, name="next_song")
def next_song():
    functions.next_track()


@buttons.action("/spotify_previous", category=CATEGORY, name="previous_song")
def previous_song():
    functions.previous_track()


@buttons.action("/spotify_shuffle", category=CATEGORY, name="shuffle")
def shuffle():
    functions.shuffle_toggle()


@buttons.action("/spotify_repeat", category=CATEGORY, name="repeat")
def repeat():
    functions.repeat_toggle()


volume = buttons.slider("!spotify_volume", category=CATEGORY, name="set_volume", write_only=True)


@volume.set
def set_volume(value):
    functions.set_volume(value)


follow = buttons.gestures(category=CATEGORY, name="follow_artist",
                          gestures=["single_click", "hold"])


@follow.choice("follow_artist", "/spotify_follow_artist")
def follow_artist():
    functions.follow_artist()


@follow.choice("unfollow_artist", "/spotify_unfollow_artist")
def unfollow_artist():
    functions.unfollow_artist()


@buttons.action("/spotify_like_song", category=CATEGORY, name="like_song")
def like_song():
    functions.toggle_like_song()
