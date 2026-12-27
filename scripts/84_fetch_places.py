"""Fetch the published position of every car on every lap of the 2024 and 2025 races, and every season's results, from Jolpica.

Kept in f1data/reference, used only for checks and never published. Jolpica allows 4 requests a second and 500 an hour, so this waits between requests, counts them,
and asks for a whole season's results at once.
"""

import json
import sys
import time
import urllib.error
import urllib.request
from collections import deque
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import gitstore as g
from f1ri import text as t
from f1ri.places import named

REF, HOUR, EACH, MOST_MB = g.DATA / "reference", 480, 0.8, 50
sent, size = deque(), 0


def get(path, offset=0):
    global size
    for _ in range(6):
        while sent and sent[0] < time.time() - 3600:
            sent.popleft()
        if len(sent) >= HOUR:
            time.sleep(max(1, sent[0] + 3601 - time.time()))
            continue
        assert size < MOST_MB * 1e6, "over the agreed size"
        time.sleep(EACH)
        sent.append(time.time())
        try:
            url = f"https://api.jolpi.ca/ergast/f1/{path}.json?limit=100&offset={offset}"
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "python-data-check"}), timeout=60) as r:
                body = r.read()
            size += len(body)
            return json.loads(body)["MRData"]
        except urllib.error.HTTPError as e:
            time.sleep(int(e.headers.get("Retry-After") or 60))
        except (urllib.error.URLError, TimeoutError):
            time.sleep(20)
    raise SystemExit(f"no answer for {path}")


def pages(path):
    offset = 0
    while True:
        d = get(path, offset)
        yield from d["RaceTable"]["Races"]
        offset += 100
        if offset >= int(d["total"]):
            return


def season(y):
    """Results of one season: event, round, and for each car its code, number, grid, place, laps and status."""
    f = REF / f"results-{y}.json"
    if not f.exists():
        out = {}
        for r in pages(f"{y}/results"):
            q = out.setdefault(named(y, r["date"], t.event_key(y, r["raceName"])), dict(round=int(r["round"]), date=r["date"], cars=[]))
            q["cars"] += [dict(id=x["Driver"]["driverId"], code=x["Driver"].get("code"), number=x["number"], team=x["Constructor"]["name"], grid=x["grid"], place=x["positionText"], laps=x["laps"],
                               status=x["status"]) for x in r["Results"]]
        f.with_suffix(".part").write_text(json.dumps(out), encoding="utf-8")
        f.with_suffix(".part").replace(f)
        print(y, "results of", len(out), "races", flush=True)
    return json.loads(f.read_text(encoding="utf-8"))


if __name__ == "__main__":
    if len(sys.argv) > 1:  # only the results of these seasons
        for y in map(int, sys.argv[1:]):
            assert y <= g.LAST, "2026 is locked"
            season(y)
        sys.exit()
    for y in (2024, 2025):
        for e, r in season(y).items():
            f = REF / f"laps-{y}-{e}.json"
            if f.exists():
                continue
            code = {x["id"]: x["code"] for x in r["cars"]}
            rows = [(code[x["driverId"]], int(lap["number"]), x["time"], int(x["position"])) for q in pages(f"{y}/{r['round']}/laps") for lap in q["Laps"] for x in lap["Timings"]]
            f.write_text(json.dumps(rows))
            print(y, e, len(rows), "laps,", round(size / 1e6, 1), "MB,", len(sent), "requests in the last hour", flush=True)
    for y in range(2018, 2024):
        season(y)
