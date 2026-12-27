"""The parts that teams declared for a race weekend, from the FIA's car presentation documents. Only the short name of each part is read; the teams' own descriptions stay where they are."""

import re

TEAMS = {"red bull": "Red Bull Racing", "racing bulls": "Racing Bulls", "visa cash app": "Racing Bulls", "cash app rb": "Racing Bulls",
         "mclaren": "McLaren", "ferrari": "Ferrari", "mercedes": "Mercedes",
         "aston martin": "Aston Martin", "alpine": "Alpine",
         "haas": "Haas F1 Team", "williams": "Williams", "sauber": "Kick Sauber", "stake": "Kick Sauber"}
NONE = re.compile(r"\bno (?:new )?(?:updates?|parts|upgrades?|components?)\b|\bno\b[^|\n]{0,30}\b(?:submi|updat)", re.I)


def team_in(line: str) -> str | None:
    """A heading that is only a team's name."""
    low = re.sub(r"[*#_\\]", "", line).strip().lower()
    low = re.sub(r"^car presentation.*?(?:grand prix|gp)\b", "", low).strip()  # some documents put both on one line
    if not low or len(low) > 60 or "|" in low or low.endswith("."):
        return None
    hit = [v for k, v in TEAMS.items() if k in low]
    return ("Racing Bulls" if "Racing Bulls" in hit else hit[0]) if hit else None


def short(name: str) -> str:
    """One way of writing each part: "Rear wing" and "Rear Wing" are the same."""
    name = name.title().replace(" / ", "/")
    return {"Mirrors": "Mirror", "Floor Fence": "Floor Fences", "Sidepods": "Sidepod"}.get(name, name)


def declared(text: str) -> dict[str, list[str] | None]:
    """Team -> short names of the parts it declared. An empty list means that the team said it had none, None that its page could not be read."""
    out: dict[str, list[str] | None] = {}
    team, column = None, None
    for line in text.split("\n"):
        t = team_in(line)
        if t and "mercedes" not in line.lower() or t == "Mercedes" and not any(k in line.lower() for k in ("aston", "mclaren", "williams")):
            team, column = t, None
            out.setdefault(team, None)
            continue
        if team is None:
            continue
        if line.startswith("|"):
            cells = [re.sub(r"[*_]|<br>", " ", c).strip() for c in line.strip().strip("|").split("|")]
            low = [c.lower() for c in cells]
            if column is None:
                column = next((i for i, c in enumerate(low) if "component" in c or "updated" in c and "part" in c), None)
                continue
            if column is not None and set(line) - set("|-: ") and column < len(cells):
                name = re.sub(r"\s+", " ", cells[column])
                if name and len(name) <= 60 and not NONE.search(name) and "component" not in name.lower():
                    out[team] = [*(out[team] or []), short(name)]
                elif name and NONE.search(name):
                    out[team] = out[team] or []
        elif NONE.search(line) and out[team] is None:
            out[team] = []
    return out
