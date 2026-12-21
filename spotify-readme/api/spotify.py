"""Flask entry point for the README card."""

import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from pathlib import Path
from random import Random
from time import monotonic

import requests
from dotenv import load_dotenv
from flask import Flask, Response, render_template, request

# Keep direct execution via python api/spotify.py working alongside WSGI imports.
if __name__ == "__main__" and not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from libs.spotify.artwork import accent_color, artwork
from libs.spotify.client import SpotifyClient
from libs.spotify.pinboard import BOARD_BUDGET, PinboardCache
from libs.spotify.playback import Playback, metadata, playback

load_dotenv()
app = Flask(__name__)
pinboard = PinboardCache()
board_worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="pinboard")
client = SpotifyClient(
    os.getenv("SPOTIFY_CLIENT_ID"),
    os.getenv("SPOTIFY_SECRET_ID"),
    os.getenv("SPOTIFY_REFRESH_TOKEN"),
)
# XML 1.0 disallows control characters even when escaped.
INVALID_XML = re.compile(
    r"[^\x09\x0A\x0D\x20-\uD7FF\uE000-\uFFFD\U00010000-\U0010FFFF]"
)


def render_card(state, theme, cover, combined, board):
    fields = {
        key: INVALID_XML.sub("", value or "")
        for key, value in metadata(state.item).items()
    }
    # A stable decorative waveform for each track, independent of the cache.
    rng = Random(fields["songName"] + fields["artistName"])
    bars = [rng.randrange(7, 37) for _ in range(60)] if state.playing else []
    return render_template(
        "spotify.html.j2",
        theme=theme,
        combined=combined,
        board=board,
        status=state.status,
        bars=bars,
        accent=accent_color(cover["barPalette"], theme == "dark"),
        **fields,
        **cover,
    )


@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def catch_all(path):
    theme = "dark" if request.args.get("theme") == "dark" else "light"
    combined = request.args.get("layout") == "profile"
    deadline = monotonic() + BOARD_BUDGET
    pending = board_worker.submit(pinboard.get) if combined else None
    try:
        state = playback(client.get)
        cache = "public, max-age=0, s-maxage=20"
    except (requests.RequestException, ValueError, KeyError) as error:
        app.logger.warning("Spotify playback unavailable (%s)", type(error).__name__)
        state = Playback({}, "Playback unavailable")
        cache = "no-store"
    cover = artwork(state)
    board = None
    if pending is not None:
        try:
            board = pending.result(timeout=max(0, deadline - monotonic()))
        except FutureTimeout:
            pending.cancel()
            board = pinboard.board
            app.logger.warning("Stats refresh exceeded the profile wait budget")
        if board is None:
            cache = "no-store"
    return Response(
        render_card(state, theme, cover, combined, board),
        mimetype="image/svg+xml",
        headers={"Cache-Control": cache},
    )


if __name__ == "__main__":
    app.run(port=int(os.getenv("PORT", "5001")))
