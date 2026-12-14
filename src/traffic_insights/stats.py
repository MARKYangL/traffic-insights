"""The weekly report of one camera, computed from that week's records.

Every statistic carries the number of windows behind it, and is left empty (None) when fewer than
MIN_WINDOWS windows support it, so a page never states more than the data can carry.
"""

import hashlib
import json
from collections import Counter
from datetime import UTC, datetime
from typing import Any

import pandas as pd

from .model import Record, measured, trusted, vph
from .weeks import Week, is_weekend, local_hour, local_label

SCHEMA_VERSION = 1
MIN_WINDOWS = 3
THIN_MEASURED = 20
SKIP_REASONS = ("stream", "moved", "error", "calibrating")


def iso_utc(t: datetime) -> str:
    return t.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def input_hash(records: list[Record]) -> str:
    """Identifies a week's input: same records in any order give the same hash."""
    raws = sorted((dict(r.raw) for r in records), key=lambda r: (r.get("t", ""), r.get("cam", "")))
    blob = json.dumps(raws, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(blob.encode()).hexdigest()


def stat(values: "pd.Series[float]", digits: int) -> dict[str, Any]:
    """{"value", "windows"}: the median, or None when fewer than MIN_WINDOWS values."""
    clean = values.dropna()
    n = int(clean.size)
    if n < MIN_WINDOWS:
        return {"value": None, "windows": n}
    m = float(clean.median())
    return {"value": round(m, digits) if digits else int(round(m)), "windows": n}


def frame(records: list[Record]) -> pd.DataFrame:
    rows = [
        {
            "hour": local_hour(r.t),
            "weekend": is_weekend(r.t),
            "measured": measured(r),
            "trusted": trusted(r),
            "p50": r.p50 if trusted(r) else None,
            "vph": vph(r),
            "detector": r.detector,
            "calibration": r.calibration,
            "speeding": r.speeding if measured(r) else 0,
            "vehicles": r.vehicles if measured(r) else 0,
        }
        for r in records
    ]
    cols = ["hour", "weekend", "measured", "trusted", "p50", "vph", "detector", "calibration", "speeding", "vehicles"]
    df = pd.DataFrame(rows, columns=cols)
    # explicit dtypes keep boolean filtering working on an empty week
    df = df.astype({"hour": int, "weekend": bool, "measured": bool, "trusted": bool, "speeding": int, "vehicles": int})
    df["p50"] = df["p50"].astype(float)
    df["vph"] = df["vph"].astype(float)
    return df


def camera_info(records: list[Record], camera: dict[str, Any]) -> dict[str, Any]:
    posted = camera.get("postedMph")
    if posted is None:
        posted = next((r.posted_mph for r in records if r.posted_mph is not None), None)
    return {
        "id": camera.get("id") or (records[0].cam if records else None),
        "name": camera.get("name"),
        "route": camera.get("route"),
        "direction": camera.get("direction"),
        "postedMph": posted,
    }


def week_over_week(
    typical: dict[str, Any], volume: dict[str, Any], detectors: list[str], previous: dict[str, Any] | None
) -> dict[str, Any]:
    def result(status: str, speed: float | None = None, vol: int | None = None) -> dict[str, Any]:
        return {"status": status, "speedChange": speed, "volumeChange": vol}

    if previous is None:
        return result("no-previous")
    prev_typical = previous["typical"]["value"]
    if typical["value"] is None or prev_typical is None:
        return result("not-enough-data")
    prev_detectors = previous.get("detectorsTrusted") or []
    if len(detectors) != 1 or detectors != prev_detectors:
        return result("method-changed")
    prev_volume = previous["volume"]["value"]
    vol = None if volume["value"] is None or prev_volume is None else volume["value"] - prev_volume
    return result("ok", round(typical["value"] - prev_typical, 1), vol)


def build_report(
    records: list[Record],
    camera: dict[str, Any],
    w: Week,
    previous: dict[str, Any] | None,
    source: dict[str, Any],
    now: datetime,
) -> dict[str, Any]:
    df = frame(records)
    meas = df[df["measured"]]
    trust = df[df["trusted"]]

    windows, n_measured = len(df), len(meas)
    skips = Counter(r.reason for r in records if not measured(r))
    coverage = {
        "windows": windows,
        "measured": n_measured,
        "availability": round(n_measured / windows, 3) if windows else None,
        "skips": {k: skips.get(k, 0) for k in SKIP_REASONS},
        "detectors": {k: int((meas["detector"] == k).sum()) for k in ("nn", "classic")},
        "calibrations": {k: int((meas["calibration"] == k).sum()) for k in ("registry", "auto")},
    }

    typical = stat(trust["p50"], 1)
    volume = stat(meas["vph"], 0)

    def side(weekend: bool) -> pd.DataFrame:
        return trust[trust["weekend"] == weekend]

    auto_heavy = any(len(s) and (s["calibration"] == "auto").sum() * 2 > len(s) for s in (side(False), side(True)))
    weekday_weekend = {
        "weekday": stat(side(False)["p50"], 1),
        "weekend": stat(side(True)["p50"], 1),
        "note": "auto-calibration" if auto_heavy else None,
    }

    by_hour: list[dict[str, Any]] = [
        {
            "hour": h,
            "speed": stat(trust[trust["hour"] == h]["p50"], 1),
            "volume": stat(meas[meas["hour"] == h]["vph"], 0),
        }
        for h in range(24)
    ]
    with_volume = [h for h in by_hour if h["volume"]["value"] is not None]
    with_speed = [h for h in by_hour if h["speed"]["value"] is not None]
    busiest = max(with_volume, key=lambda h: h["volume"]["value"], default=None)
    slowest = min(with_speed, key=lambda h: h["speed"]["value"], default=None)

    vehicles = int(meas["vehicles"].sum())
    slow = sorted((r for r in records if trusted(r)), key=lambda r: (r.p50, r.t))[:3]
    detectors = sorted(set(trust["detector"]))

    return {
        "schemaVersion": SCHEMA_VERSION,
        "week": w.label,
        "from": w.monday.isoformat(),
        "to": w.sunday.isoformat(),
        "generatedAt": iso_utc(now),
        "inputHash": input_hash(records),
        "source": dict(source),
        "camera": camera_info(records, camera),
        "thin": n_measured < THIN_MEASURED,
        "coverage": coverage,
        "typical": typical,
        "volume": volume,
        "weekdayWeekend": weekday_weekend,
        "byHour": by_hour,
        "busiestHour": None if busiest is None else {"hour": busiest["hour"], "volume": busiest["volume"]["value"]},
        "slowestHour": None if slowest is None else {"hour": slowest["hour"], "speed": slowest["speed"]["value"]},
        "weekOverWeek": week_over_week(typical, volume, detectors, previous),
        "speeding": {
            "share": round(int(meas["speeding"].sum()) / vehicles, 3)
            if vehicles and n_measured >= MIN_WINDOWS
            else None,
            "vehicles": vehicles,
            "windows": n_measured,
        },
        "slowestWindows": [{"t": iso_utc(r.t), "local": local_label(r.t), "p50": r.p50} for r in slow],
        "detectorsTrusted": detectors,
    }
