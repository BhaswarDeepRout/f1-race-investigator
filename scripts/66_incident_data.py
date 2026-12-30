"""The files behind the five incident pages.

    python scripts/66_incident_data.py links   asks fia.com once which of its documents exist under their usual address, and saves the list to f1data/tables/fia_links.json
    python scripts/66_incident_data.py         writes web/public/data/races/<race>-stewards.json, -limits.json, -mistakes.json and -slow.json

No text from an FIA document is ever written: only car numbers, turns, the kind of offence, the outcome and a link.
"""

import json
import re
import sys
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import faults as F
from f1ri import gitstore as g
from f1ri import laps as L
from f1ri import looks as K
from f1ri import mistakes as M
from f1ri import slow as S
from f1ri import steward as W
from f1ri import text as t
from f1ri.places import known_as

T, OUT, LINKS = g.DATA / "tables", g.ROOT / "web" / "public" / "data" / "races", g.DATA / "tables" / "fia_links.json"
BINS, AROUND = 40, 30  # parts of the lap in which the loss is given; places of 8 m on each side of a possible mistake
SHOWN = dict(closest="closest_m", swapped="order_changed", gap="gap_before_s", faster="speed_difference")


def tidy(x, d=3):
    if isinstance(x, dict):
        return {k: tidy(v, d) for k, v in x.items()}
    if isinstance(x, (list, tuple, np.ndarray)):
        return [tidy(v, d) for v in x]
    if isinstance(x, (bool, np.bool_)):
        return bool(x)
    if isinstance(x, (float, np.floating)):
        return round(float(x), d) if np.isfinite(x) else None
    return int(x) if isinstance(x, np.integer) else x


def write(race, what, data, d=3):
    (OUT / f"{race}-{what}.json").write_text(json.dumps(tidy(data, d), ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8", newline="\n")


def cases():
    """Every case, with the document about the punished car. One note can lead to two documents: one clears a car, the other punishes the other one."""
    x, docs = W.table(pd.read_parquet(T / "incidents.parquet"), pd.read_parquet(T / "features.parquet")), pd.read_parquet(T / "docs.parquet")
    by = docs.set_index("path")
    for r in x[(x.penalty == 1) & x.doc_path.notna()].itertuples():
        d, who = by.loc[r.doc_path], W.penalised(r.cars, r.rcm_text, None)
        if d.outcome == "none" and len(who) == 1:
            better = docs[(docs.year == d.year) & (docs.event_slug == d.event_slug) & (docs.session == d.session) & (docs.car == who[0]) & (docs.outcome == r.outcome)
                          & (docs.incident_min == d.incident_min)]
            x.at[r.Index, "doc_path"] = better.path.iloc[0] if len(better) == 1 else None
    return x


def app():
    return [(r["id"], r["year"], t.event_key(r["year"], r["event"])) for r in L.races("replay_races")]


def similar_of(x, year, key):
    scale = W.scales(x[x.year < year])
    return {r.id: W.similar(r, x, scale) for r in x[x.weekend == f"{year} {key}"].itertuples()}


def exists(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD", headers={"User-Agent": "Mozilla/5.0"}), timeout=20) as r:
            return r.status == 200 and "pdf" in r.headers.get("Content-Type", "")
    except (urllib.error.URLError, TimeoutError, ConnectionError):
        return False


def addresses(year, event, title):
    """The two ways in which fia.com has named its documents since 2022."""
    name = f"{year} {event} - {title}"
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    slug = re.sub(r"_+", "_", re.sub(r"[^a-z0-9\-_]", "", plain.lower().replace(" ", "_")))
    base = "https://www.fia.com"
    return [f"{base}/system/files/decision-document/{slug}.pdf", f"{base}/sites/default/files/decision-document/{urllib.parse.quote(name)}.pdf",
            f"{base}/sites/default/files/decision-document/{urllib.parse.quote(plain)}.pdf"]


def needed():
    x, need = cases(), set()
    for _, year, key in app():
        near = similar_of(x, year, key)
        need |= set(x[x.weekend == f"{year} {key}"].doc_path.dropna()) | {p for q in near.values() for p in q.doc_path.dropna()}
    return need


def find_links(need):
    known = json.loads(LINKS.read_text(encoding="utf-8")) if LINKS.exists() else {}
    need -= set(known)
    tree = g.tree("DDocs")
    lists = {p: tree[p] for p in {f"documents/{'/'.join(q.split('/')[1:3])}/index.json" for q in need} if p in tree}
    g.fetch("DDocs", list(lists.values()))
    titles = {d["f"].replace("\\", "/"): d["t"] for _, b in g.read_many("DDocs", lists) for d in json.loads(b)}

    def one(path):
        pdf = path.replace("extracted/", "documents/").rsplit(".", 1)[0] + ".pdf"
        year, event = path.split("/")[1:3]
        title = titles.get(pdf)
        words = " ".join(w.capitalize() for w in event.split("-"))
        event = words.replace("De La", "de la")
        url = next((u for u in addresses(year, event, title) if exists(u)), None) if title else None
        return path, url or f"https://github.com/TracingInsights/DDocs/blob/{g.CONFIG['repos']['DDocs']}/{urllib.parse.quote(pdf)}", url is not None

    with ThreadPoolExecutor(4) as ex:
        done = list(ex.map(one, sorted(need)))
    LINKS.write_text(json.dumps(known | {p: dict(url=u, official=ok) for p, u, ok in done}, indent=1, ensure_ascii=False), encoding="utf-8")
    print(len(done), "documents,", sum(ok for *_, ok in done), "found on fia.com")
    print([p for p, _, ok in done if not ok][:12])


def stewards(x, links, numbers, about, race, year, key):
    file = json.loads((OUT / f"{race}.json").read_text(encoding="utf-8"))
    corners = {c["name"]: c["at"] for c in json.loads((OUT.parent / "circuits" / f"{race}.json").read_text(encoding="utf-8"))["corners"]}
    past, near = x[x.year < year], similar_of(x, year, key)

    def codes(r, cars=None):
        who = numbers.get((r.year, r.key), {})
        return [dict(n=int(c), code=who.get(int(c))) for c in (r.cars if cars is None else cars)]

    def who(r):
        """The punished cars, for a penalty in an incident with more than one car."""
        return dict(who=codes(r, W.penalised(r.cars, r.rcm_text, about.get(r.doc_path)))) if r.penalty and len(r.cars) > 1 else {}

    def doc(r):
        q = links.get(r.doc_path) if isinstance(r.doc_path, str) else None
        return dict(link=q["url"], official=q["official"]) if q else {}

    out = []
    for r in x[x.weekend == f"{year} {key}"].itertuples():
        p, n = W.usual(past, [r.offence])
        older = x[(x.note_time < r.note_time) & (x.weekend != r.weekend) & (x.offence == r.offence)]
        said = [m["at"] for m in file["messages"] if r.session == "Race" and m["text"].split(" NOTED")[0] == r.note.split(" NOTED")[0]]
        turn = str(r.turns[0]) if len(r.turns) else None
        facts = {k: getattr(r, c) for k, c in SHOWN.items()} if np.isfinite(r.closest_m) else None
        out.append(dict(id=r.id, session=r.session, lap=int(r.lap) if np.isfinite(r.lap) else None, turn=turn, at=corners.get(turn), cars=codes(r), offence=r.offence,
                        chance=float(p[0]), known=int(n[0]),
                        known_penalties=int(past[past.offence == r.offence].penalty.sum()), older=len(older), older_penalties=int(older.penalty.sum()),
                        facts=facts, penalty=bool(r.penalty), outcome=r.outcome,
                        t=round(said[0]) if said else None, **who(r), **doc(r),
                        similar=[dict(year=int(q.year), event=q.event, session=q.session, lap=int(q.lap) if np.isfinite(q.lap) else None, turn=str(q.turns[0]) if len(q.turns) else None,
                                      cars=codes(q),
                                      penalty=bool(q.penalty), outcome=q.outcome, seen=bool(np.isfinite(q.closest_m)), **who(q), **doc(q)) for q in near[r.id].itertuples()]))
    write(race, "stewards", dict(first=W.FIRST, before=year, average=float(past.penalty.mean()), past=len(past), hold=W.HOLD, unsure=[0.4, 0.6], nearest=W.NEAREST, cases=out))
    return len(out)


def of_another_series(d):
    """After a practice session the feed can go on with another series, such as Formula 3 in Italy 2025.
    In practice, whatever comes after the pit exit opens again behind the chequered flag is not Formula 1."""
    rcm = pd.read_parquet(T / "rcm.parquet", columns=["year", "event", "session", "time", "msg"])
    rcm, began = rcm[rcm.session.str.startswith("Practice")], {}
    for k, q in rcm.assign(time=pd.to_datetime(rcm.time)).sort_values("time").groupby(["year", "event", "session"]):
        flag = q.time[q.msg.str.contains("CHEQUERED FLAG", case=False)]
        again = q.time[(q.time > flag.iloc[0]) & q.msg.str.contains("PIT EXIT OPEN", case=False)] if len(flag) else flag
        if len(again):
            began[k] = again.iloc[0]
    return pd.Series([r.at >= began.get((r.year, r.event, r.session), pd.Timestamp.max) for r in d[["year", "event", "session", "at"]].itertuples()], index=d.index)


def limits(race, year, key):
    d = pd.read_parquet(T / "deleted.parquet")
    d = d[~of_another_series(d)]
    since = {"abu-dhabi-grand-prix": 2021}.get(key, 2020)  # another layout before, with other turn numbers
    same = ((d.year == year) & (d.key == key)) | ((d.year < year) & (d.key == known_as(year, key)))  # turn numbers of the same circuit only
    here = d[same & (d.year <= year) & (d.year >= since)].sort_values("at", kind="stable")
    now = here[here.year == year]
    known = lambda v: None if pd.isna(v) else str(int(v)) if isinstance(v, float) else str(v)  # noqa: E731
    write(race, "limits", dict(laps=[dict(session=r.session, code=r.code, turn=known(r.turn), time=r.time) for r in now.itertuples()], since=since,
                               years={int(y): {str(k): int(v) for k, v in q.turn.map(known).fillna("not named").value_counts().sort_index().items()} for y, q in here.groupby("year")}))
    return len(now)


def slow_and_mistakes(race):
    f = S.Full(race)
    rule, check = (json.loads((g.ROOT / "results" / n).read_text(encoding="utf-8")) for n in ("round2_mistakes_choice.json", "mistake_check_2.json"))
    rule, rows, found = rule["rule"], list(M.racing(f, ("clear", "yellow") if rule["rule"]["yellow"] else ("clear",)).itertuples()), []
    for r in rows:
        q = M.measured(f, r)
        if q is None or not M.passes(q, rule):
            continue
        _, now, u = M.lost_at(f, r.drv, r.lap, r.time, r.loss, r.good)
        c = round(q["at"] * len(now))
        i = np.arange(c - AROUND, c + AROUND + 1) % len(now)
        found.append(dict(code=r.drv, lap=int(r.lap), corner=q["corner"], at=q["at"], lost=q["lost"], loss=float(r.loss), next=q["next"], slowest=q["slowest"],
                          way_out=q["way_out"], later=q["later"], kind=M.reading(q), clear=M.strength(q, rule), yellow=r.flag == "yellow",
                          compound=r.compound[0], now=[round(float(v)) if np.isfinite(v) else None for v in now[i, 0]], usual=[round(float(v)) if np.isfinite(v) else None for v in u[i, 0]]))
    mine = M.alone(found)
    write(race, "mistakes", dict(searched=len(rows), step=f.step, before=M.BEFORE, after=M.AFTER, together=len(found) - len(mine), cars=M.TOGETHER,
                                 limits={k: rule[k] for k in ("lost", "times")}, known=check["held_out"], laps=sorted(mine, key=lambda v: -v["clear"])))
    slow = []
    for r, x, can, info in F.real_laps(f, f.table, f.rain):
        where = [float(v.sum()) for v in np.array_split(info["lost"], BINS)] if info["lost"] is not None else None
        slow.append(dict(code=r.drv, lap=int(r.lap), loss=float(r.loss), x=x, can=[int(v) for v in can], facts=F.facts_of(r, info),
                         out=np.flatnonzero(K.left_out(np.array([r.life], float), np.array([info["good_age"]], float))[0]),
                         where=where))
    write(race, "slow", dict(slow=F.SLOW, checks=F.CHECKS, causes=F.CAUSES, opening=F.START, laps=slow), 2)
    return race, len(found), len(slow)


if __name__ == "__main__":
    if sys.argv[1:] == ["links"]:
        find_links(needed())
        sys.exit()
    laps = pd.read_parquet(g.DATA / "shared" / "laps.parquet", columns=["year", "event", "drv", "dNum"]).drop_duplicates()
    numbers = {k: {int(a): b for a, b in zip(q.dNum, q.drv)} for k, q in laps.groupby(["year", "event"])}
    x, links = cases(), json.loads(LINKS.read_text(encoding="utf-8"))
    about = pd.read_parquet(T / "docs.parquet", columns=["path", "car"]).set_index("path").car.to_dict()
    for race, year, key in app():
        print(race, stewards(x, links, numbers, about, race, year, key), "incidents,", limits(race, year, key), "deleted laps")
    with ProcessPoolExecutor(3) as ex:
        for r in ex.map(slow_and_mistakes, [a[0] for a in app()]):
            print(*r)
