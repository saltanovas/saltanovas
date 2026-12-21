from io import BytesIO
from unittest import TestCase
from unittest.mock import Mock, call, patch
from xml.etree import ElementTree

import requests
from PIL import Image

from api import spotify
from libs.spotify.artwork import download
from libs.spotify.client import SpotifyClient
from libs.spotify.playback import CURRENT, RECENT


class CardTests(TestCase):
    def card(self, *responses):
        with patch.object(spotify.client, "get", side_effect=responses) as get:
            result = spotify.app.test_client().get("/api/spotify?theme=dark")
            self.assertEqual(result.status_code, 200)
            self.root = ElementTree.fromstring(result.data)
            self.calls = get.call_args_list
            self.text = list(self.root.itertext())
            return result

    def test_paused_keeps_track(self):
        result = self.card({"is_playing": False, "item": {"name": "Paused song"}})
        self.assertEqual(self.calls, [call(CURRENT)])
        self.assertIn("Paused song", self.text)
        self.assertIn("Paused", self.text)
        self.assertNotIn(b"image/gif", result.data)
        self.assertNotIn(b"@keyframes spin", result.data)
        self.assertFalse(self.root.findall(".//*[@class='bar']"))

    def test_spinning_record_and_long_title(self):
        title = "A very long song title with & and <brackets>"
        result = self.card({"is_playing": True, "item": {"name": title}})
        self.assertIn(title, self.text)
        self.assertIn(b"@keyframes spin", result.data)
        self.assertIn(b"prefers-reduced-motion", result.data)
        self.assertIsNotNone(self.root.find(".//*[@class='song long']"))

    def test_history(self):
        self.card({}, {"items": [{"track": {"name": "Earlier"}}]})
        self.assertEqual(self.calls, [call(CURRENT), call(RECENT)])
        self.assertIn("Earlier", self.text)
        self.assertIn("Last played", self.text)

    def test_empty_history(self):
        result = self.card({}, {"items": []})
        self.assertIn("Nothing playing", self.text)
        self.assertIn(b"image/png", result.data)
        self.assertEqual(result.cache_control.s_maxage, 20)

    def test_timeout(self):
        result = self.card(requests.Timeout())
        self.assertIn("Playback unavailable", self.text)
        self.assertTrue(result.cache_control.no_store)

    def test_local_metadata_is_valid_xml(self):
        result = self.card(
            {"is_playing": True, "item": {"uri": "spotify:local:A%26B::song%01%3C:30"}}
        )
        self.assertIn("A&B", self.text)
        self.assertIn("song<", self.text)
        self.assertIn(b"data:image/gif;base64,R0lG", result.data)

    @patch("libs.spotify.artwork.requests.get")
    def test_white_jpeg_is_kept_and_cached(self, get):
        download.cache_clear()
        self.addCleanup(download.cache_clear)
        data = BytesIO()
        Image.new("RGB", (32, 32), "white").save(data, format="JPEG")
        get.return_value.content = data.getvalue()
        item = {"album": {"images": [{"url": "https://example.com/cover"}]}}
        for _ in range(2):
            result = self.card({"is_playing": True, "item": item})
            self.assertIn(b"data:image/jpeg;base64,", result.data)
        get.assert_called_once()

    @patch("libs.spotify.artwork.requests.get", side_effect=requests.Timeout())
    def test_missing_artwork_keeps_song(self, get):
        item = {
            "name": "Keep me",
            "album": {"images": [{"url": "https://example.com/missing"}]},
        }
        result = self.card({"is_playing": True, "item": item})
        self.assertIn("Keep me", self.text)
        self.assertIn(b"data:image/gif", result.data)


class ClientTests(TestCase):
    @patch("libs.spotify.client.requests.post")
    @patch("libs.spotify.client.requests.get")
    def test_expired_access_token_then_no_content(self, get, post):
        client = SpotifyClient("id", "secret", "refresh")
        post.return_value.json.side_effect = [
            {"access_token": "one", "refresh_token": "new"},
            {"access_token": "two"},
        ]
        get.side_effect = [Mock(status_code=401), Mock(status_code=204)]
        self.assertEqual(client.get(CURRENT), {})
        self.assertEqual(get.call_count, 2)
        self.assertEqual(post.call_args.kwargs["data"]["refresh_token"], "new")
        self.assertEqual(get.call_args.kwargs["headers"]["Authorization"], "Bearer two")

    @patch("libs.spotify.client.requests.post")
    def test_invalid_grant_is_not_retried(self, post):
        client = SpotifyClient("id", "secret", "refresh")
        post.return_value.status_code = 400
        post.return_value.json.return_value = {"error": "invalid_grant"}
        post.return_value.raise_for_status.side_effect = requests.HTTPError()
        with self.assertRaises(requests.HTTPError):
            client.get(CURRENT)
        with self.assertRaises(ValueError):
            client.get(CURRENT)
        post.assert_called_once()
