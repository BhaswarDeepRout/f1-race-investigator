"""What the pages, the README and DECISIONS.md say about the locked test on 2026. Every number comes from the saved result files. The wording was written before any result of 2026 was seen.

    python scripts/145_locked_words.py        prints the tables for DECISIONS.md
"""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NEW, OLD, SEEDS = (ROOT / "results" / f"{n}.json" for n in ("locked_2026", "locked_2025_rehearsal", "locked_2026_seeds"))
FEW = "too few cases to tell"

# name of the test: what is measured, the version that is tested, and its baselines, as a visitor can read them
WORDS = {
    "stewards": ("share of pairs in which a case with a penalty is put above one without", "the learned model", dict(usual="the usual outcome for the offence, which the page shows")),
    "slow": ("share of artificial faults named rightly", "the page", dict(rule="the hand-written rule")),
    "fingerprint": ("share of corners with the wrong driver", "the network", dict(lightgbm="LightGBM", team_then_coin="the right team and a coin toss")),
    "tyres": ("miss in seconds over 10 laps", "each driver's own wear", dict(same_line="one line for every driver", shared_line="the first version")),
    "fit": ("miss in percent of a lap", "the forecast that counts the circuit",
            dict(without_circuit="the one without it, which the page uses", average="the season's average", last="the last race")),
    "pits": ("miss in seconds in the pit lane", "a team's stops of the season so far",
             {"average": "calling every team average", "last season counts 1": "counting last season too"}),
    "reliability": ("log loss", "a team's own record", dict(field="the same chance for every car, which the page gives")),
    "driver-or-car": ("miss in percent of a lap", "half the difference of the drivers' parts", dict(equal="\"teammates are equal\"", old_gaps="the gaps to old teammates",
                                                                                                     a_tenth_of_the_old_gaps="a tenth of those gaps")),
    "forecast": ("miss in seconds a lap", "the forecast without tyres, which the page uses", dict(same="no change", line="the straight line", trees="the version that knows the tyres")),
    "what-if": ("miss in places", "the simulation", dict(nothing="\"nothing changes\"", without_tyres="the simulation without tyre wear")),
    "mistakes": ("laps on which race control noted a mistake", "the finder", {}),
    "similar": ("seconds between how two laps split over the sectors", "the laps that the page finds", dict(same_lap_time="laps with the same lap time", random="random laps")),
    "progress": ("miss in percent of a lap", "levels that move from season to season",
                 dict(still="a model in which no driver ever changes, which the page uses", shuffled="the seasons in shuffled order", average="the plain average")),
    "following": ("miss in seconds a lap", "the average loss of earlier seasons", {"no loss": "\"no loss\"", "pace ahead": "\"it is all the pace of the car ahead\"",
                                                                                  "pace ahead in part": "a part of that pace"}),
    "development": ("miss in percent of a lap", "recent form", dict(nothing_develops="a form in which nothing develops", average="the season's average", last="the last race")),
    "turning": ("log loss", "the chances of the page", dict(place_only="the place alone", new="the corrected chances")),
    "overtake": ("log loss", "the chances of the page",
                 {"usual": "the usual rate", "only pace": "the pace alone", "only gap": "the gap alone", "only tyres": "the tyres alone", "only queue": "the queue alone"}),
    "telemetry": ("AUC", "text plus telemetry", {"text only": "text only"}),
}
ALSO = {
    "enough_penalties": "there are fewer than 10 incidents of one outcome", "better_than_the_rule_in_every_race": "the hand-written rule did as well or better in one of the races",
    "right_in_8_of_10_when_it_says_something": "it is right in fewer than 8 of 10 when it says something", "knowing_the_tyres_helps": "knowing the tyres did not clearly help",
    "finds_half": "it found fewer than half of them", "picks_fewer_others_than_slow_laps": "it picked as many other laps as \"at least 0.7 s slow\" does",
    "sorts_better_than_the_loss": "it does not clearly sort laps better than the time lost", "also_without_monaco_2025": "it does not hold without Monaco 2025",
    "a_trend_by_chance_in_at_most_5_percent": "a trend turns up by chance in more than 5% of team seasons", "chances_of_60_to_80_hold": "what it calls 60% to 80% does not happen that often",
    "at_least_0.05": "the gain is below 0.05", "range_above_0": "the gain could be chance",
}


# Added after the result was seen (DECISIONS.md, 2026-12-29). Facts about the data of 2026, no part of a verdict.
NOTES = {k: " Our source has no qualifying results for 2026, so every form in this test was worked out from race pace alone." for k in ("fit", "development")}


def results():
    """The result of 2026 and the same figures for 2025, or nothing while the test has not been run."""
    return tuple(json.loads(f.read_text(encoding="utf-8"))["features"] for f in (NEW, OLD)) if NEW.exists() else None


def rules():
    import importlib
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    return importlib.import_module("140_locked_test").RULES


def number(x):
    """At most three places, as many as are needed to tell the figures of the page apart."""
    return f"{x:.3f}"


def why(name, r):
    """Every condition of the rule that did not hold."""
    rule, base = rules()[name], WORDS[name][2]
    out = []
    for k in rule["better"]:
        g = r["better_than"][k]
        if g["low"] <= 0:
            out.append(f"it was {'better than' if g['value'] > 0 else 'no better than'} {base[k].split(', which')[0]}{', but that can be chance' if g['value'] > 0 else ''}")
    return out + [ALSO[k] for k in rule["also"] if not r["also"][k]]


def figures(name, r):
    measure, ours, base = WORDS[name]
    if not r["cases"] or not isinstance(r["ours"], float):
        return ""
    shown = [k for k in base if k in rules()[name]["better"] or name in ("slow", "telemetry")]
    return f"{ours}: {number(r['ours'])}; " + "; ".join(f"{base[k]}: {number(r['baselines'][k])}" for k in shown)


def upper(s):
    return s[:1].upper() + s[1:]


def verdict_words(v):
    return "it holds on artificial faults, which is no pass" if v.startswith("holds") else "it does not hold, not even on artificial faults" if v.startswith("does not hold") else v


def said(name, new, old):
    """Two or three sentences for the page of a feature: what 2026 gave, by which rule, and what 2025 gave."""
    r, before = new[name], old[name]
    text = f"{r['cases']} {r['unit']} of 2026 were used, once, after everything was frozen. "
    if r["cases"] and figures(name, r):
        text += f"{upper(WORDS[name][0])}, {'higher' if 'higher is better' in r['measure'] else 'lower'} is better. {upper(figures(name, r))}. "
    v = r["verdict"]
    if v == "passed":
        text += "By the rule written before, that is a pass."
    elif v == FEW:
        short = [f"There were only {n} {k}. " for k, n in r.get("counts", {}).items() if n < 10 <= r["cases"]]
        text += "".join(short) + "At least 10 are needed, so this neither confirms nor refutes the page."
    elif v == "failed":
        text += f"By the rule written before, that is no pass: {', and '.join(why(name, r))}."
    else:
        text += f"By the rule written before, {verdict_words(v)}" + (f": {', and '.join(why(name, r))}." if why(name, r) else ".")
    if before["cases"]:
        text += NOTES.get(name, "") + f" The same rule on 2025 alone gives \"{before['verdict'].split(',')[0]}\"" + (f" ({figures(name, before)})." if figures(name, before) else ".")
    return text


def game(new, old):
    """The strategist game uses the simulation of "what if" and has no verdict of its own."""
    r, b = (q["what-if"].get("beat_the_strategist_for_information") for q in (new, old))
    return f"This game uses the simulation of \"What if they'd pitted earlier?\" and has no verdict of its own. In {r['cases']} races of 2026 it is {r['ours']:.1f} places off, "\
           f"against {r['baselines']['nothing']:.1f} when the places at the start of the game are kept. In 2025 it was {b['ours']:.1f} against {b['baselines']['nothing']:.1f}."


def after(state, verdict):
    """A failure on 2026 takes "passed" away. Nothing else changes the state: 2026 alone never gives it."""
    return "failed on 2026" if state == "passed" and verdict == "failed" else state


def gain(g):
    return f"{g['value']:.4f} ({g['low']:.4f} to {g['high']:.4f})"


def own(r):
    return r["ours"] if not isinstance(r["ours"], dict) else ", ".join(f"{a}: {v}" for a, v in r["ours"].items())


def readme():
    """The part of the README about the locked test."""
    new, old = results()
    rule, whole = rules(), json.loads(NEW.read_text(encoding="utf-8"))
    names = {f["id"]: f["name"] for f in json.loads((ROOT / "configs" / "features.json").read_text(encoding="utf-8")) if "id" in f} | {"telemetry": "Milestone 2: does telemetry help?"}
    out = ["", "### The locked test: 2026, opened once", "",
           "The season 2026 was used for nothing but the race replay until every rule, setting and model was frozen. "
           "Then the test ran once. A pass needs at least 10 cases, and a gain over every baseline "
           "whose 95% range stays above zero. The rules were published before the results.", "",
           "| Feature | Cases in 2026 | Verdict in 2026 | Ours and the baselines that count, 2026 | The same in 2025 | Verdict in 2025 |", "|---|---|---|---|---|---|"]
    for k, r in sorted(new.items(), key=lambda q: rule[q[0]]["n"] or 99):
        out.append(f"| {names[k]} | {r['cases']} {r['unit']} | {r['verdict']} | {figures(k, r) or 'none'} | {figures(k, old[k]) or 'none'} | {old[k]['verdict']} |")
    count = {v: sum(r["verdict"] == v for k, r in new.items() if k != "telemetry") for v in ("passed", "failed", FEW)}
    out += ["", f"Of the 17 features that foretell or name something, {count['passed']} passed on 2026, {count['failed']} failed, {count[FEW]} had too few cases to tell, "
            "and one can only be tried on artificial faults. "
            "A feature that failed lost \"passed\". One that had not passed on 2024 and 2025 does not get it from 2026 alone."]
    if whole["left_out"]:
        lines = [re.search(r"2026.monaco.*has car positions for (\d+) of (\d+) laps", x) for v in whole["left_out"].values() for x in v]
        moves, of = next(m.groups() for m in lines if m)
        out += ["", f"Monaco 2026 could not be used where a car's position is needed, because the source has it on only {moves} of {int(of):,} laps. Track fit and Development race ran without "
                "qualifying pace, which our source does not have for 2026. All races that were left out, and why, are in [DECISIONS.md](DECISIONS.md)."]
    return out


def decisions():
    new, old = results()
    rule, whole = rules(), json.loads(NEW.read_text(encoding="utf-8"))
    print("| Feature | Cases | Ours | Baselines, with the gain over each and its 95% range | Verdict 2026 | 2025: cases, ours, baselines | Verdict 2025 | Worse than in 2025 by |")
    print("|---|---|---|---|---|---|---|---|")
    for k, r in new.items():
        b, d = old[k], whole["against_2025"].get(k)
        base = "; ".join(f"{'**' if n in rule[k]['better'] else ''}{n}{'**' if n in rule[k]['better'] else ''} {v}" + (f", gain {gain(r['better_than'][n])}" if n in r["better_than"] else "")
                         for n, v in r["baselines"].items())
        was = f"{b['cases']}; {own(b)}; " + ", ".join(f"{n} {v}" for n, v in b["baselines"].items())
        print(f"| {rule[k]['n'] or 'M2'} {k} | {r['cases']} {r['unit']} | {own(r)} | {base} | {r['verdict']} | {was} | {b['verdict']} | {d['worse_by'] if d else ''} |")
    print()
    for k, r in new.items():
        if why_not := (why(k, r) if r["cases"] and r["verdict"] != FEW else []):
            print(f"- {k}: {'; '.join(why_not)}")
    print("\nleft out:", json.dumps(whole["left_out"], ensure_ascii=False))


if __name__ == "__main__":
    decisions()
