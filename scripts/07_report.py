"""Counts by season and outcome, and who is missing from the table."""

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import gitstore as g
from f1ri import text as t

T, RES = g.DATA / "tables", g.ROOT / "results"
df, docs, rcm = (pd.read_parquet(T / f"{n}.parquet") for n in ("incidents", "docs", "rcm"))
n = df[df.noted]
exact = ["none", "time_5", "time_10", "time_other", "drive_through_or_heavier", "grid", "reprimand", "warning", "fine", "lap_deleted"]
counts = pd.crosstab(n.year, n.group.fillna("unlinked"))[["no penalty", "penalty", "unlinked"]]
counts.insert(0, "noted", counts.sum(axis=1))
counts["linked %"] = (100 * (1 - counts.unlinked / counts.noted)).round(1)
two = n[(n.n_cars == 2) & n.session.isin(["Race", "Sprint"]) & ~n.note_has_outcome]
counts["two-car: no penalty"] = two[two.group == "no penalty"].groupby("year").size()
counts["two-car: penalty"] = two[two.group == "penalty"].groupby("year").size()
counts = counts.join(pd.crosstab(n.year, n.outcome).reindex(columns=exact, fill_value=0))
counts.to_csv(RES / "incident_counts.csv")
print(counts.T.to_string())

never = df[~df.noted & (df.n_cars > 0)]
races = {(y, t.event_key(y, e)) for y, e in zip(rcm.year, rcm.event)}
off_track = {"pit_speed", "weighing", "unsafe_condition", "pit_procedure", "instructions"}
docs["key"] = [t.event_key(y, e) for y, e in zip(docs.year, docs.event_slug)]
d = docs[docs.outcome.notna() & docs.offence_class.notna() & ~docs.offence_class.isin(off_track) & docs.car.notna()]
d = d[[k in races for k in zip(d.year, d.key)]]
with_note = set(json.loads((T / "docs_with_note.json").read_text()))
d = d.assign(noted=d.path.isin(with_note))
missing = pd.DataFrame({
    "investigated or punished in race control, never noted": never.groupby("year").size(),
    "of these, punished": never[never.group == "penalty"].groupby("year").size(),
    "on-track documents": d.groupby("year").size(),
    "of these, no matching note": d[~d.noted].groupby("year").size(),
    "noted, no known outcome": n[n.group.isna()].groupby("year").size(),
    "noted but the result is inside the note": n[n.note_has_outcome].groupby("year").size(),
}).fillna(0).astype(int)
missing.to_csv(RES / "missing_cases.csv")
print(missing.T.to_string())
u = n[n.group.isna()]
why = dict(last_message=u.status.fillna("nothing after the note").value_counts().to_dict(),
           offence=u.offence.fillna("none stated").value_counts().head(8).to_dict(),
           offence_of_unnoted_documents=d[~d.noted & (d.year >= 2022)].offence_class.value_counts().head(8).to_dict(),
           events_without_documents=sorted(f"{y} {k}" for y, k in races - set(zip(docs.year, docs.key)) if "testing" not in k))
(RES / "missing_reasons.json").write_text(json.dumps(why, indent=1))
print(json.dumps(why, indent=1))
