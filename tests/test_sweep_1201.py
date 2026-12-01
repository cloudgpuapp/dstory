"""Sweep 2026-12-01.

#54: in scroll mode the "Listen" / "Data" row of a scrolly, vizzu or pinned
scene sat inside the section, under the sticky chart, so a click or tap
never reached it while the keyboard did, and vet passed. The row now sits
after those sections, and vet clicks every reader tool with a real pointer.
"""
from __future__ import annotations

import importlib

import pytest

from dstory import build, recipe_js

vet_mod = importlib.import_module("dstory.vet")
META = {"title": "Tools", "published": "2026-12-01", "sources": [{"name": "Test data"}]}
BARS = [{"label": "Solar", "value": 31}, {"label": "Wind", "value": 18},
        {"label": "Coal", "value": -12}]
SCENE = {"id": "bars", "kind": "scrolly", "dataset": "bars", "headline": "Coal alone shrank",
         "alt": "Bars: Solar 31, Wind 18, Coal -12.", "source_line": "Test data",
         "config": {"label": "label", "y": "value"},
         "steps": [{"headline": "Solar grew most."}, {"headline": "Coal fell."}]}
# What every bundle before this fix did: the row inside the section.
OLD_LAYOUT = """<script>setInterval(() => document.querySelectorAll('.scene-tools--after')
  .forEach(t => { t.className = 'scene-tools'; t.previousElementSibling.append(t); }), 30);</script>"""


@pytest.fixture(scope="module")
def browser_ok():
    pytest.importorskip("playwright.sync_api")
    ok, why = vet_mod.browser_available()
    if not ok:
        pytest.skip(why)


def _story(tmp_path, mode="scroll"):
    data = {"meta": dict(META, mode=mode), "scenes": [SCENE], "datasets": {"bars": BARS}}
    return build(data, tmp_path / "p", scenes={"bars": recipe_js("bar-steps", "bars")},
                 vendor=True, check_claims=False, vet=False).html


def _pointer(html):
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={"width": 1440, "height": 900})
        page.goto(html.as_uri(), wait_until="load")
        page.wait_for_selector("[data-listen]", state="attached", timeout=15000)
        page.wait_for_timeout(200)
        missed = vet_mod._pointer_audit(page)
        state = page.evaluate("""() => ({open: document.querySelector('details.scene-data').open,
            playing: document.querySelector('[data-listen]').getAttribute('aria-pressed')})""")
        b.close()
    return missed, state


def test_the_row_sits_after_a_sticky_scene(tmp_path, browser_ok):
    missed, state = _pointer(_story(tmp_path))
    assert missed == []
    # The check stops its own clicks: nothing opened, nothing played.
    assert state == {"open": False, "playing": "false"}


def test_vet_fails_a_row_the_chart_covers(tmp_path, browser_ok):
    html = _story(tmp_path)
    html.write_text(html.read_text(encoding="utf-8").replace("</body>", OLD_LAYOUT + "</body>"),
                    encoding="utf-8")
    missed, _ = _pointer(html)
    assert ("bars", "Data") in missed and ("bars", "Listen") in missed, missed


def test_slides_keep_the_corner_tab(tmp_path, browser_ok):
    from playwright.sync_api import sync_playwright
    html = _story(tmp_path, mode="slides")
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={"width": 1440, "height": 900})
        page.goto(html.as_uri(), wait_until="load")
        page.wait_for_selector("[data-scene-tools]", state="attached", timeout=15000)
        inside = page.evaluate("() => !!document.querySelector('#bars > .scene-tools')")
        assert page.evaluate(vet_mod.POINTER_TARGETS_JS) is None
        b.close()
    assert inside
