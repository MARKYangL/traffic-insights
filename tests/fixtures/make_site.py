"""Writes tests/fixtures/site: a tiny copy of Traffic Watch's and Lens's published files.

Run it again after changing it: python tests/fixtures/make_site.py

Contents:
- camera d7-301: week 2026-W49 has 7 windows, 6 of them classic (a thin week); week 2026-W50 has 32 windows:
  27 measured with the nn detector (one implausible, one with seconds 0, two weekend ones auto-calibrated)
  and 5 skipped; plus one record on each side of W50 (Sunday evening of W49, Monday of W51) for week edges.
- camera d7-999: records in W49 only, and Lens does not know it.
"""

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).parent / "site"
TZ = ZoneInfo("America/Los_Angeles")


def rec(cam: str, local: datetime, **over: object) -> dict[str, object]:
    t = local.replace(tzinfo=TZ).astimezone(UTC)
    p50 = over.pop("p50", 58.0)
    r: dict[str, object] = {
        "t": t.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
        "cam": cam,
        "postedMph": 65,
        "thresholdMph": 75,
        "status": "ok",
        "reason": None,
        "seconds": 180,
        "tracks": 90,
        "vehicles": 88,
        "speedMph": {"p10": p50 - 6, "p50": p50, "p90": p50 + 7, "mean": p50},
        "speeding": 1,
        "towards": 0,
        "away": 88,
        "flags": [],
        "detector": "nn",
        "calibration": "registry",
    }
    r.update(over)
    return r


def skipped(cam: str, local: datetime, reason: str) -> dict[str, object]:
    return rec(
        cam,
        local,
        status="skipped",
        reason=reason,
        seconds=0,
        tracks=0,
        vehicles=0,
        speedMph=None,
        speeding=0,
        away=0,
        detector=None,
        calibration=None,
    )


def build() -> list[dict[str, object]]:
    out = []
    # W49 (Nov 30 - Dec 6): 6 classic windows on d7-301, and 3 on d7-999
    for i in range(6):
        out.append(rec("d7-301", datetime(2026, 12, 1 + i, 8, 10), p50=60.0, detector="classic", tracks=80))
    for i in range(3):
        out.append(rec("d7-999", datetime(2026, 12, 2 + i, 9, 5), p50=55.0))
    out.append(rec("d7-301", datetime(2026, 12, 6, 20, 0), p50=99.0))  # Sunday evening, still W49
    # W50 (Dec 7 - 13): 25 measured on d7-301 at hours 7, 8, 17, 22 and weekend noon
    day = datetime(2026, 12, 7)
    for d in range(5):  # Mon-Fri
        base = day + timedelta(days=d)
        out.append(rec("d7-301", base.replace(hour=7, minute=17), p50=50.0 + d, tracks=110))
        out.append(rec("d7-301", base.replace(hour=8, minute=17), p50=52.0 + d, tracks=120))
        out.append(rec("d7-301", base.replace(hour=17, minute=17), p50=45.0 + d, tracks=130))
        out.append(rec("d7-301", base.replace(hour=22, minute=17), p50=62.0, tracks=40))
    for d in (5, 6):  # Sat, Sun
        base = day + timedelta(days=d)
        out.append(rec("d7-301", base.replace(hour=12, minute=17), p50=61.0, tracks=70, calibration="auto"))
        out.append(rec("d7-301", base.replace(hour=13, minute=17), p50=63.0, tracks=75))
    out.append(rec("d7-301", day.replace(hour=23, minute=17), p50=20.0, flags=["implausible"]))
    out.append(rec("d7-301", (day + timedelta(days=6)).replace(hour=15, minute=17), p50=64.0, seconds=0))
    out.append(rec("d7-301", (day + timedelta(days=6)).replace(hour=16, minute=17), p50=64.5, speeding=3))
    for i, reason in enumerate(["moved", "moved", "stream", "calibrating", "error"]):
        out.append(skipped("d7-301", (day + timedelta(days=i)).replace(hour=3, minute=17), reason))
    out.append(rec("d7-301", datetime(2026, 12, 14, 1, 0), p50=11.0))  # Monday of W51
    return out


def main() -> None:
    records = build()
    days: dict[str, list[dict[str, object]]] = {}
    for r in records:
        days.setdefault(str(r["t"])[:10], []).append(r)
    data = ROOT / "traffic-watch" / "data"
    (data / "days").mkdir(parents=True, exist_ok=True)
    for old in (data / "days").glob("*.json"):
        old.unlink()
    for k, rs in sorted(days.items()):
        (data / "days" / f"{k}.json").write_text(json.dumps(sorted(rs, key=lambda r: str(r["t"])), indent=1) + "\n")
    summary = {
        "engineVersion": "abc123",
        "updated": "2026-12-14T21:15:00.000Z",
        "days": sorted(days),
        "cams": {"d7-301": {"latest": None}, "d7-999": {"latest": None}},
    }
    (data / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")
    lens = ROOT / "lens"
    lens.mkdir(parents=True, exist_ok=True)
    cams = {
        "cameras": [
            {
                "id": "d7-301",
                "name": "I-105 at Sepulveda Blvd",
                "route": "I-105",
                "direction": "West",
                "postedMph": 65,
                "stream": None,
            }
        ]
    }
    (lens / "cameras.json").write_text(json.dumps(cams, indent=1) + "\n")


if __name__ == "__main__":
    main()
