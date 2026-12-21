import os
from xml.sax.saxutils import escape
import json
from io import BytesIO
from urllib.parse import unquote_plus

import requests
from flask import Flask, Response, render_template, request
from dotenv import load_dotenv, find_dotenv
from colorthief import ColorThief
from base64 import b64encode

load_dotenv(find_dotenv())

SPOTIFY_CLIENT_ID = os.getenv("SPOTIFY_CLIENT_ID")
SPOTIFY_SECRET_ID = os.getenv("SPOTIFY_SECRET_ID")
SPOTIFY_REFRESH_TOKEN = os.getenv("SPOTIFY_REFRESH_TOKEN")
SPOTIFY_TOKEN = ""

SPOTIFY_TOKEN_URL = "https://accounts.spotify.com/api/token"
SPOTIFY_CURRENTLY_PLAYING_URL = "https://api.spotify.com/v1/me/player/currently-playing"
SPOTIFY_RECENTLY_PLAYED_URL = "https://api.spotify.com/v1/me/player/recently-played?limit=1"

with open(os.path.join(os.path.dirname(__file__), "disco-ball.gif"), "rb") as icon:
    PLACEHOLDER_IMAGE = b64encode(icon.read()).decode("ascii")
BAR_COUNT = 60
THEMES = ["light", "dark"]

app = Flask(__name__)


def getAuth():
    return b64encode(f"{SPOTIFY_CLIENT_ID}:{SPOTIFY_SECRET_ID}".encode()).decode("ascii")


def refreshToken():
    response = requests.post(
        url=SPOTIFY_TOKEN_URL,
        data={
            "grant_type": "refresh_token",
            "refresh_token": SPOTIFY_REFRESH_TOKEN,
        },
        headers={"Authorization": f"Basic {getAuth()}"},
        timeout=4,
    )
    if response.status_code == 400 and response.json().get("error") == "invalid_grant":
        app.logger.error("Spotify invalid_grant. Reauthorize and replace SPOTIFY_REFRESH_TOKEN.")
    response.raise_for_status()
    return response.json()["access_token"]


def get(url):
    global SPOTIFY_TOKEN
    for attempt in range(2):
        if not SPOTIFY_TOKEN:
            SPOTIFY_TOKEN = refreshToken()
        response = requests.get(
            url, headers={"Authorization": f"Bearer {SPOTIFY_TOKEN}"}, timeout=4
        )
        if response.status_code == 401 and attempt == 0:
            SPOTIFY_TOKEN = ""
            continue
        response.raise_for_status()
        return {} if response.status_code == 204 else response.json() or {}


def getTemplate():
    with app.open_resource("templates.json") as config:
        templates = json.load(config)
    return templates["templates"][templates["current-theme"]]


def artwork(item):
    images = (item.get("album") or item.get("show") or {}).get("images") or item.get("images") or []
    if images:
        try:
            response = requests.get(images[min(1, len(images)-1)]["url"], timeout=3)
            response.raise_for_status()
            palette = ColorThief(BytesIO(response.content)).get_palette(4)
            if len(palette) >= 4:
                return b64encode(response.content).decode("ascii"), palette
        except Exception:
            app.logger.warning("Could not render Spotify artwork")
    return PLACEHOLDER_IMAGE, [(29, 185, 84), (51, 166, 139), (84, 146, 200), (152, 108, 198)]


def makeSVG(item, theme, status=None):
    item = item or {}
    artist = next((a for a in item.get("artists") or [] if a), item.get("show") or {})
    title = item.get("name")
    artist_name = artist.get("name")
    uri = item.get("uri") or ""
    if item.get("is_local") or uri.startswith("spotify:local:"):
        # spotify:local:artist:album:title:duration
        parts = uri.split(":")
        if uri.startswith("spotify:local:") and len(parts) == 6:
            artist_name = artist_name or unquote_plus(parts[2])
            title = title or unquote_plus(parts[4])
        title = title or "Local file"
        if not artist_name and title != "Local file":
            artist_name = "Local file"
    image, palette = artwork(item)
    return render_template(
        getTemplate(), theme=theme, image=image, barPalette=palette,
        imageType="gif" if image == PLACEHOLDER_IMAGE else "png",
        barCount=0 if status else BAR_COUNT, status=status,
        songName=escape(title or "Spotify"),
        artistName=escape(artist_name or ""),
        songURI=(item.get("external_urls") or {}).get("spotify"),
        artistURI=(artist.get("external_urls") or {}).get("spotify"),
    )


@app.route("/", defaults={"path": ""})
@app.route("/<path:path>")
def catch_all(path):
    theme = next((t for t in THEMES if t.lower() == request.args.get('theme')), "light")

    try:
        data = get(SPOTIFY_CURRENTLY_PLAYING_URL)
        item = data.get("item")
        status = None
        if data.get("is_playing") and not item:
            item = {"name": "Now playing", "artists": [{"name": "Track details unavailable"}]}
        elif not data.get("is_playing"):
            recent = get(SPOTIFY_RECENTLY_PLAYED_URL).get("items") or []
            item = recent[0].get("track") if recent else None
            status = "Last played" if item else "Nothing playing"
    except (requests.RequestException, ValueError, KeyError) as error:
        app.logger.warning("Spotify playback unavailable (%s)", type(error).__name__)
        item, status = None, "Playback unavailable"

    return Response(
        response=makeSVG(item, theme, status),
        status=200,
        mimetype="image/svg+xml",
        headers={
            "Cache-Control": "no-store, max-age=0"
        }
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", debug=True, port=os.getenv("PORT") or 5001)
