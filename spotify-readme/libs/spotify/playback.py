"""Choose the item to display independently of HTTP and SVG rendering."""

from dataclasses import dataclass
from urllib.parse import unquote_plus

CURRENT = "currently-playing"
RECENT = "recently-played?limit=1"


@dataclass(frozen=True)
class Playback:
    item: dict
    status: str | None = None

    @property
    def playing(self):
        return self.status is None


def playback(get):
    data = get(CURRENT)
    item = data.get("item")
    if item and isinstance(item, dict):
        return Playback(item, None if data.get("is_playing") else "Paused")
    if data.get("is_playing"):
        return Playback(
            {"name": "Now playing", "artists": [{"name": "Track details unavailable"}]}
        )

    history = get(RECENT).get("items") or []
    if history and isinstance(history[0], dict):
        track = history[0].get("track")
        if track and isinstance(track, dict):
            return Playback(track, "Last played")
    return Playback({}, "Nothing playing")


def metadata(item):
    artist = next(
        (a for a in item.get("artists") or [] if isinstance(a, dict)),
        item.get("show") or {},
    )
    title = item.get("name")
    artist_name = artist.get("name")
    uri = item.get("uri") or ""
    if item.get("is_local") or uri.startswith("spotify:local:"):
        # spotify:local:artist:album:title:duration
        parts = uri.split(":")
        if uri.startswith("spotify:local:") and len(parts) == 6:
            artist_name = artist_name or unquote_plus(parts[2])
            title = title or unquote_plus(parts[4])
        if title and not artist_name:
            artist_name = "Local file"
        title = title or "Local file"
    return {
        "songName": title or "Spotify",
        "artistName": artist_name or "",
        "songURI": (item.get("external_urls") or {}).get("spotify"),
        "artistURI": (artist.get("external_urls") or {}).get("spotify"),
    }
