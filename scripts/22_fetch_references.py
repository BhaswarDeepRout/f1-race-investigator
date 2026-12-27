"""Fetch outside references for checking the shared tables: FIA classification tables, and lap times and positions from Jolpica.

They are kept in f1data, used only for the check and never published.
"""

import json
import sys
import time
import urllib.request
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import gitstore as g
from f1ri import text as t

REF = g.DATA / "reference"
EXAMPLES = [(2024, "sao-paulo-grand-prix"), (2025, "abu-dhabi-grand-prix"), (2025, "monaco-grand-prix")]
UNSEEN = [(r["year"], t.event_key(r["year"], r["event"])) for r in json.loads((g.ROOT / "configs" / "check_races.json").read_text(encoding="utf-8"))["races"]]


def get(url):
    for wait in (0, 5, 20, 60):
        time.sleep(wait)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "python-data-check"}), timeout=60) as r:
                return json.loads(r.read())
        except Exception as e:  # noqa: BLE001 - try again, then give up below
            err = e
    raise err


def pages(path):
    out, offset = [], 0
    while True:
        d = get(f"https://api.jolpi.ca/ergast/f1/{path}.json?limit=100&offset={offset}")["MRData"]
        out.append(d["RaceTable"]["Races"])
        offset += 100
        time.sleep(0.3)
        if offset >= int(d["total"]):
            return out


if __name__ == "__main__":
    REF.mkdir(exist_ok=True)
    tree = g.tree("DDocs")
    want = {p: b for p, b in tree.items() if p.startswith("classification/20") and p.endswith("/classifications.json") and p.count("/") == 3 and int(p[15:19]) <= g.LAST}
    g.fetch("DDocs", list(want.values()))
    fia, meant = {}, g.DATA / "tables" / "race_names.json"
    meant = json.loads(meant.read_text(encoding="utf-8")) if meant.exists() else {}  # the last season's races that the documents spell in another way
    for p, body in g.read_many("DDocs", want):
        _, y, _, _ = p.split("/")
        d = json.loads(body)
        name = meant.get(d["slug"]) if int(y) == g.LAST else None
        fia[f"{y}/{name or t.event_key(int(y), d['slug'])}"] = {pg["key"]: {tb["name"]: tb["rows"] for tb in pg["tables"]} for pg in d["pages"]}
    (REF / "fia.json").write_text(json.dumps(fia), encoding="utf-8")
    print("FIA tables for", len(fia), "events")
    if "fia" in sys.argv:
        sys.exit()

    # the three example races, and one other race from each season, drawn at random
    laps = pd.read_parquet(g.DATA / "shared" / "laps.parquet", columns=["year", "event", "session"])
    races = laps[laps.session == "Race"].drop_duplicates()
    extra = races[~races.apply(lambda r: (r.year, r.event) in EXAMPLES, axis=1)].groupby("year").sample(1, random_state=3)
    chosen = EXAMPLES + [(int(r.year), r.event) for r in extra.itertuples()]
    chosen += [r for r in UNSEEN if r not in chosen]
    rounds = {}
    for y in sorted({c[0] for c in chosen}):
        for r in get(f"https://api.jolpi.ca/ergast/f1/{y}.json?limit=40")["MRData"]["RaceTable"]["Races"]:
            rounds[y, t.event_key(y, r["raceName"])] = r["round"]
    for y, ev in chosen:
        f = REF / f"laps-{y}-{ev}.json"
        if f.exists():
            continue
        rd = rounds[y, ev]
        code = {r["Driver"]["driverId"]: r["Driver"]["code"] for pg in pages(f"{y}/{rd}/results") for q in pg for r in q["Results"]}
        rows = [(code[x["driverId"]], int(lap["number"]), x["time"], int(x["position"])) for pg in pages(f"{y}/{rd}/laps") for q in pg for lap in q["Laps"] for x in lap["Timings"]]
        f.write_text(json.dumps(rows))
        print(y, ev, len(rows), "laps", flush=True)
