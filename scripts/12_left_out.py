"""Count the cases the finder could not place, by outcome. Run only after the finder is frozen: nothing here feeds back into it."""

import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import gitstore as g

T = g.DATA / "tables"
f = pd.read_parquet(T / "found.parquet").merge(pd.read_parquet(T / "incidents.parquet", columns=["id", "year", "group"]), on="id")
f["group"] = f.group.fillna("no known outcome")
f["left_out"] = f.found.isna()


def count(d):
    return {k: dict(cases=len(v), left_out=int(v.left_out.sum())) for k, v in d.groupby("group")}


out = dict(all_2022_to_2025=count(f), scored_seasons_2024_2025=count(f[f.year >= 2024]),
           reasons={k: v.group.value_counts().to_dict() for k, v in f[f.left_out].groupby("why")})
(g.ROOT / "results" / "left_out.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
