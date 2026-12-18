# Traffic Insights

English | [简体中文](README.zh-CN.md)

Weekly freeway traffic reports, computed in Python from the measurements [Traffic Watch](https://github.com/MARKYangL/traffic-watch) publishes every hour.

Live: https://markyangl.github.io/traffic-insights/

## What a weekly report contains

One report per camera and week (Monday to Sunday, Pacific time):

- **Coverage.** Hourly windows on record and measured, and why the others were not (stream offline, camera moved, calibrating, analysis failed). Also how many windows each detector and calibration produced.
- **Typical speed and volume.** Median of the windows' median speeds, and median vehicles per hour.
- **Weekdays against the weekend.** With a note when most windows on one side were calibrated automatically (the camera may have pointed elsewhere).
- **By hour of day.** Speed and volume charts, and the busiest and slowest hour.
- **Week over week.** Change in speed and volume against the previous report, unless the measuring method changed between the two weeks.
- **Speeding.** Share of vehicles over the camera's threshold.
- **Slowest windows.** The three windows with the lowest median speed.

**Not enough data is said, not hidden.** A figure is shown only when at least 3 windows support it; otherwise the page says "Not enough data (n windows)". A week with fewer than 20 measured windows is marked at the top.

Each report is published twice: as JSON (`reports/<camera>/<week>.json`, listed in `reports/index.json`) and as a page in English and Chinese.

## How it runs

- A GitHub Actions job runs every Monday at 10:23 UTC, after the Pacific Sunday has ended. It reads Traffic Watch's published data, builds the reports of the last three complete weeks (so records that arrive late still reach their week), commits them to the `data` branch (its history is the archive) and deploys the site to GitHub Pages.
- A report is rewritten only when that week's records change: each report stores a SHA-256 of its input records.
- If any download fails, the run writes nothing.
- The rules for which windows count match Traffic Watch exactly: a window is measured when its status is `ok`, its speeds are left out when flagged `few-vehicles` or `implausible`, and vehicles per hour are estimated from tracks.

Cost: nothing. GitHub Actions and GitHub Pages on a public repository.

## Run locally

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
pytest                      # tests
ruff check . && mypy        # lint and types
python -m traffic_insights build --data out --backfill     # every complete week, from the live data
python -m traffic_insights site --data out --out _site     # the web pages
```

`build` also takes `--last` (the last complete week and the two before it) or `--week 2026-W50`, and `--source-dir` to read a local copy of the published files (the tests use `tests/fixtures/site`).

## Layout

| Path | What it is |
| --- | --- |
| `src/traffic_insights/model.py` | Traffic Watch records and the rules for which ones count |
| `src/traffic_insights/weeks.py` | ISO weeks in Pacific time |
| `src/traffic_insights/fetch.py` | Reading Traffic Watch data and the Lens camera list |
| `src/traffic_insights/stats.py` | The weekly report (pandas) |
| `src/traffic_insights/store.py` | Reports on disk and the index |
| `src/traffic_insights/charts.py` | Charts by hour of day (matplotlib, SVG) |
| `src/traffic_insights/site.py`, `templates/`, `static/` | The bilingual pages (Jinja2), each with a description, a canonical address and a share preview; `static/og.png` is the preview's picture |
| `src/traffic_insights/cli.py` | `build` and `site` commands |
| `tests/` | pytest, with a small copy of the published files in `tests/fixtures/site` |
| `.github/workflows/` | `ci` (lint, types, tests) and `weekly` (build and deploy) |

## Data

Measurements come from public Caltrans cameras, analysed by [Lens](https://github.com/MARKYangL/lens) and published by Traffic Watch. Only numbers are used: no video, no images, no plates.

## License

MIT
