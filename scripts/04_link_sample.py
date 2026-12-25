"""Draw 60 random links with both source texts for reading by hand. Usage: 04_link_sample.py <round>"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import gitstore as g

rnd = int(sys.argv[1])
df = pd.read_parquet(g.DATA / "tables" / "incidents.parquet")
pool = df[df.noted & df.group.notna() & ~df.note_has_outcome]
for r in range(1, rnd):  # never re-read a link from an earlier round
    pool = pool[~pool.id.isin(pd.read_csv(g.DATA / "tables" / f"link_sample_{r}.csv").id)]
s = pool.sample(60, random_state=100 + rnd).sort_values("id")
s["outcome_source_text"] = s.apply(lambda r: r.rcm_text if r.source == "race control" else r.doc_text, axis=1)
s[["id", "source", "note_time", "lap", "note", "outcome", "group", "outcome_source_text", "rcm_time", "doc_path"]].to_csv(
    g.DATA / "tables" / f"link_sample_{rnd}.csv", index=False)
for k, r in enumerate(s.itertuples(), 1):
    print(f"\n{k}. {r.id} [{r.source}] lap {r.lap} {r.note_time:%H:%M:%S} -> {r.rcm_time if r.source == 'race control' else ''}\n"
          f"   NOTE: {r.note}\n   {r.outcome}: {r.outcome_source_text}")
