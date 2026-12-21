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
BOARD_BUDGET = 8


def _request_board():
    # A cold stats invocation can take several seconds. Allow a second
    # attempt on a transient failure, within one shared time budget.
    deadline = monotonic() + BOARD_BUDGET
    for attempt in range(2):
        remaining = deadline - monotonic()
        try:
            response = requests.get(
                STATS_URL,
                params={
                    "username": "saltanovas",
                    "include_all_commits": "true",
                    "layout": "pinboard-data",
                },
                timeout=(min(2, remaining), min(6, remaining)),
            )
            response.raise_for_status()
            return response
        except (
            requests.Timeout,
            requests.ConnectionError,
            requests.HTTPError,
        ) as error:
            if isinstance(error, requests.HTTPError) and (
                error.response is None
                or error.response.status_code not in (502, 503, 504)
            ):
                raise
            if attempt or deadline - monotonic() < 1:
                raise


def fetch_board():
    response = _request_board()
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
                    self.refresh_at = monotonic() + (60 if self.board else 5)
            return self.board
