from unittest import TestCase
from unittest.mock import patch
from xml.etree import ElementTree

from api import spotify
from libs.spotify.playback import CURRENT


class PlaybackTest(TestCase):
    def test_active_playback(self):
        cases = [
            (
                {
                    "is_local": True,
                    "name": "A & B",
                    "artists": [{"name": "C < D"}],
                    "album": {"images": []},
                    "external_urls": None,
                },
                "A & B",
                "C < D",
            ),
            (
                {"uri": "spotify:local:An+Artist::Song%2BOne:127"},
                "Song+One",
                "An Artist",
            ),
            ({"is_local": True, "artists": [None]}, "Local file", ""),
            (None, "Now playing", "Track details unavailable"),
            ({"name": "Stream", "artists": [{"name": "Artist"}]}, "Stream", "Artist"),
        ]
        for item, title, artist in cases:
            for theme in ("light", "dark"):
                with (
                    self.subTest(item=item, theme=theme),
                    patch.object(
                        spotify.client,
                        "get",
                        return_value={"is_playing": True, "item": item},
                    ) as get,
                ):
                    response = spotify.app.test_client().get(
                        "/api/spotify?theme=" + theme
                    )
                    get.assert_called_once_with(CURRENT)
                    root = ElementTree.fromstring(response.data)
                    self.assertIn(title, list(root.itertext()))
                    if artist:
                        self.assertIn(artist, list(root.itertext()))
                    self.assertEqual(len(root.findall(".//*[@class='bar']")), 60)
