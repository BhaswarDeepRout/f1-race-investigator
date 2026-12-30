"""Which parts each team declared at each race of 2024 and 2025: team, date, short names and a link to the FIA's document. Kept in f1data/shared/season_parts.json. No other text is kept.

    python scripts/92_declared_parts.py links   also asks fia.com once which of the documents exist under their usual address
"""

import importlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from f1ri import gitstore as g
from f1ri import parts as Q
from f1ri import text as t

OUT = g.DATA / "shared" / "season_parts.json"

if __name__ == "__main__":
    tree = g.tree("DDocs")
    docs = {p: b for p, b in tree.items() if p < f"extracted/{g.LAST + 1}" and re.fullmatch(r"extracted/202[4-9]/[^/]+/car-presentation-submissions\.md", p)}  # later ones only once they are open
    g.fetch("DDocs", list(docs.values()))
    if sys.argv[1:] == ["links"]:
        importlib.import_module("66_incident_data").find_links(set(docs))
    links = json.loads((g.DATA / "tables" / "fia_links.json").read_text(encoding="utf-8"))
    out = {}
    for p, body in g.read_many("DDocs", docs):
        y = int(p.split("/")[1])
        q = links.get(p)
        out[f"{y}/{t.event_key(y, p.split('/')[2])}"] = dict(link=q["url"] if q else None, official=bool(q and q["official"]), teams=Q.declared(body.decode("utf-8")))
    OUT.write_text(json.dumps(dict(sorted(out.items())), indent=1, ensure_ascii=False), encoding="utf-8")
    bad = [(k, c) for k, v in out.items() for c, x in v["teams"].items() if x is None] + [k for k, v in out.items() if len(v["teams"]) != 10]
    print(len(out), "races,", sum(len(x or []) for v in out.values() for x in v["teams"].values()), "parts,", sum(v["official"] for v in out.values()), "links to fia.com, not read:", bad)
