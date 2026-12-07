# caraoke-lyrics-proxy

Fallback lyrics service for Caraoke. LRCLIB is still the first stop. When
it has nothing, Caraoke asks this service instead, and it asks YouTube
Music for timed lyrics and returns them as LRC text.

## What I verified locally

- Maan Jao by SEHER: 60 timed lines, source LyricFind. LRCLIB has no
  entry for SEHER at all, so this is the song the proxy exists for.
- Aisay Kaisay by Hasan Raheem: 25 timed lines, source Musixmatch.
- Blinding Lights by The Weeknd: 39 timed lines, source Musixmatch.
- A nonsense song returns 404 with no lyrics, not a wrong song's lyrics.
  Sajna by Maanu also returns 404 instead of Gurdas Maan's Sajna Ve Sajna.
- GET /health answers in about 27ms locally and makes no YouTube call.

## Limits, stated plainly

- This talks to YouTube Music's internal API through ytmusicapi. That is
  unofficial, so YouTube can break it without warning and I will have to
  fix it when that happens.
- It only returns timed lyrics. A song with plain lyrics only, or no
  lyrics on YouTube Music, returns 404.
- Matching is strict on purpose: the title has to match exactly after
  lowercasing and stripping punctuation, and the artist has to be in the
  credits. A misspelled title returns 404 instead of wrong lyrics.
- On Render's free tier the service spins down after 15 idle minutes, so
  the first lookup after a quiet spell waits about a minute for boot.
  Caraoke fires a background ping the second the page opens, so the boot
  happens while the song loads.

## Run it

```
pip install -r requirements.txt
python app.py
```

Listens on port 8000, or $PORT. GET /lyrics takes track_name,
artist_name, and optional duration in seconds. GET /health is the
Render health check.

## Deploy

Render free web service, see render.yaml. It goes on a separate Render
account from my other apps so a problem with this proxy cannot touch
them. Not deployed yet.
