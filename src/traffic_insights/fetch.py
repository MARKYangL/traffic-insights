"""Reading Traffic Watch's published records and Lens's camera list."""

import http.client
import json
import logging
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Protocol

from .model import Record, parse_records
from .weeks import Week, utc_day_keys, week_of

DATA = "https://markyangl.github.io/traffic-watch/data/"
CAMERAS = "https://markyangl.github.io/lens/cameras.json"

log = logging.getLogger(__name__)


class FetchError(Exception):
    pass


class Source(Protocol):
    def get_json(self, url: str) -> Any: ...


class HttpSource:
    def __init__(self, timeout: float = 30) -> None:
        self.timeout = timeout

    def get_json(self, url: str) -> Any:
        req = urllib.request.Request(url, headers={"User-Agent": "traffic-insights"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return json.load(resp)
        except (OSError, http.client.HTTPException, json.JSONDecodeError) as e:  # URLError is an OSError
            raise FetchError(f"{url}: {e}") from e


class DirSource:
    """Serves URLs under `prefix` from files under `root` (tests, and runs against a local copy)."""

    def __init__(self, root: Path, prefix: str) -> None:
        self.root = root
        self.prefix = prefix

    def get_json(self, url: str) -> Any:
        if not url.startswith(self.prefix):
            raise FetchError(f"{url}: outside {self.prefix}")
        path = self.root / url.removeprefix(self.prefix)
        try:
            return json.loads(path.read_text())
        except (OSError, json.JSONDecodeError) as e:
            raise FetchError(f"{url}: {e}") from e


def load_summary(src: Source) -> dict[str, Any]:
    summary: dict[str, Any] = src.get_json(DATA + "summary.json")
    return summary


def load_week(src: Source, summary: dict[str, Any], cam: str, w: Week) -> list[Record]:
    """The camera's records whose local time falls in the week, oldest first."""
    available = set(summary.get("days") or [])
    raw: list[dict[str, Any]] = []
    for key in utc_day_keys(w):
        if key in available:
            raw.extend(r for r in src.get_json(f"{DATA}days/{key}.json") if r.get("cam") == cam)
    return sorted((r for r in parse_records(raw) if week_of(r.t) == w), key=lambda r: r.t)


def load_cameras(src: Source) -> dict[str, dict[str, Any]]:
    """Lens's camera registry by id; empty when it cannot be read (reports then use bare ids)."""
    try:
        data = src.get_json(CAMERAS)
    except FetchError as e:
        log.warning("camera list unavailable, using camera ids: %s", e)
        return {}
    return {c["id"]: c for c in data.get("cameras", [])}
