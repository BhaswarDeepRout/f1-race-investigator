"""A race of a new season: spelled differently by every source, or on another circuit than its name used to stand for."""

import importlib
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
from f1ri import gitstore as g  # noqa: E402
from f1ri import places, racecraft  # noqa: E402

RACES = [(2023, "spanish-grand-prix", "2023-06-04", 15, "Catalunya"), (2024, "spanish-grand-prix", "2024-06-23", 15, "Catalunya"), (2024, "saudi-arabian-grand-prix", "2024-03-09", 149, "Jeddah"),
         (2020, "tuscan-grand-prix", "2020-09-13", 149, "Mugello"), (2024, "monaco-grand-prix", "2024-05-26", 22, "Monte Carlo"),
         (2025, "spanish-grand-prix", "2025-09-14", 999, "Made up"), (2025, "barcelona-grand-prix", "2025-06-01", 15, "Catalunya"), (2025, "monaco-grand-prix", "2025-05-25", 22, "Monte Carlo"),
         (2025, "saudi-arabian-grand-prix", "2025-04-20", 149, "Jeddah"), (2025, "nowhere-grand-prix", "2025-10-05", 1000, "Nowhere")]


@pytest.fixture
def season(monkeypatch):
    d = pd.DataFrame(RACES, columns=["year", "name", "day", "circuit", "circuit_name"]).assign(day=lambda x: pd.to_datetime(x.day)).sort_values("day")
    monkeypatch.setattr(g, "LAST", 2025)
    monkeypatch.setattr(places, "races", lambda: d)
    places.known_as.cache_clear()
    yield d
    places.known_as.cache_clear()


def test_a_name_that_moved_has_no_past(season):
    assert places.known_as(2025, "spanish-grand-prix") not in set(season.name)
    assert places.known_as(2025, "barcelona-grand-prix") == "spanish-grand-prix"


def test_everything_else_stays(season):
    for y, e in ((2025, "monaco-grand-prix"), (2025, "saudi-arabian-grand-prix"), (2025, "nowhere-grand-prix"), (2024, "spanish-grand-prix"), (2025, "not-in-the-feed")):
        assert places.known_as(y, e) == e


def test_a_race_is_found_by_its_day(season):
    assert places.named(2025, "2025-09-13", "madrid-grand-prix") == "spanish-grand-prix"
    assert places.named(2025, "2025-06-01", "spanish-grand-prix") == "barcelona-grand-prix"
    assert places.named(2025, "2025-07-20", "cancelled-grand-prix") == "cancelled-grand-prix"
    assert places.named(2024, "2024-06-23", "anything") == "anything"  # only the last season is looked at


def test_tables_without_circuits_change_nothing(season, monkeypatch):
    monkeypatch.setattr(places, "races", lambda: season.assign(circuit=None, circuit_name=None))
    places.known_as.cache_clear()
    assert places.known_as(2025, "spanish-grand-prix") == "spanish-grand-prix"


def test_a_grid_of_22_cars():
    text = " ".join(f"{i} {i + 30} Driver Team" for i in range(1, 23))
    assert len(racecraft.grid(text, set(range(31, 53)))) == 22
    assert max(racecraft.grid(text, set(range(31, 51)))) == 20


def test_results_are_filed_under_the_race_of_that_day(season, monkeypatch, tmp_path):
    R = importlib.import_module("84_fetch_places")
    monkeypatch.setattr(R, "REF", tmp_path)
    monkeypatch.setattr(R, "pages", lambda path: iter([dict(raceName="Madrid Grand Prix", round="16", date="2025-09-14", Results=[])]))
    assert list(R.season(2025)) == ["spanish-grand-prix"]


def test_a_store_left_by_a_power_cut_is_replaced(monkeypatch, tmp_path):
    monkeypatch.setattr(g, "REPOS", tmp_path)
    monkeypatch.setattr(g, "git", lambda *a, **k: b"")
    left = tmp_path / "tmp-2025-monaco"
    left.mkdir()
    (left / "half").write_text("x")
    assert g.scratch("2025", "2025-monaco") == "tmp-2025-monaco" and not list(left.iterdir())
