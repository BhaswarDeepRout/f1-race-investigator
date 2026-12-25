"""Parse race control messages and decision documents into the same small vocabulary."""

import re
import unicodedata

# Checked in order; the first match wins. The same table reads notes and documents.
OFFENCES = [
    ("max_delta", r"maximum (delta|lap) ?time|delta time.{0,40}(document|instruction|event notes)|exceeded the maximum time|exceeded the .{0,20}time.?limit|maximum time (of|between|specified|from)"),
    ("pit_speed", r"speeding in (the )?pit|pit ?lane speed|exceeded the (pit ?lane )?speed limit|km/h"),
    ("unsafe_release", r"unsafe(ly)? release|released? (from .{0,30})?(in(to)? )?an? unsafe|releasing in unsafe"),
    ("unsafe_condition", r"unsafe condition"),
    ("impeding", r"imped"),
    ("safety_car", r"safety car|\bvsc\b|car lengths behind|minimum time set by"),
    ("red_flag", r"red flag"),
    ("yellow_flag", r"yellow"),
    ("blue_flag", r"blue flag"),
    ("forcing_off", r"forc\w+.{0,45}\boff\b|crowd"),
    ("collision", r"collision|collided|contact with car"),
    ("advantage", r"(gain\w*|lasting) (an? |any )?(lasting )?(sporting )?advantage|leaving the track and gain"),
    ("track_limits", r"track limits|left the track without a justifiable|leaving the track without a justifiable|leaving the track (on )?multiple"),
    ("start", r"false start|jump start|start(ing)? procedure|out of position|moving before|start signal|starting grid|grid (box|slot)|formation lap|moved before"),
    ("practice_start", r"practice start"),
    ("escape_road", r"escape road|rejoin\w*.{0,60}(bollard|instruction|director)|(bollard|polystyrene|block|board)s?.{0,60}(turn|rejoin)"),
    ("pit_line", r"(line|bollard).{0,30}pit (entry|exit)|pit (entry|exit).{0,40}(line|bollard)|crossed the (white )?line|solid white line"),
    ("moving", r"change of direction|weav|moving under brak|movement under brak|moved under brak|defend"),
    ("erratic", r"erratic|unnecessarily slow|dangerous|driving slowly|too slowly|unsafe manner|brake test"),
    ("rejoin", r"rejoin"),
    ("pit_procedure", r"fast lane|pit ?lane infring|resumption|leaving garage|pit ?lane.{0,20}clos"),
    ("weighing", r"weigh"),
    ("instructions", r"race directors?'?s?'? (instruction|note|event note)|event notes|follow.{0,30}instruction"),
]
CAR = re.compile(r"\b(\d{1,2}) ?\(([A-Z]{3})\)")
SANCTIONS = {"time_5", "time_10", "time_other", "drive_through_or_heavier", "grid", "reprimand",
             "warning", "fine", "lap_deleted"}


def norm(s) -> str:
    return re.sub(r"\s+", " ", str(s or "").replace("\ufffd", "-").replace("–", "-")).strip()


def offence_class(s: str) -> str | None:
    s = norm(s).lower()
    return next((name for name, pat in OFFENCES if re.search(pat, s)), None)


def slug(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def message_kind(msg: str) -> str | None:
    """What a race control message says about an incident."""
    m = norm(msg).upper()
    if "PENALTY SERVED" in m or "WARNING WILL" in m:
        return None
    if re.search(r"NO (FURTHER )?(INVESTIGATION|ACTION)|NO LASTING ADVANTAGE", m):
        return "no_action"
    if re.search(r"(TIME|THROUGH|GO|GRID|PLACE|POSITION) PENALTY FOR CARS? ", m):
        return "penalty"
    if re.search(r"REPRIMAND.{0,20} (FOR|TO) CAR", m):
        return "reprimand"
    if re.search(r"^(FIA STEWARDS: )?WARNING FOR CAR", m):
        return "warning"
    if "BLACK AND WHITE FLAG" in m:
        return "bw_flag"
    if re.search(r"INVESTIGATED AFTER", m):
        return "after"
    if re.search(r"UNDER INVESTIGATION|BEING INVESTIGATED", m):
        return "under_investigation"
    if re.search(r"\bNOTED\b", m):
        return "noted"
    return None


def message_outcome(msg: str) -> str | None:
    kind, m = message_kind(msg), norm(msg).upper()
    if kind == "no_action":
        return "none"
    if kind in ("reprimand", "warning"):
        return kind
    if kind == "penalty":
        if re.search(r"DRIVE.?THROUGH|STOP", m):
            return "drive_through_or_heavier"
        if re.search(r"GRID|PLACE|POSITION", m):
            return "grid"
        sec = re.search(r"(\d+) SECOND", m)
        return {"5": "time_5", "10": "time_10"}.get(sec[1] if sec else "", "time_other")
    return None


def note_has_outcome(msg: str) -> bool:
    """True when the note itself already gives the result, so it can never be a model input."""
    return bool(re.search(r"NO (FURTHER )?(INVESTIGATION|ACTION)|NO LASTING ADV|PENALTY|REPRIMAND|REVIEWED", norm(msg).upper()))


def cars_in(msg: str) -> tuple[int, ...]:
    return tuple(sorted({int(n) for n, _ in CAR.findall(msg)}))


def turns_in(msg: str) -> tuple[int, ...]:
    m = norm(msg).upper()
    out = set()
    for a, b in re.findall(r"TURNS? ?(\d{1,2})(?: ?(?:-|TO|AND|&|/) ?(?:TURN )?(\d{1,2})\b(?! ?\())?", m):
        lo, hi = int(a), int(b or a)
        out |= set(range(lo, hi + 1)) if lo <= hi <= lo + 6 else {lo, hi}
    return tuple(sorted(out))


def lap_in(msg: str) -> int | None:
    m = re.search(r"\bLAP ?(\d{1,2})\b", norm(msg).upper())
    return int(m[1]) if m else None


def message_offence(msg: str) -> str | None:
    """Stated offence: the part after the first ' - ' that is not a status phrase."""
    m = CAR.sub("", norm(msg).upper())
    if " IMPEDING " in m:
        return "impeding"
    tail = re.split(r"\s-\s?(?=[A-Z0-9])", m, maxsplit=1)
    return offence_class(tail[1]) if len(tail) > 1 else None


def stated_offence(msg: str) -> str:
    """Offence wording of a note, or '' when it gives none."""
    m = re.search(r"\bNOTED\s*-\s*(.+)$", norm(msg).upper())
    return "" if not m or note_has_outcome(msg) else m[1].strip()


def session_name(s) -> str | None:
    s = norm(s).lower()[:40]
    if "recon" in s or "pre-" in s or "before" in s:
        return "Race"
    for pat, name in ((r"sprint shootout", "Sprint Shootout"), (r"sprint qual", "Sprint Qualifying"),
                      (r"sprint", "Sprint"), (r"qualifying", "Qualifying"), (r"practice (session )?1|p1", "Practice 1"),
                      (r"practice (session )?2", "Practice 2"), (r"practice (session )?3", "Practice 3"), (r"^race", "Race")):
        if re.search(pat, s):
            return name
    return None


def document_outcome(decision) -> str | None:
    """Exact outcome from the decision line of an FIA document. None when unclear."""
    s = norm(decision).lower()
    if not s:
        return None
    s = re.sub(r"^five sec", "5 sec", re.sub(r"^ten sec", "10 sec", s))
    if re.match(r"(the stewards )?(determine\w* )?(to )?(take )?no (further )?(action|penalty|investigation)", s):
        return "none"
    if re.search(r"disqualif|drive[\s-]*through|stop[\s/-]*(and[\s/-]*)?go", s):
        return "drive_through_or_heavier"
    if re.search(r"grid|back of the|pit ?lane start|start.{0,25}from the pit", s):
        return "grid"
    sec = re.search(r"(\d+)[\s-]*sec", s)
    if sec:
        return {"5": "time_5", "10": "time_10"}.get(sec[1], "time_other")
    if re.search(r"delet|disallow|cancel", s):
        return "lap_deleted"
    if "reprimand" in s:
        return "reprimand"
    if re.search(r"\bfined?\b|€|\beur", s):
        return "fine"
    if re.search(r"warning|warned", s):
        return "warning"
    if re.search(r"no (further )?(action|penalty)", s):
        return "none"
    return None


def outcome_group(outcome: str | None) -> str | None:
    if outcome is None:
        return None
    return "no penalty" if outcome == "none" else "penalty"


EVENT_ALIASES = {"mexican-grand-prix": "mexico-city-grand-prix", "saudi-arabia-grand-prix": "saudi-arabian-grand-prix",
                 "brazilian-grand-prix": "sao-paulo-grand-prix"}


def event_key(year: int, name: str) -> str:
    """One name per event: documents and race control folders spell a few differently."""
    s = slug(name.replace("-", " "))
    if "70th-anniversary" in s:
        return "70th-anniversary-grand-prix"
    return EVENT_ALIASES.get(s, s) if year >= 2021 else s
