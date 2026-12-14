# Traffic Insights: design

A weekly report on freeway traffic, computed in Python from the data Traffic Watch already publishes.

## Why

The owner's résumé lists Java, Python and TypeScript as core languages, but every public project so far is TypeScript. This project gives Python a project of its own that a recruiter can open: its own repository (so GitHub shows Python on it), its own live page, and one résumé line. A later, separately designed project does the same for Java and may read this project's output.

So the project has to read as solid, ordinary Python data engineering: a tested package, a scheduled job, honest statistics, a readable report. It is a portfolio piece, but everything it shows must be real.

## Goals

- Every Monday, compute a report for the last complete week (Monday to Sunday, Pacific time) for each camera Traffic Watch covers, and publish it.
- Publish each report twice: as JSON (for machines, and for the Java project later) and as a bilingual web page (English and Chinese) on GitHub Pages.
- Keep every past report; an index lists them, newest first.
- Say plainly when a week has too little data to support a statement, instead of stating it.
- Zero cost: GitHub Actions and GitHub Pages on a public repository.

## Non-goals

- Changing Traffic Watch's collector or its data format.
- Real-time or hourly updates. Weekly only.
- Forecasting, machine learning or "AI" features. Descriptive statistics only.
- A second dashboard that repeats what Traffic Watch already shows (hourly charts, heatmap).

## Anti-goals (it would be a failure even if it ran)

- A report that states a trend or a comparison the data cannot support (for example "weekends are faster" from one Saturday window).
- Any image, video, plate or personal data. Numbers only, as in Traffic Watch.
- Buzzword padding: no "anomaly detection" or "insights engine" wording for what is a median and a count.

## Input

Traffic Watch publishes, at `https://markyangl.github.io/traffic-watch/data/`:

- `summary.json`: `{ engineVersion, updated, days: ["YYYY-MM-DD", ...], cams: { <id>: { latest, ... } } }`. `days` lists the day files that exist.
- `days/YYYY-MM-DD.json`: an array of records for that **UTC** day. One record per collection window:
  `{ t (ISO UTC), cam, postedMph, thresholdMph, status: "ok" | "skipped", reason: null | "stream" | "moved" | "error" | "calibrating", seconds, tracks, vehicles, speedMph: { p10, p50, p90, mean } | null, speeding, towards, away, flags: string[], detector, calibration }`.

Camera names and routes come from Lens: `https://markyangl.github.io/lens/cameras.json` (`{ cameras: [{ id, name, route, direction, postedMph, place?, ... }] }`). If it cannot be read, the report uses the bare camera id.

Rules carried over from Traffic Watch so the two never disagree (see `web/src/data.ts` and `collector/src/records.ts` in traffic-watch):

- A window counts as measured when `status == "ok"`.
- Its speeds are trusted unless `flags` contains `few-vehicles` or `implausible`. Untrusted windows still count for volume and availability, never for speeds.
- Vehicles per hour of a window = `tracks * 3600 / seconds` (tracks, not vehicles: this is how Traffic Watch estimates volume).
- Speeding share = `speeding / vehicles`.
- Local time is `America/Los_Angeles`. A local day spans two UTC day files.

**Measuring method (builder's call, recorded here).** Records carry `detector` (`classic` or `nn`; records without the field are classic) and `calibration` (`registry` or `auto`). Statistics pool all trusted windows, as Traffic Watch does, so the two never disagree. The report also states, for the week, how many measured windows used each detector and each calibration. Two guards keep comparisons honest:

- Week over week is reported only when both weeks' trusted windows were all measured with the same detector; otherwise it says "measuring method changed" instead of a number.
- Weekday versus weekend carries a note when more than half of the windows on either side used `auto` calibration (the camera was likely on a different view).

## What a weekly report contains (per camera)

1. **Coverage.** Windows on record, measured windows, availability (measured / on record), and the count of each skip reason.
2. **Typical speed.** Median of the trusted windows' p50 speeds for the week, with the number of windows behind it.
3. **Weekday versus weekend.** The same median for Monday to Friday and for Saturday and Sunday, each with its window count.
4. **By hour of day.** For each local hour 0 to 23: median p50 and median vehicles per hour, with window counts.
5. **Busiest and slowest hours.** The local hours with the highest median vehicles per hour and the lowest median speed, among hours that meet the sufficiency rule.
6. **Week over week.** Change in typical speed and in median vehicles per hour against the previous week's report, when both weeks meet the sufficiency rule.
7. **Speeding.** Share of vehicles over the camera's threshold across measured windows.
8. **Slowest windows.** The three trusted windows with the lowest p50 that week, with their local time. (A factual list, not called anomalies.)

**Sufficiency rule.** A median, a comparison or a ranking is reported only when each group behind it has at least 3 windows; otherwise the report shows "not enough data" for it, with the count. This is the same threshold Traffic Ask uses. The week as a whole is marked "thin" when fewer than 20 windows were measured, and the page says so at the top.

## Output

- `reports/<camera>/<YYYY>-W<ww>.json`: the report above, with `schemaVersion`, `camera`, `week` (ISO week), `from`/`to` (local dates), `generatedAt`, and `source` (`engineVersion` and `summary.updated` from Traffic Watch).
- `reports/index.json`: every report, newest first, with camera, week and a one-line headline (typical speed and availability).
- A static site: an index page listing weeks, and one page per camera-week with the numbers above and two charts (speed by hour, vehicles by hour), rendered as SVG by matplotlib. Language switch EN | 中, following the visitor's device language like the other projects.

Reports are committed to a `data` branch of this repository (history is the archive). The site is built from that branch and deployed to GitHub Pages by the workflow.

## How it runs

- A GitHub Actions workflow runs every Monday at 10:23 UTC (after the Pacific Sunday has ended in both PST and PDT) and on manual dispatch.
- It computes the last complete week. Each report stores `inputHash`, a SHA-256 of that camera's records for the week (sorted by time, serialized canonically). If a stored report has the same `inputHash`, nothing is written; if the records changed (a late correction, for example), the report is rewritten. `source` (`engineVersion`, `summary.updated`) is kept only as information: both change with every hourly run, so they cannot tell whether a week changed. (Builder's call, recorded here.)
- Week over week compares against the stored previous report, so a past page never shifts unless its own records change.
- On the first run, and whenever asked (`--backfill`), it computes every complete week the data covers.
- A failed fetch fails the run loudly; it never publishes a partial week as if complete.

## Tech choices (builder's call unless noted)

- Python 3.12, standard `src/` package layout, `pyproject.toml`.
- pandas for the tables, matplotlib for the charts, Jinja2 for the pages, `zoneinfo` for time. Owner's call: these libraries, because they are what Python data roles expect to see.
- pytest, with fixture day files covering: a week that crosses the DST change, a week with only skipped windows, untrusted flags, a camera missing from Lens, and the sufficiency thresholds. Ruff for lint, mypy for types. CI runs all of them on every push.
- A command line entry point, for example `python -m traffic_insights build --week 2026-W50` and `--backfill`.
- Actions pinned by commit SHA, as in the other repositories.

## Connections to the other projects

- Traffic Watch's dashboard gets a "Weekly report ↗" link to this site (both READMEs and both i18n strings updated, per the owner's rules).
- The personal site and the résumé get one line about it after it is live.
- The Java project, designed later, may serve `reports/index.json` and the report files through its API.

## Repository conventions (owner's rules)

- README.md (English) and README.zh-CN.md (Chinese), each linking the other at the top; any change to what a README says updates both in the same commit.
- Code comments, design docs and commit messages in English.
- Commits authored by the owner, with no AI mention or trailers anywhere.
- No personal details (email, phone, city) anywhere.
- MIT license, like the other projects.

## Left to the builder

Module boundaries, chart styling (match Traffic Watch's look: system fonts, the same blue), exact JSON field names beyond those listed, page layout, and how fixtures are generated.
