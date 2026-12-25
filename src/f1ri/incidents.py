"""One row per noted incident, linked to its outcome only when the match is unambiguous."""

import re
from dataclasses import dataclass, field

import pandas as pd

from . import text as t

# Offences that stewards often rename while they look at the same event.
RELATED = [{"collision", "forcing_off", "erratic", "moving", "rejoin"}, {"advantage", "track_limits", "forcing_off"},
           {"safety_car", "erratic"}, {"instructions", "escape_road", "pit_line", "practice_start", "max_delta", "pit_procedure", "rejoin"},
           {"start", "practice_start"}, {"unsafe_release", "unsafe_condition"}]
# Each car is judged on its own, so one car's result says nothing about the others.
PER_CAR = {"max_delta", "yellow_flag", "red_flag", "track_limits", "pit_speed", "safety_car", "escape_road", "instructions",
           "practice_start", "pit_line", "start", "pit_procedure", "weighing", "blue_flag", "unsafe_condition"}
DOC_BEFORE, DOC_AFTER, DOC_AFTER_EXACT = 1.5, 20.0, 45.0  # minutes from incident to note, measured first
CLOSE_AFTER = 8.0


def related(a: str | None, b: str | None) -> bool:
    return a == b or any(a in g and b in g for g in RELATED)


@dataclass
class Incident:
    year: int
    event: str
    session: str
    note_time: pd.Timestamp
    note: str
    i: int
    lap: int | None
    noted: bool
    cars: frozenset
    turns: frozenset
    lap_text: int | None
    offences: set = field(default_factory=set)
    status: list = field(default_factory=list)
    last_time: pd.Timestamp | None = None
    car_outcome: dict = field(default_factory=dict)
    outcome_text: list = field(default_factory=list)
    outcome_time: pd.Timestamp | None = None
    n_notes: int = 1

    @property
    def open(self) -> bool:
        return not self.car_outcome or any(c not in self.car_outcome for c in self.cars) and not self.penalised

    @property
    def penalised(self) -> bool:
        return any(o != "none" for o in self.car_outcome.values())

    def result(self) -> str | None:
        """A penalty for any car counts; 'none' needs every car covered."""
        bad = [o for o in self.car_outcome.values() if o != "none"]
        if bad:
            return bad[0]
        if self.car_outcome and all(c in self.car_outcome for c in self.cars):
            return "none"
        return None


def _new(row, noted: bool) -> Incident:
    o = t.message_offence(row.msg)
    return Incident(row.year, row.event, row.session, row.time, t.norm(row.msg), row.i, row.lap, noted, frozenset(t.cars_in(row.msg)),
                    frozenset(t.turns_in(row.msg)), t.lap_in(row.msg), {o} if o else set(), last_time=row.time)


def _turn_ok(a, b) -> bool:
    return not a or not b or bool(a & b)


def _lap_ok(a, b) -> bool:
    return a is None or b is None or a == b


def _merge_note(inc: Incident, new: Incident, msg: str) -> bool:
    """Is this note a repeat, correction or update of one that nobody has acted on yet?"""
    gap = (new.note_time - inc.note_time).total_seconds() / 60
    if not inc.open or inc.status or gap > 10 or not _lap_ok(inc.lap_text, new.lap_text):
        return False
    fix = msg.upper().startswith(("CORRECTION", "UPDATE"))
    same_turn = bool(inc.turns & new.turns) or (not inc.turns and not new.turns)
    if fix:
        return (same_turn and bool(inc.turns or inc.cars & new.cars)) or inc.cars == new.cars
    if gap > 5 or not same_turn or (inc.offences and new.offences and not related(*inc.offences, *new.offences)):
        return False
    if inc.cars == new.cars:
        return bool(inc.cars or inc.turns)
    return bool(inc.turns) and (inc.cars < new.cars or new.cars < inc.cars or len(inc.cars & new.cars) >= 2)


def _fits(inc: Incident, kind: str, cars, turns, lap, offence, time) -> bool:
    """Could this later message be about this incident? Any contradiction means no."""
    if not inc.open or not _turn_ok(inc.turns, turns) or not _lap_ok(inc.lap_text, lap):
        return False
    if not cars and not inc.cars:
        return bool(turns & inc.turns)
    if not cars or not cars <= inc.cars:
        return False
    known = not offence or not inc.offences or any(related(offence, o) for o in inc.offences)
    if kind in ("penalty", "reprimand", "warning"):
        if (time - inc.last_time).total_seconds() > 60 * 60:
            return False
        if not inc.offences and offence in PER_CAR and (inc.turns or len(inc.cars) > 1):
            return False  # e.g. pit lane speeding is not the result of an unnamed two-car incident
        return known and (bool(inc.offences and offence) or bool(turns & inc.turns) or "under_investigation" in inc.status)
    same_place = cars == inc.cars and bool(turns & inc.turns)
    return known or same_place


def _pick(cands: list[Incident], kind: str, cars, turns, offence) -> Incident | None:
    """The single best candidate, or None when two fit equally well."""
    for test in (lambda c: c.cars == cars, lambda c: bool(offence) and offence in c.offences,
                 lambda c: bool(turns) and c.turns == turns,
                 lambda c: kind in ("penalty", "reprimand", "warning") and "under_investigation" in c.status):
        if len(cands) > 1:
            cands = [c for c in cands if test(c)] or cands
    return cands[0] if len(cands) == 1 else None


def build_session(rows) -> tuple[list[Incident], int]:
    """Follow one session's messages in order. Returns incidents and the number of ambiguous messages."""
    incs, ambiguous = [], 0
    for row in rows:
        kind = t.message_kind(row.msg)
        if kind in (None, "bw_flag"):
            continue
        new = _new(row, kind == "noted")
        if kind == "noted":
            old = next((c for c in reversed(incs) if c.noted and _merge_note(c, new, row.msg)), None)
            if old:
                old.n_notes += 1
                if new.note != old.note and len(new.cars) >= len(old.cars):
                    offences = new.offences or old.offences
                    old.note, old.note_time, old.i, old.lap = new.note, new.note_time, new.i, new.lap
                    old.cars, old.turns, old.offences, old.lap_text = new.cars, new.turns, offences, new.lap_text
                old.last_time = row.time
            else:
                incs.append(new)
            continue
        offence = next(iter(new.offences), None)
        cands = [c for c in incs if _fits(c, kind, new.cars, new.turns, new.lap_text, offence, row.time)]
        inc = _pick(cands, kind, new.cars, new.turns, offence)
        if inc is None:
            if cands:
                ambiguous += 1
                continue
            new.noted = t.note_has_outcome(row.msg) and " NOTED" in row.msg.upper()
            incs.append(new)
            inc = new
        inc.last_time = row.time
        outcome = t.message_outcome(row.msg)
        if outcome is None:
            inc.status.append(kind)
            if offence:
                inc.offences.add(offence)
        else:
            covered = new.cars or inc.cars or {0}
            inc.car_outcome.update({c: outcome for c in covered})
            inc.outcome_text.append(t.norm(row.msg))
            inc.outcome_time = row.time
    return incs, ambiguous


def doc_cars(doc) -> set[int]:
    """Cars named in the fact, falling back to the title, plus the car the document is addressed to."""
    def find(s):
        s = re.sub(r"\bdoc(ument)? \d+", " ", s, flags=re.I)
        out = {int(n) for n in re.findall(r"\bcars?\s*(?:no\.? ?|number )?(\d{1,2})\b", s, flags=re.I)}
        for grp in re.findall(r"\bcars\s+((?:\d{1,2}\s*(?:,|&|and)?\s*)+)", s, flags=re.I):
            out |= {int(n) for n in re.findall(r"\d{1,2}", grp)}
        return out

    cars = find(doc.fact) or find(doc.title)
    return cars | ({int(doc.car)} if pd.notna(doc.car) else set())


def _same_session(d, inc: Incident, local) -> bool:
    """Session names must agree. A document without one must be from the same day and give a time."""
    if d.session:
        return d.session == inc.session
    return str(d.date) == f"{local:%Y-%m-%d}" and not pd.isna(d.incident_min)


def match_close(inc: Incident, docs: list, offset_h: float) -> list:
    """Second pass: the same cars within minutes, when only the turn or the offence name differs slightly."""
    local = inc.note_time + pd.Timedelta(hours=offset_h)
    minute = local.hour * 60 + local.minute + local.second / 60
    out = []
    for d in docs:
        if d.outcome is None or pd.isna(d.incident_min) or not _same_session(d, inc, local) or doc_cars(d) != set(inc.cars):
            continue
        turns = set(t.turns_in(d.fact)) or set(t.turns_in(d.title))
        near = not turns or not inc.turns or min(abs(a - b) for a in turns for b in inc.turns) <= 2
        if near and -DOC_BEFORE <= minute - d.incident_min <= CLOSE_AFTER:
            out.append(d)
    return out


def match_docs(inc: Incident, docs: list, offset_h: float) -> list:
    """Decision documents that agree with the note on session, car, offence, time and, if given, other car and turn."""
    local = inc.note_time + pd.Timedelta(hours=offset_h)
    minute = local.hour * 60 + local.minute + local.second / 60
    out = []
    for d in docs:
        if not _same_session(d, inc, local) or pd.isna(d.car) or int(d.car) not in inc.cars or d.outcome is None:
            continue
        named, turns = doc_cars(d), set(t.turns_in(d.fact)) or set(t.turns_in(d.title))
        others = named - {int(d.car)}
        if others and len(inc.cars) > 1 and not others <= inc.cars:
            continue
        if turns and inc.turns and not turns & inc.turns:
            continue
        if inc.offences:
            if d.offence_class is None or not any(related(d.offence_class, o) for o in inc.offences):
                continue
            offence_known = d.offence_class in inc.offences
        else:
            offence_known = False
        exact = (bool(others) and named == set(inc.cars)) + bool(turns & inc.turns) + offence_known
        if exact == 0:
            continue
        gap = None if pd.isna(d.incident_min) else minute - d.incident_min
        if gap is None:
            if exact < 2:
                continue
        elif not -DOC_BEFORE <= gap <= (DOC_AFTER_EXACT if exact >= 2 and (others or turns) else DOC_AFTER):
            continue
        out.append((d, exact, gap))
    return out


def doc_covers(inc: Incident, d) -> frozenset:
    """Cars that a no-action document clears."""
    named = doc_cars(d)
    if inc.offences & PER_CAR or (not inc.offences and d.offence_class in PER_CAR):
        return frozenset(named & inc.cars)
    return inc.cars if len(inc.cars) <= 2 or inc.cars <= named else frozenset(named & inc.cars)


def link_docs(incs: list[Incident], docs: list, offset_h: float) -> dict[int, dict]:
    """Outcome from documents per incident index. A document that fits two incidents equally is not used."""
    hits = {k: match_docs(inc, docs, offset_h) for k, inc in enumerate(incs) if inc.cars}
    claims: dict[str, list] = {}
    for k, found in hits.items():
        for d, exact, gap in found:
            claims.setdefault(d.path, []).append((exact, -abs((gap if gap is not None else 30) - 3), k))
    owner = {}
    for path, c in claims.items():
        c.sort(reverse=True)
        if len(c) == 1 or c[0][0] > c[1][0]:
            owner[path] = c[0][2]
        elif not incs[c[0][2]].noted or c[0][1] - c[1][1] >= 5:  # clearly closer in time
            owner[path] = c[0][2]
    out = {}
    for k, found in hits.items():
        mine = [d for d, _, _ in found if owner.get(d.path) == k]
        if not mine:
            continue
        contested = {d.outcome == "none" for d, _, _ in found if d.path not in owner}
        if contested - {d.outcome == "none" for d in mine}:
            out[k] = dict(outcome=None, docs=mine, tier=1)  # another document fits as well and says otherwise
            continue
        per_car: dict[int, set] = {}
        for d in mine:
            for c in {int(d.car)} if d.outcome != "none" else doc_covers(incs[k], d):
                per_car.setdefault(c, set()).add(d.outcome)
        punished = [d for d in mine if d.outcome != "none"]
        own = [{x.outcome == "none" for x in mine if x.car == d.car} for d in mine]
        if any(len(s) > 1 for s in own):
            res = None  # the same car has both a penalty and no action: not clear, so not linked
        elif punished:
            res = punished[0].outcome
        else:
            res = "none" if all(c in per_car for c in incs[k].cars) else None
        out[k] = dict(outcome=res, docs=mine, tier=1)
    # Second pass, one to one only: a document or a note with two possible partners is left alone.
    used = {d.path for v in hits.values() for d, _, _ in v}
    free = [d for d in docs if d.path not in used]
    close = {k: match_close(inc, free, offset_h) for k, inc in enumerate(incs) if inc.cars and k not in out}
    count: dict[str, int] = {}
    for found in close.values():
        for d in found:
            count[d.path] = count.get(d.path, 0) + 1
    for k, found in close.items():
        if len(found) == 1 and count[found[0].path] == 1:
            out[k] = dict(outcome=found[0].outcome, docs=found, tier=2)
    return out
