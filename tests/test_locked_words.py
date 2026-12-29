"""What the pages and the README say after the locked test on 2026, held against the saved result."""

import importlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "src")]
W = importlib.import_module("145_locked_words")
NEW, OLD = W.results()
PAGES = json.loads((ROOT / "web" / "src" / "lib" / "features.json").read_text(encoding="utf-8"))


def test_a_failure_takes_passed_away_and_nothing_else_changes_a_state():
    for k, r in NEW.items():
        if k == "telemetry":
            continue
        t = PAGES[k]["tests"]
        lost = t["before"] == "passed" and r["verdict"] == "failed"
        assert PAGES[k]["state"] == ("failed on 2026" if lost else t["before"]), k


def test_no_feature_gets_passed_from_2026():
    assert W.after("did not beat its baseline", "passed") == "did not beat its baseline"
    assert W.after("passed", W.FEW) == "passed"
    assert W.after("passed", "failed") == "failed on 2026"


def test_every_page_in_the_test_says_what_each_test_gave():
    assert {k for k, p in PAGES.items() if "tests" in p} == set(NEW) - {"telemetry"} | {"strategist"}
    for k, r in NEW.items():
        if k != "telemetry":
            assert PAGES[k]["tests"]["said"] == W.said(k, NEW, OLD)
            assert str(r["cases"]) in PAGES[k]["tests"]["said"]


def test_the_readme_has_every_verdict_and_no_line_of_a_log():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    for line in W.readme():
        assert line in text
    assert "FAILED:" not in text and "IndexError" not in text
