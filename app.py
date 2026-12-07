"""Caraoke lyrics proxy.

LRCLIB is Caraoke's first stop for synced lyrics, but it does not have
some newer Desi indie songs at all. This service is the fallback: it asks
YouTube Music for timed lyrics and returns them as LRC text.

It uses ytmusicapi, which talks to YouTube Music's own internal API. That
is unofficial, so YouTube can break it without warning. There is no key,
no account, and no cost.
"""

import json
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from ytmusicapi import YTMusic

yt = YTMusic()


def norm(s):
    """Lowercase, strip punctuation, collapse spaces. For title/artist matching."""
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def to_lrc(lines):
    """Timed lyric lines (start_time in ms) to LRC text. Drops blank lines."""
    out = []
    for line in sorted(lines, key=lambda x: x.start_time):
        text = (line.text or "").strip()
        if not text:
            continue
        cs = round(line.start_time / 10)
        mm, rest = divmod(cs, 6000)
        ss, cc = divmod(rest, 100)
        out.append("[%02d:%02d.%02d] %s" % (mm, ss, cc, text))
    return "\n".join(out)


def find_song(track_name, artist_name, duration):
    """Return (result, timed_lyrics_dict) or (None, None). Raises on YTM errors."""
    results = yt.search("%s %s" % (track_name, artist_name), filter="songs", limit=10)
    want_title = norm(track_name)
    want_artist = norm(artist_name)
    matches = []
    for r in results:
        if norm(r.get("title")) != want_title:
            continue
        names = [norm(a.get("name")) for a in r.get("artists") or []]
        if not any(want_artist in n or n in want_artist for n in names if n):
            continue
        matches.append(r)
    if not matches:
        return None, None
    pick = matches[0]
    if duration:
        try:
            want = float(duration)
            close = [r for r in matches
                     if r.get("duration_seconds") is not None
                     and abs(r["duration_seconds"] - want) <= 5]
            if close:
                pick = close[0]
        except ValueError:
            pass
    playlist = yt.get_watch_playlist(pick["videoId"])
    browse_id = (playlist or {}).get("lyrics")
    if not browse_id:
        return None, None
    lyrics = yt.get_lyrics(browse_id, timestamps=True)
    if not lyrics or not lyrics.get("hasTimestamps"):
        return None, None
    return pick, lyrics


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _send(self, status, body):
        data = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self):
        url = urlparse(self.path)
        if url.path == "/health":
            self._send(200, {"status": "ok"})
            return
        if url.path != "/lyrics":
            self._send(404, {"error": "not found"})
            return
        q = parse_qs(url.query)
        track = (q.get("track_name") or [None])[0]
        artist = (q.get("artist_name") or [None])[0]
        duration = (q.get("duration") or [None])[0]
        if not track or not artist:
            self._send(400, {"error": "track_name and artist_name are required"})
            return
        try:
            pick, lyrics = find_song(track, artist, duration)
        except Exception:
            self._send(502, {"error": "youtube music lookup failed"})
            return
        if not pick or not lyrics:
            self._send(404, {"error": "no timed lyrics"})
            return
        lrc = to_lrc(lyrics["lyrics"])
        if not lrc:
            self._send(404, {"error": "no timed lyrics"})
            return
        self._send(200, {
            "trackName": pick.get("title"),
            "artistName": ", ".join(a.get("name", "") for a in pick.get("artists") or []),
            "duration": pick.get("duration_seconds"),
            "syncedLyrics": lrc,
            "source": lyrics.get("source"),
        })


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    print("listening on %d" % port, flush=True)
    server.serve_forever()
