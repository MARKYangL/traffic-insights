"""Command line: build reports, render the site."""

import argparse
import logging
import sys
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from .fetch import DirSource, FetchError, HttpSource, Source, load_cameras, load_summary, load_week
from .model import Record
from .stats import build_report
from .store import read_report, write_index, write_report
from .weeks import Week, last_complete_week, week_of_date

PUBLISHED = "https://markyangl.github.io/"


def week_arg(label: str) -> Week:
    try:
        return Week.parse(label)
    except ValueError as e:
        raise argparse.ArgumentTypeError(str(e)) from e


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="traffic_insights", description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build", help="compute weekly reports")
    b.add_argument("--data", type=Path, required=True, help="folder that holds reports/")
    which = b.add_mutually_exclusive_group(required=True)
    which.add_argument("--week", type=week_arg, help="one week, like 2026-W50")
    which.add_argument("--last", action="store_true", help="the last complete week and the two before it")
    which.add_argument("--backfill", action="store_true", help="every complete week the data covers")
    b.add_argument("--source-dir", type=Path, help="read a local copy of the published sites instead of the web")
    b.add_argument("--now", help=argparse.SUPPRESS)  # fixed clock for tests
    s = sub.add_parser("site", help="render the web pages from stored reports")
    s.add_argument("--data", type=Path, required=True)
    s.add_argument("--out", type=Path, required=True)
    return p


def weeks_to_build(args: argparse.Namespace, summary: dict[str, Any], now: datetime) -> list[Week]:
    last = last_complete_week(now)
    if args.week:
        return [args.week]
    if args.last:
        # the two weeks before as well: records that arrive late still reach their week's report
        # (an unchanged week is left alone, so this costs only the downloads)
        return [last.previous().previous(), last.previous(), last]
    days = sorted(summary.get("days") or [])
    if not days:
        return []
    w, out = week_of_date(date.fromisoformat(days[0])), []
    while w <= last:
        out.append(w)
        w = w.next()
    return out


def build(args: argparse.Namespace) -> int:
    now = datetime.fromisoformat(args.now.replace("Z", "+00:00")) if args.now else datetime.now(UTC)
    src: Source = DirSource(args.source_dir, PUBLISHED) if args.source_dir else HttpSource()
    try:
        summary = load_summary(src)
        cameras = load_cameras(src)
        weeks = weeks_to_build(args, summary, now)
        # fetch everything first, so a failed fetch writes nothing
        records: dict[tuple[str, Week], list[Record]] = {
            (cam, w): load_week(src, summary, cam, w) for cam in sorted(summary.get("cams") or {}) for w in weeks
        }
    except FetchError as e:
        print(f"fetch failed, nothing written: {e}", file=sys.stderr)
        return 1
    source = {"engineVersion": summary.get("engineVersion"), "summaryUpdated": summary.get("updated")}
    built: dict[tuple[str, Week], dict[str, Any]] = {}
    for (cam, w), recs in records.items():  # weeks oldest first per camera, so the previous one exists
        if not recs:
            print(f"{cam} {w.label}: no records")
            continue
        prev = built.get((cam, w.previous())) or read_report(args.data, cam, w.previous())
        report = build_report(recs, cameras.get(cam, {}), w, prev, source, now)
        changed = write_report(args.data, report)
        built[(cam, w)] = read_report(args.data, cam, w) or report
        print(f"{cam} {w.label}: {'written' if changed else 'unchanged'}")
    write_index(args.data)
    return 0


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")
    args = parser().parse_args(argv)
    if args.command == "build":
        return build(args)
    from .site import render_site

    render_site(args.data, args.out)
    return 0
