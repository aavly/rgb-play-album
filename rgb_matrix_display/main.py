"""Entry point: poll Last.fm and drive the spinning album art display.

Run with sudo (rpi-rgb-led-matrix needs GPIO access):

    sudo python3 main.py
"""

import logging
import signal
import sys
import time
from typing import Optional

from config import config
import lastfm
import art
from matrix import build_matrix, MatrixRenderer, USING_EMULATOR

# The Now Playing caption page is a virtual-display nicety only — it is never
# started on real hardware, so the LED output is identical on the Pi.
if USING_EMULATOR:
    import nowplaying

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("rgb_matrix_display")


class App:
    def __init__(self):
        self._renderer: Optional[MatrixRenderer] = None
        self._current_key: Optional[str] = None
        self._running = True

    def setup(self) -> None:
        config.validate()
        matrix = build_matrix()
        self._renderer = MatrixRenderer(matrix)
        self._renderer.start()
        if USING_EMULATOR:
            nowplaying.start()
        log.info("Matrix renderer started. Polling Last.fm every %ss.", config.POLL_INTERVAL)

    def shutdown(self, *_args) -> None:
        if not self._running:
            return
        self._running = False
        log.info("Shutting down, clearing matrix...")
        if self._renderer is not None:
            self._renderer.stop()

    def _on_track(self, track: Optional[lastfm.Track]) -> None:
        """React to the latest poll result, updating art only on change."""
        if track is None:
            # Nothing playing (or fetch failed). Show idle if we were showing art.
            if self._current_key is not None:
                log.info("Nothing playing — switching to idle animation.")
                self._current_key = None
                self._renderer.set_art(None)
                if USING_EMULATOR:
                    nowplaying.set_now_playing("", "", playing=False)
            return

        if track.key == self._current_key:
            return  # same track, keep spinning the current art

        log.info("Now playing: %s — %s", track.artist, track.name)
        self._current_key = track.key
        if USING_EMULATOR:
            nowplaying.set_now_playing(track.artist, track.name, playing=True)

        image = art.download_album_art(track.image_url) if track.image_url else None
        if image is None:
            log.warning("No album art available for this track; showing idle.")
            self._renderer.set_art(None)
        else:
            self._renderer.set_art(image)

    def run(self) -> None:
        self.setup()
        while self._running:
            try:
                track = lastfm.fetch_now_playing()
                self._on_track(track)
            except Exception:  # never let the loop die on an unexpected error
                log.exception("Unexpected error in poll loop")

            # Sleep in small slices so Ctrl+C is responsive.
            slept = 0.0
            while self._running and slept < config.POLL_INTERVAL:
                time.sleep(0.25)
                slept += 0.25


def main() -> int:
    app = App()
    signal.signal(signal.SIGINT, app.shutdown)
    signal.signal(signal.SIGTERM, app.shutdown)
    try:
        app.run()
    except RuntimeError as exc:
        log.error("%s", exc)
        return 1
    finally:
        app.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
