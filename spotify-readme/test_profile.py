from unittest import TestCase
from unittest.mock import Mock, patch
from xml.etree import ElementTree

import requests

from api import spotify
from libs.spotify.pinboard import PinboardCache

BOARD = {
    "radius": 1.7,
    "cells": [
        {"label": label, "value": value, "center": center, "dots": [[center, 36]]}
        for center, label, value in [
            (40, "Commits", 1056),
            (112, "PRs", 107),
            (184, "Issues", 10),
            (256, "Star", 1),
            (328, "Rank", "B+"),
        ]
    ],
}


class ProfileTests(TestCase):
    def setUp(self):
        cache = patch.object(spotify, "pinboard", PinboardCache())
        self.board = cache.start()
        self.addCleanup(cache.stop)

    def render(self, query="layout=profile", error=None):
        with patch.object(
            spotify.client,
            "get",
            side_effect=error,
            return_value={
                "is_playing": True,
                "item": {"is_local": True, "name": "A & B"},
            },
        ):
            result = spotify.app.test_client().get("/api/spotify?" + query)
        self.cache_control = result.headers["Cache-Control"]
        self.assertEqual(result.status_code, 200)
        return ElementTree.fromstring(result.data)

    @patch("libs.spotify.pinboard.requests.get")
    def test_shared_accent_and_cached_geometry(self, get):
        get.return_value.json.return_value = BOARD
        for theme in ("light", "dark"):
            root = self.render("layout=profile&theme=" + theme)
            self.assertEqual(root.get("viewBox"), "0 0 1640 216")
            self.assertEqual(len(root.findall(".//{*}svg")), 0)
            colors = {
                node.get("stop-color")
                for name in ("wash", "stats-wash")
                for node in root.findall(f".//*[@id='{name}']/{{*}}stop")
            }
            self.assertEqual(len(colors), 1)
            self.assertIn("Commits 1056", root.find(".//*[@id='stats-title']").text)
        get.assert_called_once()

    @patch("libs.spotify.pinboard.requests.get")
    def test_standalone(self, get):
        self.assertEqual(self.render("theme=light").get("width"), "800")
        get.assert_not_called()

    @patch("libs.spotify.pinboard.requests.get")
    def test_invalid_board_does_not_hide_track(self, get):
        get.return_value.json.return_value = {"cells": []}
        root = self.render()
        self.assertIn("A & B", list(root.itertext()))
        self.assertIn("Stats temporarily unavailable", list(root.itertext()))

    @patch("libs.spotify.pinboard.requests.get")
    def test_last_board_on_timeout(self, get):
        get.return_value.json.return_value = BOARD
        self.render()
        self.board.refresh_at = 0
        get.side_effect = requests.Timeout()
        root = self.render(error=requests.Timeout())
        self.assertIn("Playback unavailable", list(root.itertext()))
        self.assertIn("Rank B+", root.find(".//*[@id='stats-title']").text)

    @patch("libs.spotify.pinboard.requests.get")
    def test_both_panels_have_opaque_theme_backgrounds(self, get):
        get.return_value.json.return_value = BOARD
        for theme, surface, ink in [
            ("light", "#ffffff", "#191d24"),
            ("dark", "#10151d", "#f0f4fa"),
        ]:
            root = self.render("layout=profile&theme=" + theme)
            bases = root.findall(".//*[@class='surface']")
            self.assertEqual([base.get("fill") for base in bases], [surface, surface])
            self.assertEqual(root.find(".//*[@id='pinboard']/{*}g").get("fill"), ink)
            self.assertIn(ink, root.find("{*}style").text)

    @patch("libs.spotify.pinboard.requests.get")
    def test_cold_start_recovers_on_transient_failure(self, get):
        for failure in (
            requests.ReadTimeout(),
            requests.HTTPError(response=Mock(status_code=503)),
        ):
            with self.subTest(failure=failure):
                get.reset_mock()
                self.board.board = None
                self.board.refresh_at = 0
                response = Mock()
                response.json.return_value = BOARD
                get.side_effect = [failure, response]
                root = self.render()
                self.assertIn("Rank B+", root.find(".//*[@id='stats-title']").text)
                self.assertEqual(get.call_count, 2)
                self.assertIn("s-maxage=20", self.cache_control)

    @patch("libs.spotify.pinboard.requests.get")
    def test_cold_outage_not_cached_and_next_refresh_recovers(self, get):
        get.side_effect = requests.Timeout()
        self.render()
        self.assertEqual(get.call_count, 2)
        self.assertEqual(self.cache_control, "no-store")
        self.render()
        self.assertEqual(get.call_count, 2)
        self.board.refresh_at = 0
        get.side_effect = None
        get.return_value.json.return_value = BOARD
        root = self.render()
        self.assertIn("Rank B+", root.find(".//*[@id='stats-title']").text)

    @patch("libs.spotify.pinboard.requests.get")
    def test_does_not_retry_rate_limit(self, get):
        get.side_effect = requests.HTTPError(response=Mock(status_code=429))
        self.render()
        get.assert_called_once()
        self.assertEqual(self.cache_control, "no-store")
