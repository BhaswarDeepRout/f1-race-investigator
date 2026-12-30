"""No race that is added for the website may change a published score: every results file and every score on the site and in docs/results.md is the same as before the first one was added."""

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
# The key "the results in the README" keeps its name, because the sealed file may not change. The block moved to docs/results.md on 2026-12-30.
SEAL = ROOT / "configs" / "site" / "scores_before_part2.json"
MEASURED_AGAIN = {"results/site_checks.json"}  # loading times and frame rates of the website: no score of a feature
SHOWN = ("accuracy", "ask-score", "chain-scores", "drawn", "looks", "simulated")


CHANGED = json.loads((ROOT / "configs" / "site" / "changed-texts.json").read_text(encoding="utf-8"))["changed"]  # texts that the owner had changed, with the sealed ones


def as_sealed(name, b):
    """The text with the listed changes undone. Every change must be there exactly once, so nothing else can hide behind them."""
    text = b.replace(b"\r\n", b"\n").decode("utf-8") if name in CHANGED else None
    for new, old in CHANGED.get(name, []):
        assert text.count(new) == 1, (name, new)
        text = text.replace(new, old)
    return b if text is None else text.encode("utf-8")


def checksum(b):
    return hashlib.sha256(b.replace(b"\r\n", b"\n")).hexdigest()


def shown_features():
    """All that the site says about the 35 features. The long texts may live in a file of their own."""
    lib = ROOT / "web" / "src" / "lib"
    d, long = json.loads((lib / "features.json").read_text(encoding="utf-8")), lib / "features-long.json"
    if long.exists():
        d = {k: v | json.loads(long.read_text(encoding="utf-8"))[k] for k, v in d.items()}
    return json.dumps(d, ensure_ascii=False, sort_keys=True).encode()


def now():
    """Every file as it is now."""
    files = [f for f in (ROOT / "results").rglob("*") if f.is_file()] + [ROOT / "configs" / n for n in ("replay_races.json", "check_races.json", "frozen.json", "locked_test_opened.json")]
    files += [ROOT / "web" / "src" / "lib" / f"{n}.json" for n in SHOWN]
    out = {p: checksum(as_sealed(p, f.read_bytes())) for f in files if (p := f.relative_to(ROOT).as_posix()) not in MEASURED_AGAIN}
    site, readme = "what the site says about the 35 features", "the results in the README"
    out[site] = checksum(as_sealed(site, shown_features()))
    out[readme] = checksum(as_sealed(readme, re.search(r"<!-- results -->\r?\n(.*)<!-- /results -->", (ROOT / "docs" / "results.md").read_text(encoding="utf-8"), re.S)[1].encode()))
    return dict(sorted(out.items()))


sealed = json.loads(SEAL.read_text(encoding="utf-8"))["files"] if SEAL.exists() else {}


@pytest.mark.parametrize("name", sealed)
def test_the_score_is_the_same_to_the_last_digit(name):
    assert now_once()[name] == sealed[name]


def test_the_seal_holds_every_file_of_the_results():
    added = {"results/site_races.json", "results/facts_2026.json"}  # the data checks of the added races, and the 18 checks against facts of 2026
    assert len(sealed) > 110 and {k for k in now_once() if k.startswith("results/")} - set(sealed) <= added


def test_the_changed_texts_are_about_perfect_lap_only():
    assert set(CHANGED) == {"results/features.json", "what the site says about the 35 features", "the results in the README"}
    d = {f["n"]: f for f in json.loads((ROOT / "results" / "features.json").read_text(encoding="utf-8"))}
    facts = json.loads((ROOT / "results" / "facts_2026.json").read_text(encoding="utf-8"))["checks"]
    site = json.loads((ROOT / "web" / "src" / "lib" / "features.json").read_text(encoding="utf-8"))
    assert [k for k, r in facts.items() if r["answer"] == "does not agree" and site[k]["result"] == "passed"] == []
    assert [k for k, f in site.items() if "lost" in f] == ["perfect"] and "566 of 567" in site["perfect"]["lost"] and "0.201 s" in site["perfect"]["lost"]
    assert sorted([sum(f["result"] == r for f in site.values()) for r in ("passed", "failed", "few", "artificial")]) == [1, 3, 10, 21] and d[24]["passed_its_check"] is False


def test_the_three_races_left_out_of_the_scores_are_the_same():
    kept = [r["id"] for r in json.loads((ROOT / "configs" / "replay_races.json").read_text(encoding="utf-8"))]
    assert kept == ["2024-sao-paulo", "2025-abu-dhabi", "2025-monaco"]


_seen = {}


def now_once():
    if not _seen:
        _seen.update(now())
    return _seen


if __name__ == "__main__":  # python tests/test_scores_unchanged.py seal: once, on the commit before part 2
    assert sys.argv[1:] == ["seal"] and not SEAL.exists()
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    assert not subprocess.run(["git", "status", "--porcelain", "--", "results", "web", "README.md", "configs/replay_races.json"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    SEAL.write_text(json.dumps(dict(commit=head, files=now()), indent=1) + "\n", encoding="utf-8", newline="\n")
