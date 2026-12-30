"""The README and its chart say what the saved results say, and every link leads somewhere."""

import importlib
import json
import re
import sys
from pathlib import Path
from xml.etree import ElementTree

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "src")]
README, CHART, W = (importlib.import_module(n) for n in ("155_readme", "154_locked_chart", "145_locked_words"))
TEXT = (ROOT / "README.md").read_text(encoding="utf-8")


def test_the_readme_is_what_its_script_writes_and_the_header_is_left_alone():
    assert README.written(TEXT) == TEXT
    other = TEXT.replace("<picture>", "<picture><!-- another header -->", 1)
    assert README.written(other) == other


def test_the_readme_is_short_and_nothing_in_it_is_out_of_date():
    assert len(TEXT.splitlines()) <= 150
    for old in ("being built", "first version", "milestone", "coming soon", "for now", "all of them running"):
        assert old not in TEXT.lower(), old


def test_an_older_number_never_stands_without_the_one_of_2026():
    line = next(x for x in TEXT.splitlines() if "48.8%" in x)
    assert "4.7%" in line and "4.5%" in line
    line = next(x for x in TEXT.splitlines() if "0.040 AUC" in x)
    assert "0.027" in line


def test_the_table_has_every_feature_with_its_state():
    features = json.loads((ROOT / "web" / "src" / "lib" / "features.json").read_text(encoding="utf-8")).values()
    rows = [x for x in TEXT.splitlines() if x.startswith("| [")]
    assert len(rows) == len(features) == 35 and sum("**Passed**" in r for r in rows) == sum(f["result"] == "passed" for f in features) == 10
    for f in features:
        assert any(f"[{f['name']}]" in r and f["state"].lower() in r.lower() for r in rows), f["name"]


@pytest.mark.parametrize("name", ["README.md", "DATA.md", "DECISIONS.md", "docs/results.md", "docs/reproduce.md", "docs/how-it-is-worked-out.md"])
def test_every_link_to_a_file_or_a_heading_leads_somewhere(name):
    page = ROOT / name
    text = page.read_text(encoding="utf-8")
    if name == "docs/results.md":  # the sealed block was written for the main folder, and the page says so
        text = re.sub(r"<!-- results -->.*<!-- /results -->", "", text, flags=re.S)
    links = re.findall(r"\]\(([^)\s]+)\)", text) + re.findall(r'(?:src|srcset|href)="([^"]+)"', text)
    for link in links:
        if link.startswith("http"):
            continue
        path, _, heading = link.partition("#")
        target = (page.parent / path).resolve() if path else page
        assert target.exists(), link
        if heading:
            heads = [re.sub(r"[^\w\- ]", "", x.lstrip("#").strip().lower()).replace(" ", "-") for x in target.read_text(encoding="utf-8").splitlines() if x.startswith("#")]
            assert heading in heads, link


def test_the_chart_is_what_its_script_draws():
    for name, svg in CHART.files().items():
        assert (CHART.OUT / name).read_text(encoding="utf-8") == svg, name
        assert ElementTree.fromstring(svg).get("aria-label") == CHART.describe(CHART.rows())


def test_the_chart_shows_every_verdict_of_the_locked_test():
    new, old = W.results()
    rows = {r["id"]: r for r in CHART.rows()}
    assert {k: r["verdict"] for k, r in rows.items()} == {k: r["verdict"] for k, r in new.items()}
    assert rows["fingerprint"]["was"]["value"] == pytest.approx(100 * (1 - old["fingerprint"]["ours"] / old["fingerprint"]["baselines"]["team_then_coin"]), abs=0.05)
    assert rows["stewards"]["now"]["value"] == pytest.approx(100 * (0.6782 - 0.6871) / (1 - 0.6871), abs=0.2)
    drawn = [v for r in rows.values() if r["now"] for v in [r["was"]["value"], *r["now"].values()]]
    assert len(drawn) > 40 and all(CHART.LOW < v < CHART.HIGH for v in drawn)
