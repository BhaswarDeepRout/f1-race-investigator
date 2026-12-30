"""What the pages and the results say after the locked test on 2026, held against the saved result."""

import importlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "src")]
W = importlib.import_module("145_locked_words")
NEW, OLD = W.results()
SHORT, LONG = (json.loads((ROOT / "web" / "src" / "lib" / f).read_text(encoding="utf-8")) for f in ("features.json", "features-long.json"))
PAGES = {k: p | LONG.get(k, {}) for k, p in SHORT.items()}  # the long texts are loaded only with the page that shows them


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


def test_the_results_have_every_verdict_and_no_line_of_a_log():
    text = (ROOT / "docs" / "results.md").read_text(encoding="utf-8")
    for line in W.readme():
        assert line in text
    assert "FAILED:" not in text and "IndexError" not in text


def test_every_failure_of_2026_has_its_line_and_the_strategist_says_what_tyre_wear_added():
    fell = {k for k, r in NEW.items() if r["verdict"] == "failed" and k != "telemetry"}
    assert fell == {k for k, p in PAGES.items() if p.get("tests", {}).get("locked") == "failed"} and len(fell) == 8
    assert all(PAGES[k]["tests"]["line"].startswith("On 2026") for k in fell)
    assert "0.22 places better" in PAGES["strategist"]["tests"]["said"] and "could be chance" in PAGES["strategist"]["tests"]["said"]
    assert PAGES["strategist"]["state"] == "passed"


def test_the_results_count_the_features_that_had_passed():
    text = "\n".join(W.readme())
    assert "Of the eight features that had passed before and were in the test, two held, five failed and one had too few cases." in text
    assert 'The other eight with "passed" were not in it.' in text


def test_the_notes_after_the_test_rest_on_its_own_forecasts():
    after = json.loads((ROOT / "results" / "after_the_locked_test.json").read_text(encoding="utf-8"))["reliability"]
    assert after["gain"] == NEW["reliability"]["better_than"]["field"] and after["failures"] == sum(after["by_team"].values()) == 58
    assert after["gain_without_them"]["low"] < 0 < after["gain_without_them"]["high"]
