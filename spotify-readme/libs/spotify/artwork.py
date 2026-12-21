"""Load a cover once and keep it even if palette extraction fails."""

import logging
from base64 import b64encode
from colorsys import hls_to_rgb, rgb_to_hls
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


def accent_color(colors, dark):
    """Preserve the cover's most vivid hue with a readable theme-specific tone."""
    rgb = max(colors, key=lambda color: max(color) - min(color))
    hue, _, saturation = rgb_to_hls(*(channel / 255 for channel in rgb))
    # Bound contrast against the strongest tint under the labels, including
    # saturated yellows and blues whose perceived brightness differs widely.
    surface = (16, 21, 29) if dark else (255, 255, 255)
    for step in range(31):
        lightness = (0.74 + step / 100) if dark else (0.36 - step / 100)
        rgb = hls_to_rgb(hue, min(1, lightness), min(saturation, 0.82))
        accent = bytes(round(c * 255) for c in rgb)
        background = [round(0.86 * b + 0.14 * c) for b, c in zip(surface, accent)]
        a, b = sorted((_luminance(accent), _luminance(background)))
        if (b + 0.05) / (a + 0.05) >= 4.6:
            return "#" + accent.hex()
    return "#ffffff" if dark else "#000000"


def _luminance(rgb):
    def linear(channel):
        c = channel / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return sum(weight * linear(c) for weight, c in zip((0.2126, 0.7152, 0.0722), rgb))
