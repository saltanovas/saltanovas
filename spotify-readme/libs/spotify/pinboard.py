"""Read the fixed profile's public stats, independently of Spotify playback."""

import logging
import os
from threading import Lock
from time import monotonic

import requests

STATS_URL = os.getenv(
    "GITHUB_STATS_URL", "https://saltanovas-github-stats.vercel.app/api"
)
logger = logging.getLogger(__name__)


def fetch_board():
    response = requests.get(
        STATS_URL,
        params={
            "username": "saltanovas",
            "include_all_commits": "true",
            "layout": "pinboard-data",
        },
        timeout=3,
    )
    response.raise_for_status()
    data = response.json()
    # Only numbers and known labels are allowed into the SVG geometry.
    cells = data["cells"]
    if len(cells) != 5 or not 0 < data["radius"] <= 3:
        raise ValueError("Invalid pinboard")
    for cell, labels in zip(
        cells, [("Commits",), ("PRs",), ("Issues",), ("Star", "Stars"), ("Rank",)]
    ):
        if cell["label"] not in labels or not 0 <= cell["center"] <= 370:
            raise ValueError("Invalid column")
        if not 0 < len(cell["dots"]) <= 200 or any(
            not (0 <= x <= 370 and 0 <= y <= 100) for x, y in cell["dots"]
        ):
            raise ValueError("Invalid dot coordinates")
        if not isinstance(cell["value"], (int, str)):
            raise TypeError("Invalid metric")
    return data


class PinboardCache:
    """Keep the last successful board in warm workers during short outages."""

    def __init__(self):
        self.board = None
        self.refresh_at = 0
        self.lock = Lock()

    def get(self):
        with self.lock:
            if monotonic() >= self.refresh_at:
                try:
                    self.board = fetch_board()
                    self.refresh_at = monotonic() + 3600
                except (
                    requests.RequestException,
                    KeyError,
                    ValueError,
                    TypeError,
                ) as error:
                    logger.warning(
                        "GitHub stats unavailable (%s)", type(error).__name__
                    )
                    self.refresh_at = monotonic() + 60
            return self.board
