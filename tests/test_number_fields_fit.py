"""Fields and switches have their room: measured in a real browser.

p781: a number field of the settings showed 500 as "50": the box of the field (`.setting-control`) shrank
next to a long hint and took the field's width with it, so the last digit lay behind the spin arrows.
p780: a switch does not shrink with its box, so beside a long hint it stood over the edge of the card.
p782: the quantity columns of the forms for sets and articles made of parts cut a four-digit number in a
narrow window used with a mouse; with a finger the rule of p390 already gave them room.

The measurement runs in a Chromium browser without a window (Edge or Chrome, as the tool for the pictures of
the documentation) at 1024 px and 375 px, the narrow one with a mouse and with a finger; without such a browser
the tests are skipped. The same tool measures the whole interface: `tools/measure_number_fields.py`.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def measured():
    """(the tool, its number fields, its controls beyond their row); one browser run for all tests."""
    from reprintbuddy.web import app as web_app
    from reprintbuddy.web.routes import ops as ops_routes

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(web_app, "__version__", web_app.__version__)  # the tool pins a stand-in version
        patch.setattr(ops_routes, "__version__", ops_routes.__version__)
        spec = importlib.util.spec_from_file_location("measure_number_fields_under_test", ROOT / "tools" / "measure_number_fields.py")
        module = importlib.util.module_from_spec(spec)
        patch.setitem(sys.modules, spec.name, module)
        spec.loader.exec_module(module)
        patch.setitem(sys.modules, "docs_screenshots", module.shots)
        try:
            module.shots.find_browser()
        except SystemExit:
            pytest.skip("no Chromium browser (Edge or Chrome) on this machine")
        module.shots.freeze_application_clock()
        yield module, *module.measure_all("en", quick=True)


def test_no_number_field_cuts_its_largest_value(measured):
    tool, fields, _ = measured
    seen = {(f["page"], f["width"], f["finger"]) for f in fields if f["visible"]}
    for page in ("settings-general", "settings-automation", "assembled-form", "set-form"):
        assert {(page, 1024, False), (page, 375, False), (page, 375, True)} <= seen  # every window was measured
    assert {"plan-reserve-grams", "queue-cap", "poll-minutes"} <= {f["id"] for f in fields if f["visible"]}
    bad = [(f["page"], f["width"], f["finger"], f["id"], f["value"], f["rest"], f["focus"]) for f in tool.cut_fields(fields)]
    assert bad == []


def test_no_control_of_the_settings_sticks_out_of_its_row(measured):
    _, _, beyond = measured
    assert [(c["page"], c["width"], c["finger"], c["id"], c["px"]) for c in beyond] == []
