"""Authenticated Spotify requests for one deployed account."""

import logging
from threading import Lock

import requests

TOKEN_URL = "https://accounts.spotify.com/api/token"
PLAYER_URL = "https://api.spotify.com/v1/me/player/"
logger = logging.getLogger(__name__)


class SpotifyClient:
    def __init__(self, client_id, secret, refresh_token):
        self.auth = (client_id, secret)
        self.refresh_token = refresh_token
        self._token = None
        self._lock = Lock()

    def _access_token(self, rejected=None):
        with self._lock:
            if self._token and self._token != rejected:
                return self._token
            if not all(self.auth) or not self.refresh_token:
                raise ValueError("Missing Spotify credentials")
            response = requests.post(
                TOKEN_URL,
                auth=self.auth,
                timeout=4,
                data={
                    "grant_type": "refresh_token",
                    "refresh_token": self.refresh_token,
                },
            )
            if (
                response.status_code == 400
                and response.json().get("error") == "invalid_grant"
            ):
                logger.error("Reauthorize Spotify and replace SPOTIFY_REFRESH_TOKEN.")
                self.refresh_token = None
                self._token = None
            response.raise_for_status()
            payload = response.json()
            self.refresh_token = payload.get("refresh_token") or self.refresh_token
            self._token = payload["access_token"]
            return self._token

    def get(self, endpoint):
        token = self._access_token()
        for attempt in range(2):
            response = requests.get(
                PLAYER_URL + endpoint,
                headers={"Authorization": f"Bearer {token}"},
                timeout=4,
            )
            if response.status_code == 401 and attempt == 0:
                token = self._access_token(rejected=token)
                continue
            response.raise_for_status()
            if response.status_code == 204:
                return {}
            payload = response.json()
            if not isinstance(payload, dict):
                raise requests.RequestException("Invalid Spotify response")
            return payload
