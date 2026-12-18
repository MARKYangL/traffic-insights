"""Web pages from stored reports: an index of weeks and one page per camera-week, in English and Chinese.

Every string is rendered in both languages (two spans with lang attributes); a small script on the page
shows one of them. So the pages need no build step for translations and read fine without scripts.
"""

import json
import shutil
from importlib import resources
from pathlib import Path
from typing import Any

from jinja2 import Environment, PackageLoader, StrictUndefined
from markupsafe import Markup, escape

from .charts import by_hour_svg

I18N: dict[str, dict[str, str]] = json.loads(
    resources.files("traffic_insights").joinpath("templates/i18n.json").read_text(encoding="utf-8")
)
LANGS = (("en", "en"), ("zh", "zh-CN"))
SITE_URL = "https://markyangl.github.io/traffic-insights/"  # where the pages are published: canonical links, previews


def t(key: str, **kw: Any) -> Markup:
    """The string in both languages; a missing key or placeholder raises, so tests catch it."""
    parts = []
    for lang, tag in LANGS:
        args = {k: (v[lang] if isinstance(v, dict) else v) for k, v in kw.items()}
        text = I18N[lang][key].format(**{k: escape(v) for k, v in args.items()})
        parts.append(f'<span lang="{tag}">{text}</span>')
    return Markup("".join(parts))


def num(v: float | int) -> str:
    return f"{v:,}"


def pct(share: float, digits: int = 0) -> str:
    return f"{share * 100:.{digits}f}%"


def signed(v: float | int | None, unit: str) -> str:
    if v is None:
        return "–"
    sign = "+" if v > 0 else "−" if v < 0 else "±"
    return f"{sign}{num(abs(v))}{unit}"


def hour(h: int) -> str:
    return f"{h:02d}:00–{(h + 1) % 24:02d}:00"


def speed(s: dict[str, Any]) -> Markup:
    return t("not_enough", n=s["windows"]) if s["value"] is None else t("mph", v=s["value"])


def volume(s: dict[str, Any]) -> Markup:
    return t("not_enough", n=s["windows"]) if s["value"] is None else t("vph", v=num(s["value"]))


def when(local: str) -> Markup:
    """'Tue 08:12' with the day name translated."""
    day, clock = local.split(" ")
    return t("d_" + day) + Markup(" " + clock)


def environment() -> Environment:
    env = Environment(
        loader=PackageLoader("traffic_insights", "templates"),
        autoescape=True,
        undefined=StrictUndefined,
        keep_trailing_newline=True,
    )
    env.globals.update(t=t, num=num, pct=pct, signed=signed, hour=hour, speed=speed, volume=volume, when=when)
    env.globals.update(site_url=SITE_URL)
    return env


def render_site(data: Path, out: Path) -> None:
    env = environment()
    index_path = data / "reports" / "index.json"
    entries: list[dict[str, Any]] = json.loads(index_path.read_text()) if index_path.exists() else []

    if out.exists() and any(out.iterdir()):
        if not (out / ".nojekyll").exists():
            raise SystemExit(f"{out} is not empty and was not written by this tool: not replacing it")
        shutil.rmtree(out)
    out.mkdir(parents=True, exist_ok=True)
    (out / ".nojekyll").write_text("")
    (out / "index.html").write_text(env.get_template("index.html").render(entries=entries, root="./"))

    for e in entries:
        r = json.loads((data / e["path"]).read_text())
        page = out / e["camera"] / e["week"] / "index.html"
        page.parent.mkdir(parents=True, exist_ok=True)
        html = env.get_template("report.html").render(
            r=r,
            name=r["camera"]["name"] or r["camera"]["id"],
            root="../../",
            json_path=e["path"],
            chart_speed=Markup(by_hour_svg(r, "speed")),
            chart_volume=Markup(by_hour_svg(r, "volume")),
        )
        page.write_text(html)

    if (data / "reports").exists():
        shutil.copytree(data / "reports", out / "reports")
    # the picture a shared link shows
    (out / "og.png").write_bytes((resources.files("traffic_insights") / "static" / "og.png").read_bytes())
