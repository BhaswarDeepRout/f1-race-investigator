"""Build the incident table and link outcomes. Seasons up to 2025 only."""

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import gitstore as g
from f1ri import incidents as inc
from f1ri import text as t

T = g.DATA / "tables"
rcm, ses, docs = (pd.read_parquet(T / f"{n}.parquet") for n in ("rcm", "sessions", "docs"))
assert max(rcm.year.max(), docs.year.max()) <= 2025, "2026 is locked"
rcm = rcm[~rcm.event.str.contains("Testing")]
offset = {(s.year, s.event, s.session): s.offset_h for s in ses.itertuples()}
docs["key"] = [t.event_key(y, e) for y, e in zip(docs.year, docs.event_slug)]
docs = docs.astype({"outcome": object, "offence_class": object, "session": object}).where(docs.notna(), None)
by_event = {k: list(v.itertuples()) for k, v in docs.groupby(["year", "key"])}

rows, ambiguous, conflicts, agree, seen_docs = [], 0, [], 0, set()
for (y, ev, se), grp in rcm.sort_values(["time", "i"], kind="stable").groupby(["year", "event", "session"], sort=True):
    incs, amb = inc.build_session(list(grp.itertuples()))
    ambiguous += amb
    from_docs = inc.link_docs(incs, by_event.get((y, t.event_key(y, ev)), []), offset[(y, ev, se)])
    here = by_event.get((y, t.event_key(y, ev)), [])
    for c in incs:
        if c.noted and c.cars:
            seen_docs |= {d.path for d, _, _ in inc.match_docs(c, here, offset[(y, ev, se)])}
            seen_docs |= {d.path for d in inc.match_close(c, here, offset[(y, ev, se)])}
    for k, c in enumerate(incs):
        r, d = c.result(), from_docs.get(k)
        dr = d["outcome"] if d else None
        source = "race control" if r else f"document (pass {d['tier']})" if dr else None
        if r and dr:
            if t.outcome_group(r) == t.outcome_group(dr):
                agree += 1
            elif r != "none" and not {x.car for x in d["docs"]} & {k for k, v in c.car_outcome.items() if v != "none"}:
                pass  # one car was penalised and a document clears the other: the incident led to a penalty
            else:
                conflicts.append(dict(year=y, event=ev, session=se, note=c.note, race_control=c.outcome_text, document=d["docs"][0].path))
                r, dr, source = None, None, None
        out = r or dr
        has = t.note_has_outcome(c.note)
        rows.append(dict(
            id=f"{y}-{t.event_key(y, ev)}-{t.slug(se)}-{c.i}", year=y, event=ev, session=se, noted=c.noted, note_time=c.note_time,
            lap=c.lap_text if c.lap_text is not None else c.lap, turns=list(sorted(c.turns)), cars=list(sorted(c.cars)),
            n_cars=len(c.cars), offence=t.message_offence(c.note), offence_text=t.stated_offence(c.note), note=c.note,
            note_has_outcome=has, n_notes=c.n_notes, status=c.status[-1] if c.status else None, outcome=out,
            group=t.outcome_group(out), source=source,
            rcm_text=" || ".join(c.outcome_text), rcm_time=c.outcome_time,
            doc_path=d["docs"][0].path if d and source else None,
            doc_text=" | ".join([d["docs"][0].title, d["docs"][0].fact, d["docs"][0].decision]) if d and source else None))
df = pd.DataFrame(rows)
df.to_parquet(T / "incidents.parquet")
n = df[df.noted]
summary = dict(ambiguous_messages=ambiguous, both_sources_agree=agree, both_sources_conflict=len(conflicts))
(g.ROOT / "results" / "linking.json").write_text(json.dumps(summary, indent=1))
(T / "docs_with_note.json").write_text(json.dumps(sorted(seen_docs)))
(T / "conflicts.json").write_text(json.dumps(conflicts, indent=1))
print(summary)
print(pd.crosstab(n.year, n.group.fillna("unlinked"), margins=True))
print(n.source.value_counts(dropna=False).to_dict())
