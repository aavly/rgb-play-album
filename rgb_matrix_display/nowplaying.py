"""Virtual-display caption: a small 'Now Playing' web page.

This is for the emulator/desktop only — it does NOT touch the LED render path,
so real hardware output is unchanged. It serves a page that embeds the
emulator's board (in an iframe) and shows the current artist + title beneath it,
polled live from a JSON endpoint.

The main app calls `set_now_playing()` whenever the track changes; this module
runs a tiny background HTTP server to serve the page and the JSON.
"""

import json
import logging
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Optional

log = logging.getLogger(__name__)

# Where the caption page lives, and the port the emulator's board is served on.
DEFAULT_PORT = 8000
EMULATOR_PORT = 8888

# Shared, thread-safe current-track state.
_state_lock = threading.Lock()
_state = {"artist": "", "title": "", "playing": False}


def set_now_playing(artist: str, title: str, playing: bool) -> None:
    """Update the caption shown on the virtual page (thread-safe)."""
    with _state_lock:
        _state["artist"] = artist or ""
        _state["title"] = title or ""
        _state["playing"] = bool(playing)


def _snapshot() -> dict:
    with _state_lock:
        return dict(_state)


_PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Now Playing</title>
<style>
  :root {{ color-scheme: dark; }}
  * {{ box-sizing: border-box; }}
  html, body {{ height: 100%; }}
  body {{
    margin: 0; height: 100vh; overflow: hidden;
    display: flex; flex-direction: column;
    align-items: center; justify-content: center; gap: 4vh;
    background: #0b0b0d; color: #fff;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
  }}
  /* The board is the live emulator frame, pulled directly as an image so the
     full disc is always shown. Sized to the viewport, square, no border. */
  .board {{
    width: min(70vh, 90vw); height: min(70vh, 90vw);
    object-fit: contain; image-rendering: pixelated;
    border: 0; background: #000; display: block;
  }}
  .caption {{ text-align: center; max-width: 90vw; padding: 0 16px; }}
  .label {{
    text-transform: uppercase; letter-spacing: .18em; font-size: 12px;
    color: #8a8a92; margin-bottom: 8px;
  }}
  .title {{ font-size: clamp(20px, 3.2vh, 30px); font-weight: 600; line-height: 1.2; }}
  .artist {{
    font-size: clamp(16px, 2.4vh, 22px); font-weight: 400;
    color: #c7c7cf; margin-top: 4px;
  }}
  .idle {{ color: #6a6a72; font-style: italic; font-size: clamp(16px, 2.4vh, 22px); }}
</style>
</head>
<body>
  <img class="board" id="board" alt="LED board">
  <div class="caption" id="caption"><div class="idle">Waiting for a track…</div></div>
<script>
  // Refresh the board image from the emulator. A cache-busting query param
  // forces a fresh frame each tick.
  const board = document.getElementById('board');
  const BOARD_SRC = 'http://localhost:{emulator_port}/image';
  function refreshBoard() {{ board.src = BOARD_SRC + '?t=' + Date.now(); }}
  setInterval(refreshBoard, 1000 / 30); refreshBoard();

  async function tick() {{
    try {{
      const r = await fetch('/nowplaying.json', {{ cache: 'no-store' }});
      const d = await r.json();
      const el = document.getElementById('caption');
      if (d.playing && (d.title || d.artist)) {{
        el.innerHTML =
          '<div class="label">Now Playing</div>' +
          '<div class="title"></div><div class="artist"></div>';
        el.querySelector('.title').textContent = d.title || '';
        el.querySelector('.artist').textContent = d.artist || '';
        document.title = (d.artist ? d.artist + ' — ' : '') + (d.title || 'Now Playing');
      }} else {{
        el.innerHTML = '<div class="idle">Nothing playing</div>';
        document.title = 'Now Playing';
      }}
    }} catch (e) {{ /* server not up yet; keep trying */ }}
  }}
  setInterval(tick, 1000); tick();
</script>
</body>
</html>"""


class _Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: bytes, content_type: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):  # noqa: N802 (http.server naming)
        if self.path.startswith("/nowplaying.json"):
            body = json.dumps(_snapshot()).encode("utf-8")
            self._send(200, body, "application/json")
        elif self.path in ("/", "/index.html"):
            page = _PAGE.format(emulator_port=EMULATOR_PORT).encode("utf-8")
            self._send(200, page, "text/html; charset=utf-8")
        else:
            self._send(404, b"not found", "text/plain")

    def log_message(self, *args):  # silence per-request console spam
        pass


def start(port: int = DEFAULT_PORT) -> Optional[ThreadingHTTPServer]:
    """Start the caption server on a daemon thread. Returns the server, or None."""
    try:
        server = ThreadingHTTPServer(("0.0.0.0", port), _Handler)
    except OSError as exc:
        log.warning("Could not start Now Playing page on port %s: %s", port, exc)
        return None

    thread = threading.Thread(target=server.serve_forever, name="nowplaying", daemon=True)
    thread.start()
    log.info("Now Playing page: http://localhost:%s", port)
    return server
