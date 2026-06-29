"""Image handling: download, resize, circular mask, and rotation."""

import io
import logging
from typing import Optional

import requests
from PIL import Image, ImageDraw

from config import config

log = logging.getLogger(__name__)

DOWNLOAD_TIMEOUT = 8  # seconds

# Supersample factor for a smoother circular edge and cleaner rotation.
_SS = 4


def _build_circle_mask(size: int) -> Image.Image:
    """Build an anti-aliased circular (disc) alpha mask of the given size."""
    big = size * _SS
    mask = Image.new("L", (big, big), 0)
    draw = ImageDraw.Draw(mask)
    draw.ellipse((0, 0, big - 1, big - 1), fill=255)
    return mask.resize((size, size), Image.LANCZOS)


def download_album_art(url: str) -> Optional[Image.Image]:
    """Download album art from a URL. Returns an RGB image or None on failure."""
    if not url:
        return None
    try:
        resp = requests.get(url, timeout=DOWNLOAD_TIMEOUT)
        resp.raise_for_status()
        img = Image.open(io.BytesIO(resp.content))
        img.load()
        return img.convert("RGB")
    except requests.RequestException as exc:
        log.warning("Album art download failed: %s", exc)
        return None
    except (OSError, ValueError) as exc:
        log.warning("Album art could not be decoded: %s", exc)
        return None


def prepare_disc(img: Image.Image, size: Optional[int] = None) -> Image.Image:
    """Resize art to `size` and apply a circular mask, yielding an RGBA disc.

    The transparent corners let the spinning disc rotate over a black field
    without a visible square frame.
    """
    if size is None:
        size = min(config.LED_COLS, config.LED_ROWS)

    art = img.convert("RGB").resize((size, size), Image.LANCZOS)
    disc = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    disc.paste(art, (0, 0))
    disc.putalpha(_build_circle_mask(size))
    return disc


def rotate_disc(disc: Image.Image, angle: float) -> Image.Image:
    """Rotate the disc around its centre, preserving the transparent corners."""
    return disc.rotate(angle, resample=Image.BILINEAR, expand=False)


def compose_on_canvas(disc: Image.Image, cols: int, rows: int) -> Image.Image:
    """Centre an RGBA disc on a black RGB canvas sized for the matrix."""
    canvas = Image.new("RGB", (cols, rows), (0, 0, 0))
    x = (cols - disc.width) // 2
    y = (rows - disc.height) // 2
    canvas.paste(disc, (x, y), disc)
    return canvas
