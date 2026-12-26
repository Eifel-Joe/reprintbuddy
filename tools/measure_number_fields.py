"""Measures whether the number fields of the interface show their largest value in full (p781).

A number field that is too narrow cuts the last digit off: the value is stored right, but the field
shows "50" for 500 (the digit lies behind the spin arrows). The script starts the application the way
`docs_screenshots.py` does (same made-up scenario, in-memory Bambuddy, local Chromium), visits the pages
that hold number fields at a window width of 1024 px and of 375 px, the narrow one with a mouse and with a
finger (the arrows are wider then, `pointer: coarse`), writes the largest value a field
allows into each (its `max`; a field without one gets 9999) and compares `scrollWidth` with `clientWidth`.
A field where the first is bigger cuts its text. The fields are measured twice, once at rest and once
focused (a browser shows the spin arrows then and takes room from the text).

In the rows of the settings and in the menu of the queue it also looks for controls that stick out to the right
(p780): a switch beside a long hint stood over the edge of its card.

Call (from the project folder, on Windows `.venv/Scripts/python.exe`)::

    .venv/bin/python tools/measure_number_fields.py [--json FILE]

Exit code 1 when a field cuts its text or a control sticks out. Needs the same things as `docs_screenshots.py`.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("docs_screenshots", ROOT / "tools" / "docs_screenshots.py")
shots = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = shots  # the dataclasses of the script look themselves up there
spec.loader.exec_module(shots)

WINDOWS = ((1024, False), (375, False), (375, True))  # width in px, used with a finger
FORMS = ("assembled-form", "set-form")  # need the articles, but no orders or prints
UNBOUNDED_VALUE = "9999"

MEASURE = """
(()=>{
  const out = [];
  document.querySelectorAll('details').forEach(d => d.open = true);
  const fields = document.querySelectorAll('input[type=number], input[inputmode=numeric]');
  fields.forEach(el => {
    if (el.type === 'hidden' || el.type === 'checkbox') return;
    const max = el.getAttribute('max');
    const value = max !== null && max !== '' ? max : %(unbounded)s;
    el.value = value;
    const rest = {c: el.clientWidth, s: el.scrollWidth};
    el.focus();
    const focus = {c: el.clientWidth, s: el.scrollWidth};
    el.blur();
    out.push({id: el.id || el.name || el.className, name: el.name, value, rest, focus,
              visible: !!(el.offsetWidth || el.offsetHeight)});
  });
  return out;
})()
"""

BEYOND = """
(()=>{
  const out = [];
  document.querySelectorAll('.setting-control, .menu-prints').forEach(box => {
    const row = box.closest('.setting-row') || box;
    if (!row.offsetWidth) return;
    const edge = row.getBoundingClientRect().right;
    box.querySelectorAll('input:not([type=hidden]), select, textarea, button').forEach(el => {
      const px = el.getBoundingClientRect().right - edge;
      if (el.offsetWidth && px > 0.5) out.push({id: el.id || el.name || el.className, px: Math.round(px)});
    });
  });
  return out;
})()
"""

SETTINGS = [(f"settings-{tab}", f"/settings?tab={tab}") for tab in ("general", "automation", "labels", "bambuddy", "notify", "account", "maintenance", "log")]


def pages(scn) -> list[tuple[str, str]]:
    """The pages with number fields beside the settings; needs the articles (`build_catalog`)."""
    a = scn.articles
    return [
        ("queue", "/queue"),
        ("inspection", "/inspection"),
        ("assembly", "/assembly"),
        ("reorder", "/reorder"),
        ("bookings", "/bookings"),
        ("articles-list", "/articles"),
        ("article-detail", f"/articles/{a['cable_guide']}"),
        ("assembled-detail", f"/articles/{a['hose']}"),
        ("assembled-form", f"/articles/{a['hose']}/assembled"),
        ("set-form", f"/sets/{scn.sets['Bracket kit']}/edit"),
        ("filament-settings", f"/filament/{scn.sorts['petg_black']}"),
    ]


def measure_all(lang: str, quick: bool = False) -> tuple[list[dict], list[dict]]:
    """(every number field, every control that sticks out of its row in the settings or the queue's menu).

    `quick`: only the settings and the two forms with quantity columns, without orders and prints."""
    work = Path(tempfile.mkdtemp(prefix="reprintbuddy-measure-"))
    shots.LANGUAGE["now"] = lang
    shots.CLOCK.set(shots.at(2, 8))
    server = shots.Server(work, lang)
    scn = shots.Scenario()
    shots.fill_bambuddy(server.fake, scn)
    server.start()
    browser = shots.Browser(work, lang)
    rows: list[dict] = []
    beyond: list[dict] = []
    try:
        shot = shots.Shooter(browser, server, work / "pictures", lang, {"none"})  # wants no picture
        shots.setup_flow(shot, scn)
        shots.build_catalog(server, scn)
        if not quick:
            shots.build_history(server, scn)
            shots.run_prints(server, scn)
            shots.prepare_settings(server)
            shots.CLOCK.set(shots.at(9, 11, 30))
            server.app.state.printer_board.at = shots.CLOCK()
        wanted = SETTINGS + [p for p in pages(scn) if not quick or p[0] in FORMS]
        for width, finger in WINDOWS:
            browser.viewport(width, 900, mobile=width < 768)
            browser.call("Emulation.setTouchEmulationEnabled", enabled=finger, maxTouchPoints=5)
            for name, path in wanted:
                browser.goto(server.url + path, settle=0.2)
                where = {"page": name, "width": width, "finger": finger, "lang": lang}
                rows += [f | where for f in browser.evaluate(MEASURE % {"unbounded": json.dumps(UNBOUNDED_VALUE)})]
                beyond += [control | where for control in browser.evaluate(BEYOND)]  # MEASURE opened the menus
    finally:
        browser.close()
        server.stop()
        shutil.rmtree(work, ignore_errors=True)
    return rows, beyond


def cut_fields(rows: list[dict]) -> list[dict]:
    return [r for r in rows if cut(r)]


def cut(row: dict) -> bool:
    return row["visible"] and any(row[state]["s"] > row[state]["c"] for state in ("rest", "focus"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--json", type=Path, help="write all measurements here")
    parser.add_argument("--lang", choices=("en", "de"), default="en")
    parser.add_argument("--quick", action="store_true", help="only the settings and the forms with quantity columns")
    args = parser.parse_args()
    sys.stdout.reconfigure(line_buffering=True)
    shots.freeze_application_clock()
    rows, beyond = measure_all(args.lang, args.quick)
    if args.json:
        args.json.write_text(json.dumps({"fields": rows, "beyond": beyond}, indent=1), encoding="utf-8")
    for row in rows:
        mark = "CUT " if cut(row) else "ok  "
        if not row["visible"]:
            mark = "hid "
        print(f"{mark}{row['page']:<18} {row['width']:>4}px {'finger' if row['finger'] else 'mouse':<6} {row['id']:<22} value {row['value']:>5}  "
              f"rest {row['rest']['s']}/{row['rest']['c']}  focus {row['focus']['s']}/{row['focus']['c']}")
    bad = [r for r in rows if cut(r)]
    for control in beyond:
        print(f"OUT {control['page']:<18} {control['width']:>4}px {control['id']:<22} {control['px']} px over the edge")
    print(f"{len(rows)} fields, {len(bad)} cut their text; {len(beyond)} controls stick out of their row")
    return 1 if bad or beyond else 0


if __name__ == "__main__":
    raise SystemExit(main())
