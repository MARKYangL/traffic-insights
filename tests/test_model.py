from typing import Any

from traffic_insights.model import measured, parse_records, trusted, vph


def raw(**over: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "t": "2026-12-08T16:12:00.000Z",
        "cam": "d7-301",
        "postedMph": 65,
        "thresholdMph": 75,
        "status": "ok",
        "reason": None,
        "seconds": 180,
        "tracks": 90,
        "vehicles": 88,
        "speedMph": {"p10": 50.0, "p50": 58.0, "p90": 66.0, "mean": 58.2},
        "speeding": 1,
        "towards": 0,
        "away": 88,
        "flags": [],
        "detector": "nn",
        "calibration": "registry",
    }
    base.update(over)
    return base


def test_missing_method_fields_default_to_classic_and_registry() -> None:
    r = raw()
    del r["detector"], r["calibration"]
    rec = parse_records([r])[0]
    assert rec.detector == "classic"
    assert rec.calibration == "registry"


def test_null_speeds() -> None:
    rec = parse_records([raw(status="skipped", reason="moved", speedMph=None, seconds=0)])[0]
    assert rec.p50 is None
    assert not measured(rec)
    assert not trusted(rec)


def test_trusted_flags() -> None:
    assert not trusted(parse_records([raw(flags=["few-vehicles"])])[0])
    assert not trusted(parse_records([raw(flags=["implausible"])])[0])
    assert trusted(parse_records([raw(flags=[])])[0])


def test_vehicles_per_hour() -> None:
    assert vph(parse_records([raw(tracks=90, seconds=180)])[0]) == 1800.0
    assert vph(parse_records([raw(seconds=0)])[0]) is None
    assert vph(parse_records([raw(status="skipped", reason="stream")])[0]) is None


def test_time_is_aware_utc() -> None:
    rec = parse_records([raw()])[0]
    assert rec.t.utcoffset() is not None
    assert rec.t.isoformat() == "2026-12-08T16:12:00+00:00"
