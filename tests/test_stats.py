from datetime import UTC, datetime
from typing import Any

from factory import rec, skip

from traffic_insights.stats import MIN_WINDOWS, SCHEMA_VERSION, THIN_MEASURED, build_report, input_hash
from traffic_insights.weeks import Week

W = Week(2026, 50)
NOW = datetime(2026, 12, 14, 10, 23, tzinfo=UTC)
CAM = {"id": "d7-301", "name": "I-105 at Sepulveda Blvd", "route": "I-105", "direction": "West", "postedMph": 65}
SRC = {"engineVersion": "abc", "summaryUpdated": "2026-12-14T09:00:00.000Z"}


def report(records: list[Any], previous: dict[str, Any] | None = None, camera: dict[str, Any] | None = None) -> Any:
    return build_report(records, CAM if camera is None else camera, W, previous, SRC, NOW)


def ten() -> list[Any]:
    return [rec(day=1 + i % 5, hour=8, minute=i, p50=50.0 + i) for i in range(10)]


def test_constants() -> None:
    assert (MIN_WINDOWS, THIN_MEASURED, SCHEMA_VERSION) == (3, 20, 1)


def test_header() -> None:
    r = report(ten())
    assert r["schemaVersion"] == 1
    assert r["week"] == "2026-W50"
    assert (r["from"], r["to"]) == ("2026-12-07", "2026-12-13")
    assert r["generatedAt"] == "2026-12-14T10:23:00Z"
    assert r["source"] == SRC
    assert r["camera"]["name"] == "I-105 at Sepulveda Blvd"


def test_unknown_camera_uses_id_and_posted_limit_from_records() -> None:
    r = report(ten(), camera={})
    assert r["camera"] == {"id": "d7-301", "name": None, "route": None, "direction": None, "postedMph": 65}


def test_typical_speed_and_sufficiency() -> None:
    assert report(ten())["typical"] == {"value": 54.5, "windows": 10}
    assert report(ten()[:2])["typical"] == {"value": None, "windows": 2}


def test_untrusted_and_zero_second_windows() -> None:
    recs = [*ten(), rec(p50=20.0, flags=["implausible"]), rec(p50=59.0, seconds=0)]
    r = report(recs)
    assert r["coverage"]["measured"] == 12
    assert r["typical"]["windows"] == 11  # implausible left out; seconds=0 still has trusted speeds
    assert r["volume"]["windows"] == 11  # seconds=0 left out of volume; implausible stays
    assert r["volume"]["value"] == 1800


def test_coverage() -> None:
    recs = [*ten()[:7], skip("moved"), skip("moved", day=2), skip("stream")]
    cov = report(recs)["coverage"]
    assert cov["windows"] == 10
    assert cov["measured"] == 7
    assert cov["availability"] == 0.7
    assert cov["skips"] == {"stream": 1, "moved": 2, "error": 0, "calibrating": 0}
    assert cov["detectors"] == {"nn": 7, "classic": 0}
    assert cov["calibrations"] == {"registry": 7, "auto": 0}


def test_thin() -> None:
    many = [rec(day=1 + i % 7, hour=i % 24, minute=i % 60) for i in range(20)]
    assert report(many[:19])["thin"] is True
    assert report(many)["thin"] is False


def test_by_hour_and_rankings() -> None:
    recs = [rec(day=d, hour=8, p50=50.0, tracks=100) for d in (1, 2, 3)]
    recs += [rec(day=d, hour=9, p50=40.0, tracks=300) for d in (1, 2)]  # only 2 windows: not enough
    recs += [rec(day=d, hour=17, p50=45.0, tracks=150) for d in (1, 2, 3)]
    r = report(recs)
    hours = {h["hour"]: h for h in r["byHour"]}
    assert len(r["byHour"]) == 24
    assert hours[8]["speed"] == {"value": 50.0, "windows": 3}
    assert hours[9]["speed"] == {"value": None, "windows": 2}
    assert hours[0]["volume"] == {"value": None, "windows": 0}
    assert r["busiestHour"] == {"hour": 17, "volume": 3000}
    assert r["slowestHour"] == {"hour": 17, "speed": 45.0}


def test_no_rankings_without_enough_data() -> None:
    r = report(ten()[:2])
    assert r["busiestHour"] is None and r["slowestHour"] is None


def test_weekday_weekend_note() -> None:
    recs = [rec(day=d, p50=55.0) for d in (1, 2, 3)]
    recs += [rec(day=6, hour=h, p50=62.0, calibration="auto") for h in (10, 11)] + [rec(day=7, p50=63.0)]
    ww = report(recs)["weekdayWeekend"]
    assert ww["weekday"] == {"value": 55.0, "windows": 3}
    assert ww["weekend"] == {"value": 62.0, "windows": 3}
    assert ww["note"] == "auto-calibration"
    assert report(recs[:3] + [rec(day=6, p50=60.0)])["weekdayWeekend"]["note"] is None


def prev(typical: float | None, detectors: list[str], volume: int | None = 1800) -> dict[str, Any]:
    return {
        "typical": {"value": typical, "windows": 10},
        "volume": {"value": volume, "windows": 10},
        "detectorsTrusted": detectors,
    }


def test_week_over_week() -> None:
    assert report(ten())["weekOverWeek"] == {"status": "no-previous", "speedChange": None, "volumeChange": None}
    assert report(ten(), prev(60.0, ["classic"]))["weekOverWeek"]["status"] == "method-changed"
    assert report(ten(), prev(60.0, ["classic", "nn"]))["weekOverWeek"]["status"] == "method-changed"
    assert report(ten(), prev(None, ["nn"]))["weekOverWeek"]["status"] == "not-enough-data"
    assert report(ten()[:2], prev(60.0, ["nn"]))["weekOverWeek"]["status"] == "not-enough-data"
    ok = report(ten(), prev(56.5, ["nn"], volume=1500))["weekOverWeek"]
    assert ok == {"status": "ok", "speedChange": -2.0, "volumeChange": 300}


def test_speeding_share() -> None:
    recs = [rec(speeding=2, vehicles=100), rec(day=2, speeding=0, vehicles=100), skip("moved")]
    assert report(recs + [rec(day=3, speeding=0, vehicles=100)])["speeding"]["share"] == round(2 / 300, 3)
    assert report([skip("moved")])["speeding"] == {"share": None, "vehicles": 0, "windows": 0}


def test_slowest_windows() -> None:
    recs = [rec(day=2, hour=8, minute=12, p50=41.0), rec(day=3, p50=40.0), rec(day=4, p50=55.0), rec(day=5, p50=42.0)]
    recs.append(rec(day=1, p50=10.0, flags=["few-vehicles"]))
    slow = report(recs)["slowestWindows"]
    assert [s["p50"] for s in slow] == [40.0, 41.0, 42.0]
    assert slow[1]["local"] == "Tue 08:12"
    assert slow[1]["t"] == "2026-12-08T16:12:00Z"


def test_empty_week_has_every_key() -> None:
    r = report([skip("stream")])
    assert r["coverage"]["availability"] == 0.0
    assert r["typical"] == {"value": None, "windows": 0}
    assert r["detectorsTrusted"] == []
    assert report([])["coverage"]["availability"] is None


def test_input_hash() -> None:
    a = ten()
    assert input_hash(a) == input_hash(list(reversed(a)))
    changed = [*a[:-1], rec(day=5, hour=8, minute=9, p50=59.0, vehicles=1)]
    assert input_hash(changed) != input_hash(a)
    assert report(a)["inputHash"] == input_hash(a)


def test_json_types_are_plain() -> None:
    import json

    json.dumps(report(ten()))  # no numpy types left


def test_speeding_share_needs_three_windows() -> None:
    two = [rec(speeding=1, vehicles=2), rec(day=2, speeding=0, vehicles=2)]
    assert report(two)["speeding"] == {"share": None, "vehicles": 4, "windows": 2}
    three = [*two, rec(day=3, speeding=0, vehicles=4)]
    assert report(three)["speeding"] == {"share": 0.125, "vehicles": 8, "windows": 3}
