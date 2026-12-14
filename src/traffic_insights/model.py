"""Traffic Watch records, parsed, and the rules for which ones count.

The rules match Traffic Watch (web/src/data.ts and collector/src/records.ts) so the two never disagree.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

UNTRUSTED = ("few-vehicles", "implausible")


@dataclass(frozen=True)
class Record:
    t: datetime
    cam: str
    status: str
    reason: str | None
    seconds: float
    tracks: int
    vehicles: int
    p10: float | None
    p50: float | None
    p90: float | None
    speeding: int
    flags: tuple[str, ...]
    posted_mph: float | None = None
    detector: str = "classic"
    calibration: str = "registry"
    raw: Mapping[str, Any] = field(default_factory=dict, compare=False, repr=False)


def parse_records(raw: list[dict[str, Any]]) -> list[Record]:
    out = []
    for r in raw:
        speeds = r.get("speedMph") or {}
        out.append(
            Record(
                t=datetime.fromisoformat(r["t"].replace("Z", "+00:00")),
                cam=r["cam"],
                status=r["status"],
                reason=r.get("reason"),
                seconds=float(r.get("seconds") or 0),
                tracks=int(r.get("tracks") or 0),
                vehicles=int(r.get("vehicles") or 0),
                p10=speeds.get("p10"),
                p50=speeds.get("p50"),
                p90=speeds.get("p90"),
                speeding=int(r.get("speeding") or 0),
                flags=tuple(r.get("flags") or ()),
                posted_mph=r.get("postedMph"),
                # records written before these fields existed were all classic and registry
                detector=r.get("detector") or "classic",
                calibration=r.get("calibration") or "registry",
                raw=r,
            )
        )
    return out


def measured(r: Record) -> bool:
    return r.status == "ok"


def trusted(r: Record) -> bool:
    """Measured, with speeds that may enter medians."""
    return measured(r) and r.p50 is not None and not any(f in UNTRUSTED for f in r.flags)


def vph(r: Record) -> float | None:
    """Vehicles per hour of one window, estimated from tracks like Traffic Watch does."""
    if not measured(r) or r.seconds <= 0:
        return None
    return r.tracks * 3600 / r.seconds
