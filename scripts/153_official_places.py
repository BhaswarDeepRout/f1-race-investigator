"""Where a car's official place differs from its place on the road, and why: web/src/lib/official.json, for the replay at the flag.

    python scripts/153_official_places.py

The size of a time penalty is measured: the official race time minus the time at which the car crossed the line, against the winner. The reason comes from race control's message or the
stewards' document about that car. It stops when a penalty of the measured size has no such source, so no reason is ever guessed. For the website only: no score reads this file.
"""

import json
import re
import subprocess
import sys
import unicodedata
from datetime import date, timedelta
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
DATA = Path.home() / "f1data"
CONFIG = json.loads((ROOT / "configs" / "data.json").read_text(encoding="utf-8"))
# The words of race control or of the document's name, in plain words. The first one that fits is taken.
WORDS = [
    ("overtaking the safety car", "overtaking the safety car"), ("unnecessarily slowly", "driving too slowly behind the safety car"), ("overtaking under yellow", "overtaking under yellow flags"),
    ("slow under yellow", "not slowing down for yellow flags"), ("speeding", "driving too fast in the pit lane"),
    ("unsafe condition", "leaving the track several times and driving on with a damaged car"),
    ("gaining an advantage", "leaving the track and gaining an advantage"), ("track limits|multiple times", "leaving the track too often"), ("forcing", "forcing another car off the track"),
    ("collis|colliding", "causing a collision"), ("change of direction", "changing direction more than once while defending"), ("false start|prior to start", "moving before the start signal"),
    ("erratic", "driving erratically"),
]
OUT = {"illegal skid block wear": "the plank under the car was worn too thin", "car underweight": "the car was too light", "received outside assistance": "it was helped back onto the track"}


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, check=True).stdout.decode("utf-8")


def ascii_(s):
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()


def plain(text):
    low = text.lower().replace("-", " ")
    return next((said for k, said in WORDS if re.search(k, low)), None)


def seconds(x):
    if not x or not re.fullmatch(r"\+?[\d:.]+", x):
        return None
    return sum(float(p) * 60 ** i for i, p in enumerate(reversed(x.lstrip("+").split(":"))))


def penalties(messages, docs, number):
    """(seconds, reason) of every time penalty of one car, from race control and from the stewards' documents."""
    found = {}
    for m in messages:
        if q := re.search(rf"(\d+) SECOND TIME PENALTY FOR CAR {number} .*? - (.+)", m):
            found[int(q[1]), plain(q[2])] = "race control"
    for path, body in docs:
        if not re.search(rf"infringement-car-{number}-", path) or not re.search(r"Session Race\b", body):
            continue
        cut = body[body.find("Decision "):][:260]
        if q := re.search(r"(\d+)[ -]?seconds?", cut):
            found[int(q[1]), plain(Path(path).stem)] = "stewards"
        elif q := re.search(r"(\d+) Penalty Lap", cut):
            found["lap", plain(Path(path).stem)] = "stewards"
        elif re.search("drive.through|stop.and.go", cut, re.I):
            found[20 if re.search("drive.through", cut, re.I) else 30, plain(Path(path).stem)] = "stewards"
    return found


def fits(found, size):
    """The penalties that add up to the measured size, or nothing if there is not exactly one way."""
    ways = [w for n in (1, 2) for w in combinations([k for k in found if k[0] != "lap"], n) if sum(k[0] for k in w) == size]
    return ways[0] if len(ways) == 1 else None


def main():
    from f1ri import text as t
    site, first = (json.loads((ROOT / "configs" / f).read_text(encoding="utf-8")) for f in ("site/races.json", "replay_races.json"))
    listed = {r["id"]: r for r in [*site["races"], *first]}
    shown = json.loads((ROOT / "web" / "src" / "lib" / "races.json").read_text(encoding="utf-8"))
    road = json.loads(subprocess.run(["node", "tools/road.mjs", *[r["id"] for r in shown]], cwd=ROOT / "web", capture_output=True, check=True, text=True).stdout)
    docs_repo, sha = DATA / "repos" / "DDocs", CONFIG["repos"]["DDocs"]
    f1db, at = DATA / "f1db", CONFIG["f1db"]
    paths = git(docs_repo, "-c", "core.quotepath=off", "ls-tree", "-r", "--name-only", sha).splitlines()
    years = sorted({r["year"] for r in shown})
    days = {}
    for p in git(f1db, "ls-tree", "-r", "--name-only", at, "--", *[f"src/data/seasons/{y}/races" for y in years]).splitlines():
        if p.endswith("/race.yml"):
            days[re.search(r"^date: (\S+)", git(f1db, "cat-file", "blob", f"{at}:{p}"), re.M)[1]] = p.replace("race.yml", "race-results.yml")
    out = {}
    for r in shown:
        i, q, day = r["id"], road[r["id"]], date.fromisoformat(r["date"])
        name = next(days[d] for d in (str(day + timedelta(k)) for k in (0, 1, -1)) if d in days)
        rows = records(git(f1db, "cat-file", "blob", f"{at}:{name}"))
        code = {n: c for c, n in q["numbers"].items()}
        by = {code[x["driverNumber"]]: x for x in rows if x["driverNumber"] in code}
        where, laps = {c["code"]: k + 1 for k, c in enumerate(q["cars"])}, {c["code"]: c["laps"] for c in q["cars"]}
        state = {c["code"]: c["state"] for c in q["cars"]}
        won = next(c for c, x in by.items() if x["position"] == "1")
        event = t.event_key(r["year"], listed[i]["event"])
        film = json.loads((ROOT / "web" / "public" / "data" / "races" / f"{i}.json").read_text(encoding="utf-8"))
        mine = [p for p in paths if p.startswith(f"extracted/{r['year']}/") and "/infringement-car-" in p and p.endswith(".md") and ascii_(p.split("/")[2]) == event]
        reasons, moved = [], []
        for c, x in by.items():
            place = int(x["position"]) if x["position"].isdigit() else None
            if place is not None and place != where[c]:
                moved.append(dict(code=c, road=where[c], official=place))
            if x["position"] == "DSQ":
                why = OUT[x["reasonRetired"].lower()]
                reasons.append(dict(code=c, road=where[c], official=None, kind="disqualified", why=why))
                continue
            if place is None or place <= where[c]:
                continue
            docs = [(p, " ".join(git(docs_repo, "cat-file", "blob", f"{sha}:{p}").split())) for p in mine if f"-car-{q['numbers'][c]}-" in p]
            found = penalties([m["text"] for m in film["messages"]], docs, q["numbers"][c])
            base = dict(code=c, road=where[c], official=place)
            if x["laps"] and int(x["laps"]) < laps[c]:
                why = next(k[1] for k in found if k[0] == "lap")
                reasons.append(base | dict(kind="lap", laps=laps[c] - int(x["laps"]), driven=laps[c], why=why))
                continue
            size = None
            if (a := seconds(x.get("time"))) and laps[c] == laps[won]:
                size = round((a - seconds(by[won]["time"])) - (q["over"][c] - q["over"][won]), 1)
            elif x.get("timePenalty"):  # a lap down, so the official list gives no time
                size = float(x["timePenalty"])
            if size and size > 1:
                ways = fits(found, round(size))
                assert ways and all(w[1] for w in ways), (i, c, size, found)
                assert abs(size - round(size)) <= 0.2, (i, c, size)
                reasons.append(base | dict(kind="time", seconds=round(size), why=" and ".join(w[1] for w in ways)))
            elif not any(where[b] < where[c] and (by[b]["position"].isdigit() and int(by[b]["position"]) > place) for b in by) and state[c] in ("out", "no data"):
                reasons.append(base | dict(kind="stopped"))
        blamed = {x["code"] for x in reasons}
        lost = [m for m in moved if m["official"] > m["road"] and m["code"] not in blamed]
        assert not lost, (i, lost)
        if reasons:
            out[i] = dict(reasons=sorted(reasons, key=lambda x: x["road"]), others=sorted((m for m in moved if m["code"] not in blamed), key=lambda m: m["official"]))
            print(i, *[f"\n   {x}" for x in out[i]["reasons"]], f"\n   {len(out[i]['others'])} others moved")
    (ROOT / "web" / "src" / "lib" / "official.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    # The first car at the flag, with whom a page opens for someone who has not chosen a driver yet.
    first = {r["id"]: json.loads((ROOT / "web" / "public" / "data" / "races" / f"{r['id']}-turning.json").read_text(encoding="utf-8"))["winner"] for r in shown}
    (ROOT / "web" / "src" / "lib" / "winners.json").write_text(json.dumps(first, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(len(out), "of", len(shown), "races have a car whose official place differs")


def records(text):
    """A list of flat records of F1DB."""
    out = []
    for line in text.splitlines():
        if m := re.match(r"(- |  )(\w+):\s*(.*)$", line):
            if m[1] == "- ":
                out.append({})
            out[-1][m[2]] = m[3].strip().strip('"') or None
    return out


if __name__ == "__main__":
    main()
