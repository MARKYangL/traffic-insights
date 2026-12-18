import json
import re
from pathlib import Path

import pytest

from traffic_insights.charts import by_hour_svg
from traffic_insights.cli import main
from traffic_insights.site import I18N, render_site

SITE = Path(__file__).parent / "fixtures" / "site"


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path]:
    root = tmp_path_factory.mktemp("built")
    data, out = root / "data", root / "out"
    assert (
        main(["build", "--data", str(data), "--backfill", "--source-dir", str(SITE), "--now", "2026-12-14T10:23Z"]) == 0
    )
    render_site(data, out)
    return data, out


def page(out: Path, cam: str, week: str) -> str:
    return (out / cam / week / "index.html").read_text()


def test_both_languages_have_the_same_keys() -> None:
    assert set(I18N["en"]) == set(I18N["zh"])


def test_index_lists_every_report(built: tuple[Path, Path]) -> None:
    data, out = built
    html = (out / "index.html").read_text()
    for entry in json.loads((data / "reports/index.json").read_text()):
        assert f'href="{entry["camera"]}/{entry["week"]}/"' in html
    assert (out / ".nojekyll").exists()
    assert (out / "reports/index.json").exists()


def test_report_page(built: tuple[Path, Path]) -> None:
    _, out = built
    html = page(out, "d7-301", "2026-W50")
    assert html.count("<svg") == 2
    assert "I-105 at Sepulveda Blvd" in html
    report = json.loads((out / "reports/d7-301/2026-W50.json").read_text())
    assert f"{report['typical']['value']} mph" in html
    assert "周末" in html and "Weekend" in html  # both languages are on the page


def test_thin_week_says_so(built: tuple[Path, Path]) -> None:
    _, out = built
    html = page(out, "d7-301", "2026-W49")
    assert "Few windows were measured this week" in html
    assert "本周测到的时段较少" in html


def test_missing_statistic_shows_its_window_count(built: tuple[Path, Path]) -> None:
    _, out = built
    html = page(out, "d7-999", "2026-W49")  # 3 weekday windows, no weekend ones
    assert "Not enough data (0 windows)" in html
    assert "数据不足（0 个时段）" in html


def test_unknown_camera_falls_back_to_id(built: tuple[Path, Path]) -> None:
    _, out = built
    assert "<h1>d7-999</h1>" in page(out, "d7-999", "2026-W49")


def test_rendering_is_deterministic(built: tuple[Path, Path], tmp_path: Path) -> None:
    data, out = built
    render_site(data, tmp_path)
    for f in out.rglob("*.html"):
        assert (tmp_path / f.relative_to(out)).read_text() == f.read_text(), f


def test_chart_svg(built: tuple[Path, Path]) -> None:
    data, _ = built
    report = json.loads((data / "reports/d7-301/2026-W50.json").read_text())
    svg = by_hour_svg(report, "speed")
    assert svg.lstrip().startswith("<svg")
    assert by_hour_svg(report, "speed") == svg
    assert re.search(r'width="\d+(\.\d+)?pt"', svg) is None or "viewBox" in svg
    assert by_hour_svg(report, "volume") != svg


def test_week_without_any_full_hour_says_so(built: tuple[Path, Path], tmp_path: Path) -> None:
    data, _ = built
    copy = tmp_path / "data"
    import shutil

    shutil.copytree(data, copy)
    path = copy / "reports/d7-301/2026-W50.json"
    r = json.loads(path.read_text())
    for h in r["byHour"]:
        h["speed"]["value"] = h["volume"]["value"] = None
    r["busiestHour"] = r["slowestHour"] = None
    path.write_text(json.dumps(r))
    render_site(copy, tmp_path / "out")
    html = page(tmp_path / "out", "d7-301", "2026-W50")
    assert "<svg" not in html
    assert "No single hour had 3 windows yet" in html
    assert "还没有哪个小时攒够 3 个时段" in html


def test_speeding_line_does_not_repeat_the_share(built: tuple[Path, Path]) -> None:
    _, out = built
    html = page(out, "d7-301", "2026-W50")
    assert "of 26 vehicles" not in html
    assert "vehicles counted" in html


def test_refuses_to_replace_a_folder_it_did_not_write(built: tuple[Path, Path], tmp_path: Path) -> None:
    data, _ = built
    precious = tmp_path / "precious"
    precious.mkdir()
    (precious / "notes.txt").write_text("keep me")
    with pytest.raises(SystemExit):
        render_site(data, precious)
    assert (precious / "notes.txt").read_text() == "keep me"
    render_site(data, tmp_path / "fresh")  # a new folder is fine
    render_site(data, tmp_path / "fresh")  # and so is one it wrote before


def test_speeding_with_too_few_windows_says_not_enough(built: tuple[Path, Path], tmp_path: Path) -> None:
    import shutil

    data, _ = built
    copy = tmp_path / "data"
    shutil.copytree(data, copy)
    path = copy / "reports/d7-301/2026-W50.json"
    r = json.loads(path.read_text())
    r["speeding"] = {"share": None, "vehicles": 4, "windows": 2}
    path.write_text(json.dumps(r))
    render_site(copy, tmp_path / "out")
    assert "Not enough data (2 windows)" in page(tmp_path / "out", "d7-301", "2026-W50")


def test_pages_carry_a_description_an_icon_and_a_share_preview(built: tuple[Path, Path]) -> None:
    _, out = built
    index, report = (out / "index.html").read_text(), page(out, "d7-301", "2026-W50")
    for html in (index, report):
        assert html.count('<meta name="theme-color"') == 2
        assert '<link rel="icon" href="data:image/svg+xml,' in html
        assert '<meta property="og:image" content="https://markyangl.github.io/traffic-insights/og.png">' in html
        assert '<meta name="twitter:card" content="summary_large_image">' in html
    assert '<meta name="description" content="Weekly freeway traffic reports' in index
    assert '<link rel="canonical" href="https://markyangl.github.io/traffic-insights/">' in index
    assert '<meta property="og:title" content="Traffic Insights · weekly freeway traffic reports">' in index
    # a report describes itself, and points at its own address
    assert (
        '<meta name="description" content="Weekly traffic report for I-105 at Sepulveda Blvd, 2026-12-07 to' in report
    )
    assert '<link rel="canonical" href="https://markyangl.github.io/traffic-insights/d7-301/2026-W50/">' in report
    assert '<meta property="og:title" content="I-105 at Sepulveda Blvd · 2026-W50 · Traffic Insights">' in report
    # the picture the preview points at is published with the site
    assert (out / "og.png").read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


def test_the_few_data_badge_stays_on_one_line(built: tuple[Path, Path]) -> None:
    _, out = built
    rule = re.search(r"\.badge \{[^}]*\}", (out / "index.html").read_text())
    assert rule and "white-space: nowrap" in rule.group(0)
