"""Generate a Spotify refresh token locally."""

import base64
import getpass
import json
import secrets
import shutil
import subprocess
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import Request, urlopen

redirect = "http://127.0.0.1:8888/callback"
state = secrets.token_urlsafe(32)


class Callback(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # Keep the authorization code out of logs.

    def handle_timeout(self):
        raise SystemExit("Authorization timed out. Run the script again.")

    def do_GET(self):
        url = urlsplit(self.path)
        params = parse_qs(url.query)
        if url.path != "/callback" or params.get("state") != [state]:
            self.send_error(400)
            return
        self.server.code = params.get("code", [None])[0]
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(b"Return to Terminal to finish.")


def main():
    client = input("Spotify Client ID: ").strip()
    secret = getpass.getpass("Spotify Client Secret (hidden): ").strip()
    url = "https://accounts.spotify.com/authorize?" + urlencode(
        {
            "client_id": client,
            "response_type": "code",
            "redirect_uri": redirect,
            "scope": "user-read-currently-playing user-read-recently-played",
            "state": state,
            "show_dialog": "true",
        }
    )
    with HTTPServer(("127.0.0.1", 8888), Callback) as server:
        server.timeout = 180
        print("Approve access in your browser. Press Ctrl-C to cancel.")
        if not webbrowser.open(url):
            print(url)
        while not hasattr(server, "code"):
            server.handle_request()
        if not server.code:
            raise SystemExit("Authorization declined.")
    auth = base64.b64encode(f"{client}:{secret}".encode()).decode()
    request = Request(
        "https://accounts.spotify.com/api/token",
        data=urlencode(
            {
                "grant_type": "authorization_code",
                "redirect_uri": redirect,
                "code": server.code,
            }
        ).encode(),
        headers={"Authorization": "Basic " + auth},
    )
    try:
        with urlopen(request, timeout=20) as response:
            token = json.load(response)["refresh_token"]
    except HTTPError as error:
        raise SystemExit(
            f"Spotify returned HTTP {error.code}. Check the app credentials and retry."
        )
    if not shutil.which("pbcopy"):
        print(
            "Copy this private refresh token into Vercel and clear your terminal history:"
        )
        print(token)
        return
    subprocess.run(["pbcopy"], input=token, text=True, check=True)
    print(
        "Refresh token copied. Paste into SPOTIFY_REFRESH_TOKEN in Vercel, then clear the clipboard."
    )


if __name__ == "__main__":
    main()
