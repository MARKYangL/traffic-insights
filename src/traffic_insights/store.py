"""Reports on disk: reports/<camera>/<week>.json plus reports/index.json."""

import json
from pathlib import Path
from typing import Any

from .weeks import Week


def report_path(root: Path, cam: str, w: Week) -> Path:
    return root / "reports" / cam / f"{w.label}.json"


def dump(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")


def read_report(root: Path, cam: str, w: Week) -> dict[str, Any] | None:
    path = report_path(root, cam, w)
    if not path.exists():
        return None
    report: dict[str, Any] = json.loads(path.read_text())
    return report


def write_report(root: Path, report: dict[str, Any]) -> bool:
    """Writes the report unless the stored one was built from the same records; True when written."""
    cam, w = report["camera"]["id"], Week.parse(report["week"])
    old = read_report(root, cam, w)
    if old is not None and old.get("inputHash") == report["inputHash"]:
        return False
    dump(report_path(root, cam, w), report)
    return True


def write_index(root: Path) -> list[dict[str, Any]]:
    entries = []
    for path in (root / "reports").glob("*/*.json"):
        r = json.loads(path.read_text())
        entries.append(
            {
                "camera": r["camera"]["id"],
                "name": r["camera"]["name"],
                "week": r["week"],
                "from": r["from"],
                "to": r["to"],
                "typical": r["typical"]["value"],
                "availability": r["coverage"]["availability"],
                "thin": r["thin"],
                "path": path.relative_to(root).as_posix(),
            }
        )
    entries.sort(key=lambda e: e["camera"])
    entries.sort(key=lambda e: e["week"], reverse=True)
    dump(root / "reports" / "index.json", entries)
    return entries
