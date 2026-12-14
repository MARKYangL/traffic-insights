from datetime import UTC, date, datetime

from traffic_insights.weeks import Week, is_weekend, last_complete_week, local_hour, local_label, utc_day_keys, week_of


def at(*a: int) -> datetime:
    return datetime(*a, tzinfo=UTC)


def test_week_boundary_is_local_midnight() -> None:
    assert week_of(at(2026, 12, 14, 7, 59)) == Week(2026, 50)  # Sunday 23:59 PST
    assert week_of(at(2026, 12, 14, 8, 0)) == Week(2026, 51)


def test_dst_weeks() -> None:
    assert week_of(at(2026, 3, 9, 6, 59)) == Week(2026, 10)  # Sunday Mar 8 23:59 PDT
    assert week_of(at(2026, 3, 9, 7, 0)) == Week(2026, 11)
    assert week_of(at(2026, 11, 2, 7, 59)) == Week(2026, 44)  # Sunday Nov 1 23:59 PST
    assert week_of(at(2026, 11, 2, 8, 0)) == Week(2026, 45)


def test_last_complete_week() -> None:
    assert last_complete_week(at(2026, 12, 14, 10, 23)) == Week(2026, 50)
    assert last_complete_week(at(2026, 12, 14, 7, 0)) == Week(2026, 49)  # still Sunday locally


def test_week_parts() -> None:
    w = Week.parse("2026-W50")
    assert w == Week(2026, 50)
    assert w.label == "2026-W50"
    assert w.monday == date(2026, 12, 7)
    assert w.sunday == date(2026, 12, 13)
    assert Week(2026, 1).previous() == Week(2025, 52)
    assert Week.parse("2026-W03").label == "2026-W03"


def test_utc_day_keys() -> None:
    keys = utc_day_keys(Week(2026, 50))
    assert keys[0] == "2026-12-06"
    assert keys[-1] == "2026-12-14"
    assert len(keys) == 9


def test_local_helpers() -> None:
    t = at(2026, 12, 8, 16, 12)  # Tue 08:12 PST
    assert local_label(t) == "Tue 08:12"
    assert local_hour(t) == 8
    assert not is_weekend(t)
    assert is_weekend(at(2026, 12, 13, 20, 0))  # Sunday noon
