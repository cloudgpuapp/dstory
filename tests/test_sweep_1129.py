"""Sweep 2026-11-29.

#52: the waffle, bump-chart and beeswarm recipes colored category i with
--cat-(i % 7 + 1), so the 8th category took the 1st one's color and, in a
waffle, merged with it. The recipes now give a grey "Other" past 7 colors
(the browser check is in test_e2e_matrix.py), and the vetter fails a scene
copied from an older recipe when its data has more than 7 categories.
"""
from __future__ import annotations

import importlib
import json

import pytest

from dstory import build, recipe_js

vet_mod = importlib.import_module("dstory.vet")
MIX = [("Coal", 22), ("Gas", 20), ("Nuclear", 18), ("Hydro", 12), ("Wind", 10), ("Solar", 9),
       ("Oil", 5), ("Biomass", 4)]


def old_recipe(recipe: str, sid: str, var: str = "rows") -> str:
    """The shape of a scene copied from a 0.15.5 recipe."""
    return (f"// recipe: {recipe}\n// kind: simple\n"
            f'STORY.register("{sid}", function draw(mount, data, scene) {{\n'
            f"  const palette = {var}.map((_, i) => `var(--cat-${{(i % 7) + 1}})`);\n"
            "  return null;\n});\n")


def _story(rows, sid="scene-mix", config=None):
    scene = {"id": sid, "kind": "simple", "dataset": "mix", "headline": "Coal leads a crowded mix",
             "alt": "Waffle chart of eight sources; coal leads.", "source_line": "Operator"}
    if config:
        scene["config"] = config
    return {"meta": {"title": "Eight sources", "published": "2026-11-29",
                     "sources": [{"name": "Operator"}]},
            "scenes": [scene], "datasets": {"mix": rows}}


def _fidelity(res):
    rep = vet_mod.vet(res.html, data=res.project / "data.json", browser=False)
    return next(d for d in rep.dimensions if d.name == "Data fidelity")


def test_the_issue_repro_an_old_waffle_copy_fails(tmp_path):
    rows = [{"label": a, "value": b} for a, b in MIX]
    res = build(_story(rows), tmp_path / "wf", scenes={"scene-mix": old_recipe("waffle", "scene-mix")},
                vet=False)
    dim = _fidelity(res)
    assert not dim.passed
    (issue,) = [i for i in dim.issues if "palette" in i]
    assert "Scene 'scene-mix' (waffle) has 8 categories" in issue
    assert "Coal and Biomass share a color" in issue
    assert "--from waffle" in issue


def test_seven_categories_pass(tmp_path):
    rows = [{"label": a, "value": b} for a, b in MIX[:7]]
    res = build(_story(rows), tmp_path / "wf", scenes={"scene-mix": old_recipe("waffle", "scene-mix")},
                vet=False)
    assert not [i for i in _fidelity(res).issues if "palette" in i]


def test_the_current_recipe_passes_with_eight(tmp_path):
    rows = [{"label": a, "value": b} for a, b in MIX]
    res = build(_story(rows), tmp_path / "wf", scenes={"scene-mix": recipe_js("waffle", "scene-mix")},
                vet=False)
    assert not [i for i in _fidelity(res).issues if "palette" in i]


@pytest.mark.parametrize("highlight,fails", [(None, True), (["H"], False)])
def test_an_old_bump_chart_fails_unless_it_highlights(tmp_path, highlight, fails):
    rows = [{"year": y, "series": s, "value": 80 - 10 * i} for i, s in enumerate("ABCDEFGH")
            for y in ("2020", "2024")]
    cfg = {"x": "year", "series": "series", "y": "value"}
    if highlight:
        cfg["highlight"] = highlight
    res = build(_story(rows, config=cfg), tmp_path / "b",
                scenes={"scene-mix": old_recipe("bump-chart", "scene-mix", "seriesNames")}, vet=False)
    issues = [i for i in _fidelity(res).issues if "palette" in i]
    assert bool(issues) == fails, issues
    if fails:
        assert "A and H share a color" in issues[0]


def test_an_old_beeswarm_counts_groups_not_points(tmp_path):
    many_points = [{"label": f"p{k}", "value": k, "group": "NS"[k % 2]} for k in range(40)]
    res = build(_story(many_points), tmp_path / "a",
                scenes={"scene-mix": old_recipe("beeswarm", "scene-mix", "groups")}, vet=False)
    assert not [i for i in _fidelity(res).issues if "palette" in i]
    eight = [{"label": f"p{k}", "value": k, "group": f"g{k % 8}"} for k in range(16)]
    res = build(_story(eight), tmp_path / "b",
                scenes={"scene-mix": old_recipe("beeswarm", "scene-mix", "groups")}, vet=False)
    assert any("g0 and g7 share a color" in i for i in _fidelity(res).issues)


def test_the_recipe_headers_document_the_limit():
    for recipe in ("waffle", "bump-chart", "beeswarm"):
        head = recipe_js(recipe, "x").split("STORY.register")[0]
        assert "7 colors" in head and "grey" in head, recipe


def test_the_cli_repro(tmp_path):
    from click.testing import CliRunner
    from dstory.cli import cli
    r = CliRunner()
    wf = tmp_path / "wf"
    assert r.invoke(cli, ["init", str(wf), "--theme", "minimal-light"]).exit_code == 0
    assert r.invoke(cli, ["scene", str(wf), "scene-mix", "--from", "waffle"]).exit_code == 0
    d = _story([{"label": a, "value": b} for a, b in MIX])
    (wf / "data.json").write_text(json.dumps(d), encoding="utf-8")
    assert r.invoke(cli, ["bundle", str(wf)]).exit_code == 0
    html = (wf / "dist" / "story.html").read_text(encoding="utf-8")
    assert "(i % 7) + 1" not in html and '"Other"' in html
