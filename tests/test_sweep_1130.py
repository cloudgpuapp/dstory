"""Sweep 2026-11-30.

#53: compute_claim(kind="pp") wrote "rose 0 percentage points" for no change
(and "fell 0" for -0.02), and the vetter passed it. It now writes "held
steady, a 0-point change", as the ratio and percent paths and draft() do,
and the vetter fails a direction verb on a 0-point change.
"""
from __future__ import annotations

import importlib

import pytest

from dstory import build
from dstory.bundle import ClaimDriftError
from dstory.prep import compute_claim, compute_point_change, derive_claim_text

vet_mod = importlib.import_module("dstory.vet")
TEMPLATE = "Coal's share {phrase} between 2014 and 2024"


def _story(claim, headline=None):
    return {"meta": {"title": "PP", "sources": [{"name": "x"}], "published": "2024-01-01"},
            "claims": [claim],
            "scenes": [{"id": "s1", "kind": "simple", "dataset": "d",
                        "headline": headline or claim["text"],
                        "alt": "Slope chart of coal share.", "source_line": "Source: x"}],
            "datasets": {"d": [{"label": "Coal", "start": 40, "end": 40}]}}


@pytest.mark.parametrize("after", [40, 40.02, 39.98, 40.049, 39.951])
def test_the_issue_repro_no_change_holds_steady(tmp_path, after):
    c = compute_claim(id="c1", scene="s1", kind="pp", text_template=TEMPLATE,
                      value=compute_point_change(after=after, before=40))
    assert c["text"] == "Coal's share held steady, a 0-point change between 2014 and 2024"
    assert vet_mod.check_data_fidelity("", _story(c)).passed
    build(_story(c), tmp_path / "pp", vet=False)


@pytest.mark.parametrize("value,want", [(0.06, "rose 0.1 percentage points"),
                                        (-0.06, "fell 0.1 percentage points"),
                                        (1.0, "rose 1 percentage point"),
                                        (-12.34, "fell 12.3 percentage points")])
def test_real_changes_keep_their_wording(value, want):
    assert derive_claim_text(value, kind="pp") == want


@pytest.mark.parametrize("text", ["Coal's share rose 0 percentage points",
                                  "Coal's share fell 0 percentage points",
                                  "Coal's share rose 0.0 points"])
def test_vet_fails_a_direction_on_a_zero_point_change(text, tmp_path):
    c = {"id": "c1", "scene": "s1", "text": text, "value": 0.0, "unit": "pp"}
    issues = vet_mod.check_data_fidelity("", _story(c)).issues
    assert any("a direction with no change" in i and "held steady" in i for i in issues), issues
    with pytest.raises(ClaimDriftError):
        build(_story(c), tmp_path / "x", vet=False)


def test_scene_prose_with_a_zero_point_direction_fails():
    c = compute_claim(id="c1", scene="s1", kind="pp", text_template=TEMPLATE,
                      value=compute_point_change(after=40, before=40))
    issues = vet_mod.check_data_fidelity("", _story(c, "Coal's share rose 0 points")).issues
    assert any("Scene 's1'" in i and "a direction with no change" in i for i in issues), issues


def test_a_zero_percent_direction_is_a_note_not_a_failure():
    """style="percent" still writes "increased by 0.0%" (kept for
    compatibility), so for percents this is advice only."""
    c = compute_claim(id="c1", scene="s1", kind="pct", style="percent", text_template=TEMPLATE,
                      value=0.0)
    assert c["text"].endswith("increased by 0.0% between 2014 and 2024")
    dim = vet_mod.check_data_fidelity("", _story(c))
    assert dim.passed, dim.issues
    assert any("held steady" in n for n in dim.notes), dim.notes


def test_the_hyphenated_point_change_is_checked():
    c = {"id": "c1", "scene": "s1", "text": "Coal's share held steady, a 0-point change",
         "value": 3.0, "unit": "pp"}
    issues = vet_mod.check_data_fidelity("", _story(c, "Coal's share moved")).issues
    assert any("0-point" in i for i in issues), issues
