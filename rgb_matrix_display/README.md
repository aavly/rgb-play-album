# RGB Matrix Album Art Display

Spinning album art on a 64×64 HUB75 RGB LED matrix, synced to Spotify via
Last.fm scrobbling. Built for a Raspberry Pi with the Adafruit RGB Matrix Bonnet.

## How it works

1. Polls the Last.fm `user.getrecenttracks` API every `POLL_INTERVAL` seconds.
2. Detects the now-playing track and, on a change, downloads the `extralarge`
   (300×300) album art.
3. Resizes it to 64×64, crops it to a disc (circular mask), and spins it
   frame-by-frame on a background render thread.
4. Falls back to an idle animation when nothing is playing or art is missing.

No Spotify API or login required — it reads scrobbles, so make sure Spotify is
connected to Last.fm.

## Setup (on the Pi)

```bash
# rpi-rgb-led-matrix must already be installed and importable as `rgbmatrix`.
cd rgb_matrix_display
pip3 install -r requirements.txt
cp .env.example .env
# Edit .env: add LASTFM_API_KEY and LASTFM_USERNAME.
```

Get a Last.fm API key at <https://www.last.fm/api/account/create>.

## Run

GPIO access requires root:

```bash
sudo python3 main.py
```

Press `Ctrl+C` to stop — the matrix is cleared on shutdown.

## Virtual testing (no hardware)

You can run the whole thing on a desktop with no Pi and no panel — it renders
to a **virtual 64×64 board in your browser** via `RGBMatrixEmulator`. The app
auto-detects: if the real `rgbmatrix` library isn't installed, it uses the
emulator automatically. Music still flows the same way (phone → Spotify →
Last.fm scrobble → this app).

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt   # deps + the emulator
cp .env.example .env                  # fill in your Last.fm key + username
python3 main.py                       # no sudo needed
```

Then open **<http://localhost:8000>** — this shows the virtual board with the
**song title and artist captioned beneath it**. (The raw board alone is also at
<http://localhost:8888>.) Play a song on your phone (Spotify connected to
Last.fm) and the album art spins up with its caption.

The caption is a virtual-display extra: it runs only under the emulator and
never touches the LED output, so real hardware is unaffected.

## Configuration (`.env`)

| Key                 | Default | Notes                                   |
| ------------------- | ------- | --------------------------------------- |
| `LASTFM_API_KEY`    | —       | Required.                               |
| `LASTFM_USERNAME`   | —       | Required.                               |
| `SPIN_SPEED`        | `1.5`   | Degrees per frame (~30 FPS).            |
| `POLL_INTERVAL`     | `10`    | Seconds between Last.fm polls.          |
| `LED_ROWS`          | `64`    | Panel rows.                             |
| `LED_COLS`          | `64`    | Panel columns.                          |
| `LED_GPIO_SLOWDOWN` | `2`     | Use `4` on a Raspberry Pi 4.            |

## Files

- `main.py` — entry point and Last.fm polling loop.
- `matrix.py` — `RGBMatrix` setup and the threaded spinning renderer.
- `lastfm.py` — API fetch and now-playing detection.
- `art.py` — image download, resize, circular mask, rotation.
- `config.py` — loads settings from `.env`.

## Notes

- The render loop assumes the Adafruit Bonnet (`hardware_mapping =
  "adafruit-hat"`). If you soldered the quality mod, change it to
  `"adafruit-hat-pwm"` in `matrix.py`.
- Flicker on a busy Pi is usually `LED_GPIO_SLOWDOWN` — try increasing it.
