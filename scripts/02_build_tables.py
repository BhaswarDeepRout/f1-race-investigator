"""Turn the small files into local Parquet tables: race control messages, sessions, decisions."""

import json
import re
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import gitstore as g
from f1ri import places
from f1ri import text as t

OUT = g.DATA / "tables"
OUT.mkdir(parents=True, exist_ok=True)
rcm, sessions = [], []
for y in range(2018, g.LAST + 1):
    files = g.tree(str(y))
    want = {p: b for p, b in files.items() if p.endswith(("/rcm.json", "/session_info.json"))}
    for path, body in g.read_many(str(y), want):
        event, session, name = path.split("/")
        d = json.loads(body)
        if name == "session_info.json":
            info = d["session_info"]
            at = (info.get("Meeting") or {}).get("Circuit") or {}
            sessions.append(dict(year=y, event=event, session=session, t0=d["t0_date"], offset=info["GmtOffset"],
                                 start_local=info["StartDate"], end_local=info["EndDate"], total_laps=d["total_laps"],
                                 circuit=at.get("Key"), circuit_name=at.get("ShortName")))
        else:
            for i, (tm, msg, lap) in enumerate(zip(d["time"], d["msg"], d["lap"], strict=True)):
                rcm.append(dict(year=y, event=event, session=session, i=i, time=tm, msg=msg or "",
                                lap=None if lap in (None, "None") else int(lap)))
rcm, sessions = pd.DataFrame(rcm), pd.DataFrame(sessions)
rcm["time"] = pd.to_datetime(rcm["time"])
sessions["offset_h"] = pd.to_timedelta(sessions["offset"].str.replace(r"^(-?)(\d+:\d+:\d+)$", r"\1\2", regex=True)).dt.total_seconds() / 3600
rcm.to_parquet(OUT / "rcm.parquet")
sessions.to_parquet(OUT / "sessions.parquet")

docs, meant = [], {}
files = {p: b for p, b in g.tree("DDocs").items() if (m := re.match(r"extracted/(20\d\d)/.*\.json$", p)) and 2018 <= int(m[1]) <= g.LAST}
for path, body in g.read_many("DDocs", files):
    d = json.loads(body)
    if not isinstance(d, dict) or d.get("doc_type") not in ("decision", "infringement", "offence"):
        continue
    fact, title, off = (t.norm(d.get(k)) for k in ("fact", "title", "offence"))
    tm = re.match(r"(\d{1,2}):(\d{2})", t.norm(d.get("incident_time")))
    docs.append(dict(year=d["year"], event_slug=d["event_slug"], path=path, title=title, date=d.get("date"),
                     issued=d.get("time"), car=d.get("car_number"), session=t.session_name(d.get("session")), fact=fact, offence=off,
                     decision=t.norm(d.get("decision")), reason=t.norm(d.get("reason")),
                     incident_min=int(tm[1]) * 60 + int(tm[2]) if tm else None,
                     offence_class=t.offence_class(fact) or t.offence_class(title) or t.offence_class(off),
                     outcome=t.document_outcome(d.get("decision"))))
docs = pd.DataFrame(docs)
docs["car"] = pd.to_numeric(docs["car"], errors="coerce").astype("Int64")
for slug, q in docs[(docs.year == g.LAST) & ~docs.event_slug.str.contains("test")].groupby("event_slug"):  # a race that the documents spell in another way
    said = pd.to_datetime(q.date, errors="coerce").dropna().sort_values()
    meant[slug] = places.named(g.LAST, said.iloc[len(said) // 2] if len(said) else None, t.event_key(g.LAST, slug))
    if meant[slug] != t.event_key(g.LAST, slug):
        docs.loc[q.index, "event_slug"] = meant[slug]
(OUT / "race_names.json").write_text(json.dumps(meant, indent=1, ensure_ascii=False), encoding="utf-8")
docs.to_parquet(OUT / "docs.parquet")
print(len(rcm), "messages,", len(sessions), "sessions,", len(docs), "decision documents")
print("documents with an outcome:", int(docs.outcome.notna().sum()), "| with fact:", int((docs.fact != "").sum()))
