"""RGBMatrix setup and a threaded frame renderer with a spinning disc."""

import logging
import threading
import time
from typing import Optional

from PIL import Image, ImageDraw

# Prefer the real hardware library (on the Pi); fall back to the emulator
# (RGBMatrixEmulator) so the same app can run on a desktop in a browser window.
# Both expose an identical RGBMatrix / RGBMatrixOptions API.
try:
    from rgbmatrix import RGBMatrix, RGBMatrixOptions

    USING_EMULATOR = False
except ImportError:  # pragma: no cover - depends on the host
    from RGBMatrixEmulator import RGBMatrix, RGBMatrixOptions

    USING_EMULATOR = True

from config import config
import art

log = logging.getLogger(__name__)

# Target a steady frame rate for smooth spinning.
TARGET_FPS = 30
FRAME_TIME = 1.0 / TARGET_FPS


def build_matrix() -> RGBMatrix:
    """Construct the RGBMatrix from configured options.

    On the Pi this drives the Adafruit Bonnet; with no `rgbmatrix` library
    present it transparently drives the emulator instead.
    """
    options = RGBMatrixOptions()
    options.rows = config.LED_ROWS
    options.cols = config.LED_COLS
    options.chain_length = 1
    options.parallel = 1

    if not USING_EMULATOR:
        # Pi-only hardware options; the emulator doesn't accept these.
        options.gpio_slowdown = config.LED_GPIO_SLOWDOWN
        # Adafruit RGB Matrix Bonnet uses the "adafruit-hat" hardware mapping.
        options.hardware_mapping = "adafruit-hat"
        options.drop_privileges = False

    log.info("Using %s backend.", "EMULATOR" if USING_EMULATOR else "hardware")
    return RGBMatrix(options=options)


class MatrixRenderer:
    """Renders the current album art as a spinning disc on a background thread.

    The polling loop swaps in new art via `set_art`; the render thread owns the
    matrix and continuously rotates whatever disc is current. When no art is
    set, it draws an idle animation.
    """

    def __init__(self, matrix: RGBMatrix):
        self._matrix = matrix
        self._canvas = matrix.CreateFrameCanvas()
        self._cols = config.LED_COLS
        self._rows = config.LED_ROWS

        self._lock = threading.Lock()
        self._disc: Optional[Image.Image] = None
        self._angle = 0.0

        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="matrix-render", daemon=True)

    # --- public API (called from the polling thread) ---

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        """Signal the thread to stop and clear the matrix."""
        self._stop.set()
        if self._thread.is_alive():
            self._thread.join(timeout=2.0)
        self.clear()

    def set_art(self, image: Optional[Image.Image]) -> None:
        """Set the album art to display, or None to show the idle animation."""
        disc = None
        if image is not None:
            size = min(self._cols, self._rows)
            disc = art.prepare_disc(image, size)
        with self._lock:
            self._disc = disc
            self._angle = 0.0

    def clear(self) -> None:
        self._matrix.Clear()

    # --- render thread ---

    def _run(self) -> None:
        while not self._stop.is_set():
            start = time.monotonic()

            with self._lock:
                disc = self._disc
                angle = self._angle
                self._angle = (self._angle + config.SPIN_SPEED) % 360.0

            if disc is not None:
                frame = art.compose_on_canvas(
                    art.rotate_disc(disc, angle), self._cols, self._rows
                )
            else:
                frame = self._idle_frame(angle)

            self._canvas.SetImage(frame)
            self._canvas = self._matrix.SwapOnVSync(self._canvas)

            elapsed = time.monotonic() - start
            remaining = FRAME_TIME - elapsed
            if remaining > 0:
                time.sleep(remaining)

    def _idle_frame(self, angle: float) -> Image.Image:
        """A simple spinning arc shown when nothing is playing."""
        canvas = Image.new("RGB", (self._cols, self._rows), (0, 0, 0))
        draw = ImageDraw.Draw(canvas)
        margin = 6
        box = (margin, margin, self._cols - margin - 1, self._rows - margin - 1)
        # A short arc that sweeps around, dim blue.
        draw.arc(box, start=angle, end=angle + 90, fill=(0, 60, 120), width=3)
        return canvas
