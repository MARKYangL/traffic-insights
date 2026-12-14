import json
import shutil
from pathlib import Path

import pytest

from traffic_insights.cli import main

SITE = Path(__file__).parent / "fixtures" / "site"
NOW = "2026-12-14T10:23:00Z"


def run(*args: str) -> int:
    return main([*args, "--source-dir", str(SITE), "--now", NOW])


def test_backfill(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert run("build", "--data", str(tmp_path), "--backfill") == 0
    files = sorted(p.relative_to(tmp_path).as_posix() for p in (tmp_path / "reports").rglob("*.json"))
    assert files == [
        "reports/d7-301/2026-W49.json",
        "reports/d7-301/2026-W50.json",
        "reports/d7-999/2026-W49.json",
        "reports/index.json",
    ]
    out = capsys.readouterr().out
    assert "d7-999 2026-W50: no records" in out
    assert "d7-301 2026-W50: written" in out
    w50 = json.loads((tmp_path / "reports/d7-301/2026-W50.json").read_text())
    assert w50["coverage"]["windows"] == 32
    assert w50["weekOverWeek"]["status"] == "method-changed"  # W49 was classic
    assert w50["camera"]["name"] == "I-105 at Sepulveda Blvd"
    assert w50["source"] == {"engineVersion": "abc123", "summaryUpdated": "2026-12-14T21:15:00.000Z"}
    index = json.loads((tmp_path / "reports/index.json").read_text())
    assert index[0]["week"] == "2026-W50"


def test_second_run_changes_nothing(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    run("build", "--data", str(tmp_path), "--backfill")
    capsys.readouterr()
    assert run("build", "--data", str(tmp_path), "--last") == 0
    assert "d7-301 2026-W50: unchanged" in capsys.readouterr().out


def test_single_week(tmp_path: Path) -> None:
    assert run("build", "--data", str(tmp_path), "--week", "2026-W49") == 0
    assert (tmp_path / "reports/d7-301/2026-W49.json").exists()
    assert not (tmp_path / "reports/d7-301/2026-W50.json").exists()


def test_missing_day_file_writes_nothing(tmp_path: Path) -> None:
    site = tmp_path / "site"
    shutil.copytree(SITE, site)
    (site / "traffic-watch/data/days/2026-12-10.json").unlink()
    data = tmp_path / "data"
    assert main(["build", "--data", str(data), "--backfill", "--source-dir", str(site), "--now", NOW]) == 1
    assert not (data / "reports").exists() or not any((data / "reports").rglob("*.json"))


def test_bad_week_label(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        run("build", "--data", str(tmp_path), "--week", "2026-50")


def test_last_also_rebuilds_the_two_weeks_before(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    # records that arrive after a week was built still reach its report on the next weekly run
    assert run("build", "--data", str(tmp_path), "--last") == 0
    out = capsys.readouterr().out
    assert "d7-301 2026-W50: written" in out
    assert "d7-301 2026-W49: written" in out
    assert "d7-301 2026-W48: no records" in out
