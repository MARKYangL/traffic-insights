# Traffic Insights Implementation Plan

**Goal:** A Python package and weekly GitHub Actions job that turns Traffic Watch's public records into per-camera weekly reports (JSON plus a bilingual web page) on GitHub Pages.

**Architecture:** Pure functions over parsed records (`model`, `weeks`, `stats`) produce a report dict; `fetch` reads Traffic Watch over HTTP (or a local folder in tests); `store` writes reports idempotently by `inputHash`; `charts` and `site` render pages from stored reports only. A CLI ties them together, and two workflows run CI and the weekly build.

**Tech Stack:** Python 3.12 (also runs on 3.13), pandas (records as a DataFrame for grouping and medians), matplotlib (SVG), Jinja2, pytest, ruff, mypy, GitHub Actions, GitHub Pages.

**Spec:** `docs/superpowers/specs/2026-12-14-traffic-insights-design.md`

## Global Constraints

- Time zone `America/Los_Angeles`; a week is ISO week, Monday to Sunday, in local dates.
- Measured window: `status == "ok"`. Trusted speeds: `flags` contains neither `few-vehicles` nor `implausible`.
- Vehicles per hour of a window: `tracks * 3600 / seconds`. Speeding share: `sum(speeding) / sum(vehicles)` over measured windows.
- Sufficiency: any statistic needs at least 3 windows behind it (`MIN_WINDOWS = 3`); a week is thin when fewer than 20 windows were measured (`THIN_MEASURED = 20`).
- Records without `detector` count as `classic`; without `calibration` as `registry`.
- Input: `https://markyangl.github.io/traffic-watch/data/` (`summary.json`, `days/YYYY-MM-DD.json`, UTC days); cameras from `https://markyangl.github.io/lens/cameras.json`.
- Numbers only: no images, video, plates or personal details anywhere.
- README.md and README.zh-CN.md link each other at the top and change together; comments, docs and commits in English; commits authored by `MARKYangL <90874019+MARKYangL@users.noreply.github.com>` with no trailers and no AI mention.
- Actions pinned by SHA: checkout `fbc6f3992d24b796d5a048ff273f7fcc4a7b6c09` (v5), setup-python `ece7cb06caefa5fff74198d8649806c4678c61a1` (v6.3.0), upload-pages-artifact `7b1f4a764d45c48632c6b24a0339c27f5614fb0b` (v4), deploy-pages `d6db90164ac5ed86f2b6aed7e0febac5b3c0c03e` (v4).

## Review Focus

1. Weeks next to a DST change (spring forward Sun 2026-03-08, end of W10; fall back Sun 2026-11-01, end of W44): records near local midnight land in the right week. Test in Task 2.
2. A camera with records in the summary's days but none in the requested week: no report file, no crash. Test in Task 5.
3. Lens camera list unreachable or missing the camera: report uses the bare id. Test in Task 3.
4. A window with `seconds == 0` and `status == "ok"` (should not happen, but would divide by zero): skipped for volume. Test in Task 4.
5. The previous week's report missing, thin, or measured with another detector: week over week says so instead of a number. Test in Task 4.

---

### Task 1: Project skeleton and CI

**Files:**
- Create: `pyproject.toml`, `src/traffic_insights/__init__.py`, `tests/test_smoke.py`, `.gitignore`, `.github/workflows/ci.yml`, `LICENSE` (MIT, "Yang Li"), `README.md`, `README.zh-CN.md`

- [ ] **Step 1:** `pyproject.toml`: project `traffic-insights`, `requires-python = ">=3.12"`, dependencies `pandas>=2.2`, `matplotlib>=3.8`, `jinja2>=3.1`; optional `dev = ["pytest>=8", "ruff>=0.6", "mypy>=1.11", "pandas-stubs"]`; package data includes `templates/*`; ruff line length 120; mypy `strict = true` on `src`.
- [ ] **Step 2:** `tests/test_smoke.py`: `def test_version(): assert traffic_insights.__version__ == "0.1.0"`. Run `pip install -e ".[dev]" && pytest -q` → FAIL, then add `__version__ = "0.1.0"` → PASS.
- [ ] **Step 3:** `ci.yml`: on push and pull_request; ubuntu-latest; checkout, setup-python 3.12 with pip cache, `pip install -e ".[dev]"`, `ruff check .`, `ruff format --check .`, `mypy src`, `pytest -q`.
- [ ] **Step 4:** READMEs: short stub (title, one-line description, language link, "Status: in progress"); final text comes in Task 8.
- [ ] **Step 5:** Commit "Skeleton: package, CI, license".

### Task 2: Records and weeks

**Files:** Create `src/traffic_insights/model.py`, `src/traffic_insights/weeks.py`, `tests/test_model.py`, `tests/test_weeks.py`

**Interfaces (produces):**
- `model.Record` frozen dataclass: `t: datetime` (aware UTC), `cam: str`, `status: str`, `reason: str | None`, `seconds: float`, `tracks: int`, `vehicles: int`, `p10/p50/p90: float | None`, `speeding: int`, `flags: tuple[str, ...]`, `detector: str` (default `"classic"`), `calibration: str` (default `"registry"`), `raw: Mapping[str, Any]` (the original dict, for hashing).
- `model.parse_records(raw: list[dict[str, Any]]) -> list[Record]`; `model.measured(r) -> bool`; `model.trusted(r) -> bool` (measured and no untrusted flag and p50 not None); `model.vph(r) -> float | None` (None when not measured or `seconds <= 0`).
- `weeks.TZ = ZoneInfo("America/Los_Angeles")`; `weeks.Week` frozen dataclass `year: int, week: int` with `label` → `"2026-W50"`, `monday: date`, `sunday: date`, `previous() -> Week`, `parse(label) -> Week`; `weeks.week_of(t: datetime) -> Week` (local date's ISO week); `weeks.last_complete_week(now: datetime) -> Week`; `weeks.utc_day_keys(w: Week) -> list[str]` (UTC dates from `monday - 1` to `sunday + 1`, ISO strings); `weeks.local_label(t) -> str` → `"Mon 08:12"`; `weeks.local_hour(t) -> int`; `weeks.is_weekend(t) -> bool`.

- [ ] **Step 1: tests** —
  - `parse_records` on a dict without `detector`/`calibration` gives `"classic"`/`"registry"`; `speedMph: null` gives `p50 is None`.
  - `trusted` false for flags `("few-vehicles",)` and `("implausible",)`, true for `()`.
  - `vph` of `tracks=90, seconds=180` is `1800.0`; `seconds=0` is `None`.
  - `week_of(datetime(2026,12,14,7,59,tzinfo=UTC))` is 2026-W50 (Sunday 23:59 PST); `...14,8,0` is 2026-W51.
  - DST: `week_of(datetime(2026,3,9,6,59,tzinfo=UTC))` (Sunday Mar 8 23:59 PDT) is 2026-W10; `...9,7,0` is W11. `week_of(datetime(2026,11,2,7,59,tzinfo=UTC))` (Sunday Nov 1 23:59 PST) is 2026-W44; `...2,8,0` is W45.
  - `last_complete_week(datetime(2026,12,14,10,23,tzinfo=UTC))` is 2026-W50; `Week.parse("2026-W50").monday == date(2026,12,7)`; `Week(2026,1).previous() == Week(2025,52)`.
  - `utc_day_keys(Week(2026,50))` starts `"2026-12-06"`, ends `"2026-12-14"`, length 9.
- [ ] **Step 2:** run → FAIL. **Step 3:** implement with `zoneinfo` and `date.isocalendar()`. **Step 4:** run → PASS.
- [ ] **Step 5:** Commit "Records and weeks".

### Task 3: Fetching

**Files:** Create `src/traffic_insights/fetch.py`, `tests/test_fetch.py`, `tests/fixtures/site/` (a small copy of Traffic Watch's layout: `data/summary.json`, `data/days/*.json`, and `lens/cameras.json`).

**Interfaces (produces):**
- `Source` protocol: `get_json(url: str) -> Any`, raising `FetchError` on HTTP or parse failure. `HttpSource()` (urllib, 30 s timeout, `User-Agent: traffic-insights`), `DirSource(root: Path, prefix: str)` mapping URLs under `prefix` to files (missing file → `FetchError`).
- `DATA = "https://markyangl.github.io/traffic-watch/data/"`, `CAMERAS = "https://markyangl.github.io/lens/cameras.json"`.
- `load_summary(src) -> dict[str, Any]`; `load_week(src, summary, cam: str, w: Week) -> list[Record]` (reads only `utc_day_keys(w)` that appear in `summary["days"]`, keeps the camera's records whose `week_of(t) == w`, sorted by `t`); `load_cameras(src) -> dict[str, dict[str, Any]]` returning `{}` on `FetchError` (logs a warning).

- [ ] **Step 1: tests** — `load_week` for a fixture week returns only that camera's records inside the week and none from the neighbouring Sunday/Monday spill days; a day key missing from `summary.days` is not requested (DirSource with that file absent does not raise); `load_cameras` on a DirSource without the file returns `{}`; a malformed JSON day file raises `FetchError`.
- [ ] **Step 2–4:** FAIL → implement → PASS.
- [ ] **Step 5:** Commit "Fetch Traffic Watch records and Lens cameras".

### Task 4: The report

**Files:** Create `src/traffic_insights/stats.py`, `tests/test_stats.py`, `tests/factory.py` (a `rec(**overrides) -> Record` helper with sensible defaults).

**Interfaces:**
- Consumes: `Record`, `measured`, `trusted`, `vph`, `Week`, `local_hour`, `is_weekend`, `local_label`.
- Produces: `MIN_WINDOWS = 3`, `THIN_MEASURED = 20`, `SCHEMA_VERSION = 1`; `input_hash(records) -> str` (SHA-256 hex of `json.dumps([r.raw for r in sorted records], sort_keys=True, separators=(",", ":"))`); `build_report(records, camera: dict[str, Any], w: Week, previous: dict[str, Any] | None, source: dict[str, Any], now: datetime) -> dict[str, Any]`.

Report shape (all keys always present; `Stat` is `{"value": number | null, "windows": int}` with `value` null when `windows < 3`; speeds rounded to 0.1, vph to integers, shares to 0.001):

```
schemaVersion, week ("2026-W50"), from, to (local ISO dates), generatedAt (ISO UTC), inputHash,
source {engineVersion, summaryUpdated},
camera {id, name, route, direction, postedMph}   (name/route/direction null and postedMph from records when Lens lacks it)
thin (bool),
coverage {windows, measured, availability, skips {stream, moved, error, calibrating}, detectors {nn, classic}, calibrations {registry, auto}},
typical Stat            (median p50 of trusted windows)
volume Stat             (median vph of measured windows with seconds > 0)
weekdayWeekend {weekday Stat, weekend Stat, note: "auto-calibration" | null}
byHour [24 × {hour, speed Stat, volume Stat}]
busiestHour {hour, volume} | null      (max volume among hours with volume.value not null)
slowestHour {hour, speed} | null       (min speed among hours with speed.value not null)
weekOverWeek {status: "ok" | "no-previous" | "not-enough-data" | "method-changed", speedChange, volumeChange}
speeding {share | null, vehicles}
slowestWindows [≤3 × {t, local, p50}]   (trusted windows, lowest p50 first)
detectorsTrusted [sorted distinct detectors of trusted windows]
```

Rules not determined by the shape: `availability = measured / windows` (null when no windows); weekday/weekend note when more than half of either side's trusted windows are `auto`; week over week is `no-previous` without a previous report, `not-enough-data` when either `typical.value` is null, `method-changed` when `detectorsTrusted` differ or either has more than one detector, else `ok` with `speedChange = typical − previous typical` and `volumeChange` likewise (null when either volume is null). Build one pandas DataFrame from the records (columns: local hour, weekend, measured, trusted, p50, vph, detector, calibration, speeding, vehicles) and take medians with pandas; convert results to plain `float`/`int` before they go into the dict so the JSON has no numpy types.

- [ ] **Step 1: tests** —
  - Ten trusted windows with p50 50..59 → `typical == {"value": 54.5, "windows": 10}`; two windows → `{"value": None, "windows": 2}`.
  - An untrusted window counts in `coverage.measured` and in `volume` but not in `typical`; a `seconds=0` ok window is skipped by `volume`.
  - Skips: two `"moved"`, one `"stream"` → `coverage.skips == {"stream":1,"moved":2,"error":0,"calibrating":0}`; `availability` 0.7 for 7 of 10.
  - `thin` true at 19 measured, false at 20.
  - Hour 8 with 3 windows has a speed value, hour 9 with 2 has null; `busiestHour` ignores hour 9 even with higher counts.
  - Weekend with 2 of 3 trusted windows `auto` → `note == "auto-calibration"`.
  - Week over week: previous None → `no-previous`; previous `detectorsTrusted == ["classic"]` and current `["nn"]` → `method-changed`, changes null; both `["nn"]`, typical 58.0 vs 60.0 → `ok`, `speedChange == -2.0`.
  - `slowestWindows` returns the three lowest p50 with `local` like `"Tue 08:12"`.
  - `input_hash` is the same for the same records in a different order, and changes when one `vehicles` changes.
- [ ] **Step 2–4:** FAIL → implement → PASS.
- [ ] **Step 5:** Commit "Weekly report statistics".

### Task 5: Storage and the build command

**Files:** Create `src/traffic_insights/store.py`, `src/traffic_insights/cli.py`, `src/traffic_insights/__main__.py`, `tests/test_store.py`, `tests/test_cli.py`

**Interfaces:**
- `store.report_path(root: Path, cam: str, w: Week) -> Path` → `root/reports/<cam>/<label>.json`; `store.read_report(root, cam, w) -> dict | None`; `store.write_report(root, report) -> bool` (False and file untouched when the stored `inputHash` equals the new one; JSON written with `indent=1`, trailing newline); `store.write_index(root) -> list[dict]` (scans all reports, writes `root/reports/index.json` newest week first, then camera id; entry: `camera, name, week, from, to, typical, availability, thin, path` relative to `root`).
- CLI: `python -m traffic_insights build --data DIR (--week LABEL | --last | --backfill) [--source-dir DIR]` and `python -m traffic_insights site --data DIR --out DIR`. `build` loads the summary once, iterates cameras in `summary["cams"]`, and for each week (backfill: every week from `week_of` the earliest day through `last_complete_week(now)`, oldest first so `previous` exists) builds and writes the report when the camera has records that week; then writes the index; prints one line per camera-week (`written`, `unchanged`, `no records`). Exit 1 on `FetchError`, writing nothing for that run (fetch everything for a camera-week before writing).

- [ ] **Step 1: tests** — writing the same records twice returns `True` then `False` and keeps the first `generatedAt`; changed records return `True`; `build --backfill` over the fixture site writes the expected files and an index whose first entry is the newest week; a camera with no records in a week produces no file and prints `no records`; a missing day file listed in `summary.days` makes `build` exit 1 with no report files written.
- [ ] **Step 2–4:** FAIL → implement → PASS.
- [ ] **Step 5:** Commit "Store reports idempotently; build command".

### Task 6: Charts and the site

**Files:** Create `src/traffic_insights/charts.py`, `src/traffic_insights/site.py`, `src/traffic_insights/templates/base.html`, `index.html`, `report.html`, `src/traffic_insights/templates/i18n.json`, `tests/test_site.py`

**Interfaces:**
- `charts.by_hour_svg(report, kind: Literal["speed", "volume"]) -> str`: matplotlib Agg, SVG string, 640×240, bars for hours with values, hours with too little data drawn as gaps, posted limit as a dashed line on the speed chart, system font stack, accent `#0066CC`, no title (the page has one), `svg.hashsalt` fixed so output is deterministic.
- `site.render_site(data: Path, out: Path) -> None`: `out/index.html` (weeks newest first, per camera: typical speed, availability, "thin" badge), `out/<cam>/<label>/index.html` (all report sections, two inline SVG charts), copies `reports/` to `out/reports/` so the JSON is public, `out/.nojekyll`.
- Language: every visible string comes from `i18n.json` (`en`, `zh`); pages carry both and a small script picks `?lang=`, then saved choice, then device language (Chinese for `zh*`), with an `EN | 中` switch. Null statistics render as "Not enough data (n windows)" / "数据不足（n 个时段）"; `weekOverWeek.status` and `note` have their own sentences.

- [ ] **Step 1: tests** — render over the Task 5 backfill output: index lists every report; a report page contains both chart `<svg` elements and the typical speed text; a thin report page contains the thin notice key; a null stat renders the not-enough-data key with its window count; every `data-i18n` key used in templates exists in both languages of `i18n.json`; rendering twice gives byte-identical files.
- [ ] **Step 2–4:** FAIL → implement → PASS. Then render the fixture site locally and look at both languages in a browser at 390 px and 1280 px.
- [ ] **Step 5:** Commit "Charts and bilingual site".

### Task 7: Weekly workflow

**Files:** Create `.github/workflows/weekly.yml` (checked with `actionlint` when available).

- [ ] **Step 1:** `weekly.yml`: `schedule: cron "23 10 * * 1"` and `workflow_dispatch` with input `backfill` (boolean); `permissions: contents: write, pages: write, id-token: write`; `concurrency: weekly`. Steps: checkout main; checkout branch `data` into `data/` if it exists, else create an orphan `data` worktree; setup-python 3.12; `pip install .`; run `python -m traffic_insights build --data data --backfill` when the input is true or `data/reports/index.json` is missing, else `--last`; commit `data/` as MARKYangL with message `reports: <UTC date>` only when it changed (`git diff --cached --quiet && { echo "nothing new"; exit 0; }` pattern) and push; `python -m traffic_insights site --data data --out _site`; upload-pages-artifact `_site`; deploy job with deploy-pages.
- [ ] **Step 2:** Push, then the owner enables Pages (Settings → Pages → Source: GitHub Actions). Dispatch with `backfill: true`; check the run succeeds, the `data` branch has reports, and the page loads.
- [ ] **Step 3:** Commit "Weekly workflow".

### Task 8: Documentation and links from the other projects

**Files:** Modify `README.md`, `README.zh-CN.md` (this repo); in traffic-watch: the dashboard footer link "Weekly report ↗" / "每周报告 ↗" (`web/src/App.tsx` or the footer component, `web/src/i18n.ts`) and both READMEs; in personal-site: the Traffic Watch card gets a third point (en/zh) and the terminal `projects` list gets the entry; résumé template gets one Projects line, and `resume.pdf` is rebuilt.

- [ ] **Step 1:** This repo's READMEs: what it is, live link, what a report contains, the sufficiency rule, how it runs, run locally (`pip install -e ".[dev]"`, `pytest`, `python -m traffic_insights build --data out --backfill`, `python -m traffic_insights site --data out --out _site`), layout table, data source credit (Caltrans via Traffic Watch).
- [ ] **Step 2:** traffic-watch link with its tests and both READMEs; run its test suite.
- [ ] **Step 3:** personal-site and résumé lines; check the page in both languages; résumé stays one page.
- [ ] **Step 4:** Commit in each repository separately.
