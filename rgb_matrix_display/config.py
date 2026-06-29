"""Load configuration from a .env file with sensible defaults."""

import os

from dotenv import load_dotenv

load_dotenv()


def _get_float(key: str, default: float) -> float:
    raw = os.getenv(key)
    if raw is None or raw.strip() == "":
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def _get_int(key: str, default: int) -> int:
    raw = os.getenv(key)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError:
        return default


class Config:
    """Application configuration sourced from environment variables."""

    LASTFM_API_KEY = os.getenv("LASTFM_API_KEY", "")
    LASTFM_USERNAME = os.getenv("LASTFM_USERNAME", "")

    SPIN_SPEED = _get_float("SPIN_SPEED", 1.5)        # degrees per frame
    POLL_INTERVAL = _get_int("POLL_INTERVAL", 10)     # seconds

    LED_ROWS = _get_int("LED_ROWS", 64)
    LED_COLS = _get_int("LED_COLS", 64)
    LED_GPIO_SLOWDOWN = _get_int("LED_GPIO_SLOWDOWN", 2)  # use 4 for Pi 4

    @classmethod
    def validate(cls) -> None:
        """Raise a clear error if required settings are missing."""
        missing = []
        if not cls.LASTFM_API_KEY:
            missing.append("LASTFM_API_KEY")
        if not cls.LASTFM_USERNAME:
            missing.append("LASTFM_USERNAME")
        if missing:
            raise RuntimeError(
                "Missing required config: "
                + ", ".join(missing)
                + ". Copy .env.example to .env and fill it in."
            )


config = Config()
