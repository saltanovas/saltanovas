"""Load a cover once and keep it even if palette extraction fails."""

import logging
from base64 import b64encode
from functools import lru_cache
from io import BytesIO
from pathlib import Path

import requests
from PIL import Image

DEFAULT = [(29, 185, 84), (51, 166, 139), (84, 146, 200), (152, 108, 198)]
logger = logging.getLogger(__name__)


def palette(image):
    small = image.convert("RGB")
    small.thumbnail((100, 100))
    colors = small.quantize(colors=4).convert("RGB").getcolors()
    return (
        [color for _, color in sorted(colors, reverse=True)]
        if colors and len(colors) == 4
        else DEFAULT
    )


def encoded(content, mime, colors=DEFAULT):
    return {
        "image": b64encode(content).decode("ascii"),
        "imageType": mime,
        "barPalette": colors,
    }


@lru_cache(maxsize=8)
def download(url):
    response = requests.get(url, timeout=3)
    response.raise_for_status()
    with Image.open(BytesIO(response.content)) as image:
        mime = image.get_format_mimetype()
        if mime not in ("image/jpeg", "image/png", "image/webp", "image/gif"):
            raise ValueError("Unsupported artwork")
        image.load()
        try:
            colors = palette(image)
        except (ValueError, OSError, RuntimeError):
            logger.warning("Using default equalizer colors")
            colors = DEFAULT
    return encoded(response.content, mime, colors)


@lru_cache(maxsize=2)
def placeholder(playing):
    path = Path(__file__).resolve().parents[2] / "api" / "disco-ball.gif"
    if playing:
        return encoded(path.read_bytes(), "image/gif")
    with Image.open(path) as image:
        still = BytesIO()
        image.save(still, format="PNG")
        return encoded(still.getvalue(), "image/png")


def artwork(state):
    item = state.item
    album = item.get("album") or item.get("show") or {}
    images = album.get("images") or item.get("images") or []
    urls = [img["url"] for img in images if isinstance(img, dict) and img.get("url")]
    if urls:
        try:
            return download(urls[1] if len(urls) > 1 else urls[0])
        except (
            requests.RequestException,
            OSError,
            ValueError,
            Image.DecompressionBombError,
        ):
            logger.warning("Could not load Spotify artwork")
    return placeholder(state.playing)
