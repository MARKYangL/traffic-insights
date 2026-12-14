import json
from pathlib import Path
from typing import Any

import pytest

from traffic_insights.fetch import CAMERAS, DATA, DirSource, FetchError, load_cameras, load_summary, load_week
from traffic_insights.weeks import Week, week_of

SITE = Path(__file__).parent / "fixtures" / "site"
PREFIX = "https://markyangl.github.io/"


def source(root: Path = SITE) -> DirSource:
    return DirSource(root, PREFIX)


def test_urls_match_the_published_sites() -> None:
    assert DATA == "https://markyangl.github.io/traffic-watch/data/"
    assert CAMERAS == "https://markyangl.github.io/lens/cameras.json"


def test_load_week_keeps_only_that_camera_and_week() -> None:
    src = source()
    recs = load_week(src, load_summary(src), "d7-301", Week(2026, 50))
    assert len(recs) == 32
    assert {r.cam for r in recs} == {"d7-301"}
    assert all(week_of(r.t) == Week(2026, 50) for r in recs)
    assert [r.t for r in recs] == sorted(r.t for r in recs)
    assert 99.0 not in {r.p50 for r in recs} and 11.0 not in {r.p50 for r in recs}  # the edge records


class Recording(DirSource):
    def __init__(self, root: Path, prefix: str) -> None:
        super().__init__(root, prefix)
        self.urls: list[str] = []

    def get_json(self, url: str) -> Any:
        self.urls.append(url)
        return super().get_json(url)


def test_days_not_in_summary_are_not_requested() -> None:
    src = Recording(SITE, PREFIX)
    summary = load_summary(src)
    summary["days"] = [d for d in summary["days"] if d != "2026-12-10"]
    recs = load_week(src, summary, "d7-301", Week(2026, 50))
    assert not any("2026-12-10" in u for u in src.urls)
    assert 0 < len(recs) < 32


def test_cameras_missing_gives_empty(tmp_path: Path) -> None:
    assert load_cameras(source(tmp_path)) == {}
    assert load_cameras(source())["d7-301"]["name"] == "I-105 at Sepulveda Blvd"


def test_bad_day_file_raises(tmp_path: Path) -> None:
    data = tmp_path / "traffic-watch" / "data"
    (data / "days").mkdir(parents=True)
    (data / "summary.json").write_text(json.dumps({"days": ["2026-12-08"], "cams": {}}))
    (data / "days" / "2026-12-08.json").write_text("{not json")
    with pytest.raises(FetchError):
        load_week(source(tmp_path), load_summary(source(tmp_path)), "d7-301", Week(2026, 50))


def test_missing_listed_day_raises(tmp_path: Path) -> None:
    data = tmp_path / "traffic-watch" / "data"
    data.mkdir(parents=True)
    (data / "summary.json").write_text(json.dumps({"days": ["2026-12-08"], "cams": {}}))
    with pytest.raises(FetchError):
        load_week(source(tmp_path), load_summary(source(tmp_path)), "d7-301", Week(2026, 50))


def test_connection_drop_while_reading_cameras_falls_back(monkeypatch: pytest.MonkeyPatch) -> None:
    import http.client

    from traffic_insights.fetch import HttpSource

    def boom(*a: object, **k: object) -> object:
        raise http.client.RemoteDisconnected("closed")

    monkeypatch.setattr("urllib.request.urlopen", boom)
    with pytest.raises(FetchError):
        HttpSource().get_json(CAMERAS)
    assert load_cameras(HttpSource()) == {}

    def reset(*a: object, **k: object) -> object:
        raise ConnectionResetError("reset")

    monkeypatch.setattr("urllib.request.urlopen", reset)
    assert load_cameras(HttpSource()) == {}
