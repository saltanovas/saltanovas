# Spotify README setup

Run these commands from `spotify-readme/`. The card displays playback from the account that grants access.

## Authorize or renew access

1. Open the [Spotify developer dashboard](https://developer.spotify.com/dashboard) and select the app.
2. Register `http://127.0.0.1:8888/callback` as a redirect URI, including the port and path.
3. Run `python3 scripts/authorize.py` on your own computer. Enter your client ID and secret, then approve access to current playback and recent history in your browser.
4. On macOS the script copies the refresh token to your clipboard. On other platforms it prints the token in the terminal. Keep it private.
5. In Vercel, select the Spotify project and save the token as `SPOTIFY_REFRESH_TOKEN` for Production. For initial setup also set `SPOTIFY_CLIENT_ID` and `SPOTIFY_SECRET_ID`. Clear the clipboard or terminal after saving.
6. Redeploy the project and check `/api/spotify?theme=dark` and `/api/spotify?theme=light`.

[Spotify refresh tokens expire after six months](https://developer.spotify.com/blog/2026-06-18-refresh-token-expiration). Set a reminder two weeks before expiry each time you authorize. Repeat these steps if Vercel logs report a rejected refresh token.

## Run locally

Use Python 3.10 or later. Store the same three variables in a local, untracked `.env` file.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m api.spotify
```

Open [the local card](http://127.0.0.1:5001/api/spotify). Run `.venv/bin/python -m unittest discover` for offline tests. Docker Compose users can run `docker compose up --build` and visit port 5000 instead.

## Deployment and rendering

Set the Vercel project root to `spotify-readme`. The WSGI entry point for Gunicorn is `api.spotify:app`. The template at `api/templates/spotify.html.j2` handles both themes. Shared caches may reuse a successful card for 20 seconds. GitHub may also cache the embedded image.

The client in `libs/spotify/client.py` handles authorization. Playback selection lives in `playback.py` and cover processing in `artwork.py`. A paused track keeps its own title. With no active item the card uses recent history. If a track lacks artwork the disco ball animates only during playback.

## Combined profile image

Use `/api/spotify?layout=profile&theme=light` or `theme=dark` to draw both cards in one SVG. Without `layout=profile` the endpoint still serves the standalone player.

Deploy the GitHub stats project first. Its `/api?username=saltanovas&include_all_commits=true&layout=pinboard-data` endpoint serves the cached, theme-independent dot positions and counts. For a preview, set `GITHUB_STATS_URL` in the Spotify project to the public stats preview URL ending in `/api`, then deploy Spotify. The default points to production. No GitHub token is needed in Spotify.

The player computes one accent per response. A warm worker reuses the board for an hour. Stats load in parallel with Spotify. On a transient network failure or HTTP 502–504, the client can retry once. If a refresh fails, the worker keeps its last successful board and retries after a minute. Without a saved board it serves an uncached fallback and permits another attempt after five seconds.
