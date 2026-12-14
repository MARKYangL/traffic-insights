"""ISO weeks in the cameras' local time (Monday to Sunday, America/Los_Angeles)."""

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

TZ = ZoneInfo("America/Los_Angeles")
DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


@dataclass(frozen=True, order=True)
class Week:
    year: int
    week: int

    @property
    def label(self) -> str:
        return f"{self.year}-W{self.week:02d}"

    @property
    def monday(self) -> date:
        return date.fromisocalendar(self.year, self.week, 1)

    @property
    def sunday(self) -> date:
        return date.fromisocalendar(self.year, self.week, 7)

    def previous(self) -> "Week":
        return week_of_date(self.monday - timedelta(days=7))

    def next(self) -> "Week":
        return week_of_date(self.monday + timedelta(days=7))

    @staticmethod
    def parse(label: str) -> "Week":
        m = re.fullmatch(r"(\d{4})-W(\d{2})", label)
        if not m:
            raise ValueError(f"not a week label: {label!r} (expected like 2026-W50)")
        w = Week(int(m[1]), int(m[2]))
        w.monday  # noqa: B018  raises ValueError for a week that does not exist
        return w


def week_of_date(d: date) -> Week:
    iso = d.isocalendar()
    return Week(iso.year, iso.week)


def local(t: datetime) -> datetime:
    return t.astimezone(TZ)


def week_of(t: datetime) -> Week:
    return week_of_date(local(t).date())


def last_complete_week(now: datetime) -> Week:
    return week_of(now).previous()


def utc_day_keys(w: Week) -> list[str]:
    """UTC day files that can hold records of the week: a local day spans two UTC days."""
    start = w.monday - timedelta(days=1)
    return [(start + timedelta(days=i)).isoformat() for i in range(9)]


def local_label(t: datetime) -> str:
    lt = local(t)
    return f"{DAYS[lt.weekday()]} {lt:%H:%M}"


def local_hour(t: datetime) -> int:
    return local(t).hour


def is_weekend(t: datetime) -> bool:
    return local(t).weekday() >= 5
