"""The locked test on 2026: closed until the owner opens it, scored once, by rules that were written before."""

import importlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
L, F = importlib.import_module("140_locked_test"), importlib.import_module("141_freeze")
OPENED = ROOT / "configs" / "locked_test_opened.json"


def python(*line, **env):
    return subprocess.run([sys.executable, *line], cwd=ROOT, env={**os.environ, "PYTHONPATH": "src", **env}, stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8")


@pytest.mark.skipif(OPENED.exists(), reason="the owner has opened the test")
def test_2026_stays_closed():
    r = python("-c", "import f1ri.gitstore", F1_LAST="2026")
    assert r.returncode and "2026 is locked" in r.stderr
    r = python("scripts/140_locked_test.py", "run")
    assert r.returncode and "2026 is locked" in r.stderr
    assert not (ROOT / "results" / "locked_2026.json").exists()


def test_a_later_season_is_never_accepted():
    assert python("-c", "import f1ri.gitstore", F1_LAST="2027").returncode


def score(name, low=0.1, cases=20, **also):
    rule = L.RULES[name]
    return dict(cases=cases, better_than={k: dict(low=low) for k in rule["better"]}, also=dict.fromkeys(rule["also"], True) | also)


@pytest.mark.parametrize("name", list(L.RULES))
def test_the_verdict_comes_from_the_rules(name):
    best = L.verdict(name, score(name))
    assert best == ("holds, on artificial faults only" if name == "slow" else "passed")
    for k in L.RULES[name]["also"]:
        assert L.verdict(name, score(name, **{k: False})) != best
    if L.RULES[name]["better"]:
        assert L.verdict(name, score(name, low=0.0)) == "failed"  # touching zero is not better
    if name != "slow":
        assert L.verdict(name, score(name, cases=9)) == "too few cases to tell"


def test_every_feature_of_the_plan_is_scored():
    assert sorted(r["n"] for r in L.RULES.values() if r["n"]) == [1, 3, 4, 7, 11, 17, 18, 21, 25, 30, 32]
    assert set(L.SCORES) == set(L.RULES) and all(callable(f) for f in L.SCORES.values())


def test_a_drop_is_worse_in_either_direction():
    old = dict(a=dict(ours=0.70, verdict="passed"), b=dict(ours=0.20, verdict="passed"))
    new = dict(a=dict(ours=0.60, verdict="failed", measure="AUC, higher is better"), b=dict(ours=0.30, verdict="failed", measure="log loss"))
    assert [v["worse_by"] for v in L.drops(old, new).values()] == [0.1, 0.1]


def test_the_freeze_sees_a_change():
    old = dict(python="3", packages={}, code_and_settings=dict(a="1", b="2"), data=dict(c="3"))
    assert F.differences(old, old) == []
    assert F.differences(old, old | dict(code_and_settings=dict(a="1", b="9", d="4"))) == ["b", "d"]


def test_nothing_changed_since_the_freeze():
    """Code, settings and choices only: the data is checked right before the test. If this fails, the freeze is broken: put the file back, or freeze again and say so in DECISIONS.md."""
    frozen = json.loads(F.OUT.read_text(encoding="utf-8"))["code_and_settings"]
    assert {f: F.checksum(ROOT / f) for f in F.in_repo()} == frozen


def test_the_checksums_are_written_down():
    text = (ROOT / "DECISIONS.md").read_text(encoding="utf-8")
    frozen = json.loads(F.OUT.read_text(encoding="utf-8"))
    for v in (F.checksum(F.OUT), frozen["code_and_settings"]["scripts/140_locked_test.py"], F.together(frozen["data"]), F.together(frozen["code_and_settings"])):
        assert v in text
