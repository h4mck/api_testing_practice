import os
from math import isfinite
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[3]


def load_settings():
    """Read and validate configuration before sending requests."""
    load_dotenv(PROJECT_ROOT / ".env")
    base_url = os.getenv("BASE_URL", "").strip()
    parsed = urlsplit(base_url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError("BASE_URL must be an absolute http:// or https:// URL")
    try:
        timeout = float(os.getenv("API_TIMEOUT", "10"))
    except ValueError as error:
        raise ValueError("API_TIMEOUT must be a positive number") from error
    if not isfinite(timeout) or timeout <= 0:
        raise ValueError("API_TIMEOUT must be a finite positive number")
    return {"base_url": base_url.rstrip("/") + "/", "timeout": timeout}


def get_client(*, settings=None, event_hooks=None):
    """Create a synchronous client with finite network timeouts."""
    settings = settings if settings is not None else load_settings()
    return httpx.Client(
        base_url=settings["base_url"],
        timeout=httpx.Timeout(settings["timeout"]),
        event_hooks=event_hooks,
    )
