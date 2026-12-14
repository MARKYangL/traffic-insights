"""Builds Records for tests: rec(day=1, hour=8, p50=58.0, ...) in local time of week 2026-W50."""

from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

from traffic_insights.model import Record, parse_records

TZ = ZoneInfo("America/Los_Angeles")


def rec(day: int = 1, hour: int = 8, minute: int = 12, p50: float | None = 58.0, **over: Any) -> Record:
    """day 1 = Monday 2026-12-07 ... day 7 = Sunday 2026-12-13."""
    t = datetime(2026, 12, 6 + day, hour, minute, tzinfo=TZ).astimezone(UTC)
    raw: dict[str, Any] = {
        "t": t.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
        "cam": "d7-301",
        "postedMph": 65,
        "status": "ok",
        "reason": None,
        "seconds": 180,
        "tracks": 90,
        "vehicles": 88,
        "speedMph": None if p50 is None else {"p10": p50 - 6, "p50": p50, "p90": p50 + 7, "mean": p50},
        "speeding": 1,
        "flags": [],
        "detector": "nn",
        "calibration": "registry",
    }
    raw.update(over)
    return parse_records([raw])[0]


def skip(reason: str, day: int = 1, hour: int = 3) -> Record:
    return rec(
        day,
        hour,
        p50=None,
        status="skipped",
        reason=reason,
        seconds=0,
        tracks=0,
        vehicles=0,
        speeding=0,
        detector=None,
        calibration=None,
    )
