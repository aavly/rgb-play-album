"""Last.fm API access: fetch the user's now-playing track."""

import logging
from dataclasses import dataclass
from typing import Optional

import requests

from config import config

log = logging.getLogger(__name__)

API_URL = "https://ws.audioscrobbler.com/2.0/"
REQUEST_TIMEOUT = 8  # seconds


@dataclass(frozen=True)
class Track:
    """A now-playing track and its album art URL."""

    artist: str
    name: str
    image_url: Optional[str]

    @property
    def key(self) -> str:
        """Stable identity used to detect track changes."""
        return f"{self.artist}␟{self.name}".lower()


def _pick_image_url(images: list, preferred: str = "extralarge") -> Optional[str]:
    """Return the URL for the preferred image size, falling back gracefully."""
    by_size = {}
    for entry in images or []:
        size = entry.get("size", "")
        url = (entry.get("#text") or "").strip()
        if url:
            by_size[size] = url

    if not by_size:
        return None

    # Prefer the requested size, then progressively smaller/larger options.
    for size in (preferred, "large", "medium", "mega", "small", ""):
        if by_size.get(size):
            return by_size[size]
    # Anything we have.
    return next(iter(by_size.values()), None)


def fetch_now_playing() -> Optional[Track]:
    """Poll Last.fm for the most recent track.

    Returns a Track only if something is currently playing, otherwise None.
    Network and parsing errors are caught and logged; the caller keeps running.
    """
    params = {
        "method": "user.getrecenttracks",
        "user": config.LASTFM_USERNAME,
        "api_key": config.LASTFM_API_KEY,
        "format": "json",
        "limit": 1,
    }

    try:
        resp = requests.get(API_URL, params=params, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        data = resp.json()
    except requests.RequestException as exc:
        log.warning("Last.fm request failed: %s", exc)
        return None
    except ValueError as exc:  # JSON decode error
        log.warning("Last.fm returned invalid JSON: %s", exc)
        return None

    if "error" in data:
        log.warning("Last.fm API error %s: %s", data.get("error"), data.get("message"))
        return None

    tracks = (data.get("recenttracks") or {}).get("track")
    if not tracks:
        return None

    # The API returns a single dict when limit yields one item in some cases.
    track = tracks[0] if isinstance(tracks, list) else tracks

    attr = track.get("@attr") or {}
    if attr.get("nowplaying") != "true":
        return None

    artist = track.get("artist")
    artist_name = artist.get("#text") if isinstance(artist, dict) else (artist or "")

    return Track(
        artist=(artist_name or "").strip(),
        name=(track.get("name") or "").strip(),
        image_url=_pick_image_url(track.get("image", [])),
    )
