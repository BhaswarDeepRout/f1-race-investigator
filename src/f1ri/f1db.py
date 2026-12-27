"""Results of every race and sprint from F1DB (CC BY 4.0), 2018 to 2025. Its points are dropped while reading, so that nothing here can use them."""

import re
from functools import lru_cache

import pandas as pd

from . import gitstore as g
from . import places as W

PATH = g.DATA / "f1db" / "src" / "data" / "seasons"
YEARS = range(2018, g.LAST + 1)
PLACES = {"great-britain": "british", "austria": "austrian", "spain": "spanish", "hungary": "hungarian", "belgium": "belgian", "netherlands": "dutch", "italy": "italian", "china": "chinese",
          "japan": "japanese", "canada": "canadian", "australia": "australian", "russia": "russian", "turkey": "turkish", "france": "french", "germany": "german", "portugal": "portuguese",
          "mexico": "mexican", "brazil": "brazilian", "saudi-arabia": "saudi-arabian", "styria": "styrian", "tuscany": "tuscan"}
NEWER = {"mexico": "mexico-city", "sao-paulo": "sao-paulo", "brazil": "sao-paulo"}  # the names of these races changed in 2021
NAMES = {"force-india": "Force India", "racing-point-force-india": "Racing Point Force India", "racing-point": "Racing Point", "red-bull": "Red Bull Racing", "toro-rosso": "Toro Rosso",
         "alphatauri": "AlphaTauri", "alfa-romeo": "Alfa Romeo", "aston-martin": "Aston Martin", "mclaren": "McLaren", "mercedes": "Mercedes", "ferrari": "Ferrari", "renault": "Renault",
         "haas": "Haas F1 Team", "williams": "Williams", "sauber": "Sauber", "alpine": "Alpine", "rb": "RB", "racing-bulls": "Racing Bulls", "kick-sauber": "Kick Sauber"}


def read(path) -> list[dict]:
    """A list of flat records, or one flat record. Points are left out."""
    out = []
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"(- |  )?(\w+):\s*(.*)$", line)
        if not m:
            continue
        if m[1] == "- " or not out:
            out.append({})
        if m[2] != "points":
            out[-1][m[2]] = m[3].strip().strip('"') or None
    return out


def event(year: int, place: str) -> str:
    name = NEWER.get(place) if year >= 2021 else None
    return f"{name or PLACES.get(place, place)}-grand-prix"


@lru_cache
def season(year: int) -> list[dict]:
    """Every race of a season in order: its results, its sprint and its fastest laps."""
    assert year in YEARS, "2026 is locked"
    out = []
    for d in sorted((PATH / str(year) / "races").iterdir()):
        r, race = read(d / "race.yml")[0], read(d / "race-results.yml")
        if not race:  # a race that was not held, or that F1DB does not have yet
            continue
        out.append(dict(year=year, event=W.named(year, r["date"], event(year, d.name[3:])), round=int(r["round"]), date=r["date"], laps=int(r["laps"]),
                        planned=int(r.get("scheduledLaps") or r["laps"]), race=race, sprint=read(d / "sprint-race-results.yml"), fastest=read(d / "fastest-laps.yml")))
    return out


@lru_cache
def codes() -> dict[tuple[int, str], str]:
    """The three letters of a driver, by season and F1DB name, matched on race and car number with the timing feed."""
    laps = pd.read_parquet(g.DATA / "shared" / "laps.parquet", columns=["year", "event", "session", "drv", "dNum"])
    feed = {(r.year, r.event, r.dNum): r.drv for r in laps[laps.session == "Race"].drop_duplicates().itertuples()}
    out = {}
    for y in YEARS:
        for r in season(y):
            for c in r["race"]:
                code = feed.get((y, r["event"], c.get("driverNumber")))
                if code:
                    assert out.setdefault((y, c["driverId"]), code) == code, (y, c)
    return out


def place(car: dict) -> int | None:
    return int(car["position"]) if car["position"].isdigit() else None
