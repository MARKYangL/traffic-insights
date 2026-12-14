import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from factory import rec

from traffic_insights.stats import build_report
from traffic_insights.store import read_report, report_path, write_index, write_report
from traffic_insights.weeks import Week

W = Week(2026, 50)


def make(records: list[Any], now: datetime, w: Week = W, cam: str = "d7-301") -> dict[str, Any]:
    return build_report(records, {"id": cam, "name": "Cam " + cam}, w, None, {}, now)


RECS = [rec(day=d, p50=55.0) for d in (1, 2, 3)]


def test_paths(tmp_path: Path) -> None:
    assert report_path(tmp_path, "d7-301", W) == tmp_path / "reports" / "d7-301" / "2026-W50.json"


def test_same_input_is_not_rewritten(tmp_path: Path) -> None:
    first = make(RECS, datetime(2026, 12, 14, tzinfo=UTC))
    assert write_report(tmp_path, first) is True
    again = make(RECS, datetime(2026, 12, 21, tzinfo=UTC))
    assert write_report(tmp_path, again) is False
    stored = read_report(tmp_path, "d7-301", W)
    assert stored is not None and stored["generatedAt"] == "2026-12-14T00:00:00Z"
    text = report_path(tmp_path, "d7-301", W).read_text()
    assert text.endswith("}\n")


def test_changed_input_is_rewritten(tmp_path: Path) -> None:
    write_report(tmp_path, make(RECS, datetime(2026, 12, 14, tzinfo=UTC)))
    changed = make([*RECS, rec(day=4, p50=50.0)], datetime(2026, 12, 21, tzinfo=UTC))
    assert write_report(tmp_path, changed) is True
    stored = read_report(tmp_path, "d7-301", W)
    assert stored is not None and stored["coverage"]["windows"] == 4


def test_read_missing(tmp_path: Path) -> None:
    assert read_report(tmp_path, "d7-301", W) is None


def test_index_newest_first(tmp_path: Path) -> None:
    now = datetime(2026, 12, 14, tzinfo=UTC)
    write_report(tmp_path, make(RECS, now, Week(2026, 49), "d7-999"))
    write_report(tmp_path, make(RECS, now, Week(2026, 50), "d7-999"))
    write_report(tmp_path, make(RECS, now, Week(2026, 50), "d7-301"))
    index = write_index(tmp_path)
    assert [(e["week"], e["camera"]) for e in index] == [
        ("2026-W50", "d7-301"),
        ("2026-W50", "d7-999"),
        ("2026-W49", "d7-999"),
    ]
    first = index[0]
    assert first == {
        "camera": "d7-301",
        "name": "Cam d7-301",
        "week": "2026-W50",
        "from": "2026-12-07",
        "to": "2026-12-13",
        "typical": 55.0,
        "availability": 1.0,
        "thin": True,
        "path": "reports/d7-301/2026-W50.json",
    }
    assert json.loads((tmp_path / "reports" / "index.json").read_text()) == index
