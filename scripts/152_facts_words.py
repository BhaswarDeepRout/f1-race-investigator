"""The results of the 18 checks against facts of 2026 in words: web/src/lib/facts.json for the pages and the table of DECISIONS.md. Every number comes from results/facts_2026.json.

    python scripts/152_facts_words.py           writes the file of the website and prints the table
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
D = json.loads((ROOT / "results" / "facts_2026.json").read_text(encoding="utf-8"))
C, RACES = D["checks"], D["races"]
NUMBER = dict(consistency=2, teammates=5, pace=6, racecraft=8, pressure=9, strengths=10, upgrades=12, replay=16, ask=19, report=20, limits=22, ghost=23, perfect=24, setup=28, strategist=31, safety=33)
NUMBER |= {"rain-switch": 34, "season": 35}


def pc(x, digits=1):
    return f"{100 * x:.{digits}f}%"


def s(x, digits=2):
    return f"{x:.{digits}f} s"


def gain(r, digits=3, unit=" s"):
    """The range of an advantage. If it holds zero, chance alone can explain it."""
    low, high = (f"{r[k]:+.{digits}f}".replace("-", "−") for k in ("low", "high"))
    return f"95% range of the advantage {low} to {high}{unit}" + ("" if r["low"] > 0 else ", so it can be chance" if r["high"] > 0 else ", so it is worse")


def many(n, one, more=None):
    return f"{n:,} {one if n == 1 else more or one + 's'}"


KINDS = dict(behind="with a car close behind", last="in the last laps", rain="in the rain")


def place(i):
    return next(r["place"] for r in json.loads((ROOT / "web" / "src" / "lib" / "races.json").read_text(encoding="utf-8")) if r["id"] == i)


def words(k, r):  # noqa: PLR0911, PLR0912
    if k == "consistency":
        return ("The outcomes of 2026 themselves: of the five most similar older cases for the same offence, how many ended as the new case did.",
                f"For {many(r['cases'], 'incident')} the five most similar older cases ended the same way in {pc(r['similar_share'])}. All older cases for the same offence did in "
                f"{pc(r['any_share'])}. "
                f"{gain({x: 100 * r['better_by'][x] for x in ('low', 'high')}, 1, ' points').capitalize()}. {many(r['too_few_older_cases'], 'incident')} had too few older cases.")
    if k == "teammates":
        return ("The official sector times of 2026.", f"For {many(r['cases'], 'pair')} of teammates, the gap in the first two sectors comes out with a miss of {s(r['miss_s'], 3)}. "
                f"Spreading the gap evenly over the lap misses by {s(r['even_s'], 3)}. {gain(r['better_by']).capitalize()}.")
    if k == "pace":
        return ("The lap times that Jolpica publishes, for a last stint that was left out. Nobody publishes a true pace, so only this prediction can be checked.",
                f"In {many(r['cases'], 'dry race')} with {many(r['stints'], 'stint')}, the average lap of the stint left out is missed by {s(r['miss_s']['model'])}. The driver's plain "
                f"average so far misses by {s(r['miss_s']['plain'])}, "
                f"and the average moved with the field by {s(r['miss_s']['moved'])}. Against the last one: {gain(r['better_than']['moved'])}.")
    if k == "racecraft":
        g, a = r["starting_places"], r["after_lap_1"]
        return ("The starting places and the places after lap 1 that Jolpica publishes. No official list of overtakes or of defending exists.",
                f"{g[0]:,} of {g[1]:,} starting places ({pc(g[0] / g[1])}) and {a[0]:,} of {a[1]:,} places after lap 1 ({pc(a[0] / a[1])}) are the same. The limit was 99.5% for each."
                + (f" For {many(len(r['races_without_a_readable_list']), 'race')} the FIA's grid could not be read." if r["races_without_a_readable_list"] else ""))
    if k == "pressure":
        said = []
        for n, w in KINDS.items():
            x = r["kinds"][n]
            if x["races"] < 10:
                said.append(f"{w}: too few races ({x['races']})")
            else:
                m = x["miss_s"]
                said.append(f"{w}: a miss of {s(m['driver'], 3)}, against {s(m['no_change'], 3)} for \"no change\" and {s(m['field'], 3)} for the field's change ({x['answer']})")
        return ("Who had a car less than a second behind, from the lap times that Jolpica publishes. And the drivers' own changes in 2026, foretold from the seasons before. No source "
                "says that a driver is good under pressure.",
                f"The first part is the same on {pc(r['behind']['same_share'])} of {r['behind']['laps']:,} laps. For the second part, a driver's own earlier change had to foretell the "
                f"new one better than \"no change\" and than the field's change. "
                + "; ".join(said).capitalize() + ".")
    if k == "strengths":
        return ("The FIA's speed trap in the race. Only the top speed has a fact. Time won in slow, medium and fast corners has none.",
                f"In {many(r['cases'], 'race')} the order of the teams by our top speed agrees with the speed trap at {r['agrees']['value']:.2f} on average (1 is the same order, 0 is "
                f"chance; "
                f"95% range {r['agrees']['low']:.2f} to {r['agrees']['high']:.2f}).")
    if k == "upgrades":
        found = f"The page reports a change of pace for {many(r['cases'], 'team')} of {r['teams']} in 2026"
        return ("The FIA's qualifying classifications of 2026, which the page does not read. No source says that a part caused a change.",
                f"{found}, and {'it goes' if r['cases'] == 1 else 'they go' if r['same_way'] == r['cases'] else f'''{r['same_way']} of them go'''} the same way in qualifying. That is "
                f"too few to tell: 10 were needed." if 0 < r["cases"] < 10 and r["same_way"]
                else f"{found}, {r['same_way']} of them the same way in qualifying." + (" That is too few to tell: 10 were needed." if r["cases"] < 10 else ""))
    if k == "replay":
        far = [x["nine_of_ten_within_m"] for x in r["races"].values()]
        plain = [x["one_speed_nine_of_ten_within_m"] for x in r["races"].values()]
        bad = [i for i, x in r["races"].items() if not x["ok"]]
        return ("The places that Jolpica publishes for every lap, and the measured positions of the cars, which the drawing leaves out for this check.",
                f"In the {many(len(far), 'race')} of 2026 in the app, {sum(round(x['places'] * x['places_wrong_percent'] / 100) for x in r['races'].values())} of {r['cases']:,} places "
                f"differ. Nine of ten moments are drawn within "
                f"{min(far):.0f} to {max(far):.0f} m of the measured place, depending on the race. A car drawn at one even speed would need {min(plain):.0f} to {max(plain):.0f} "
                f"m." + (f" The limit is missed in {len(bad)}: {', '.join(bad)}." if bad else ""))
    if k == "ask":
        kinds = {}
        for x in r["not_right"]:
            kinds[x["kind"]] = kinds.get(x["kind"], 0) + 1
        return ("Results, stops and lap times that Jolpica publishes, for eight questions on every race of 2026 in the app.",
                f"{r['right']} of {r['cases']} answers are right, {r['wrong']} differ and {r['cannot']} times it says that it cannot answer." + (f" By question: "
                f"{', '.join(f'{a} {n}' for a, n in kinds.items())}." if kinds else "")
                + f" The page whose words fit best would give {r['best_word_match_right']} right, so that comparison says little.")
    if k == "report":
        return ("Results and lap charts that Jolpica publishes.",
                f"Winner right in {r['winners']} of {many(r['cases'], 'race')}, podium in {r['podiums']}, the winner's starting place in {r['starting_places']}. The leader is right on "
                f"{r['leaders']['right']:,} of {r['leaders']['laps']:,} laps. "
                f"Of {r['numbers']:,} numbers in the reports, {r['numbers_without_a_source'] or 'none'} {'is' if r['numbers_without_a_source'] in (0, 1) else 'are'} without a source. "
                f"The winner's stops are the same in {r['winners_stops_same']} races.")
    if k == "limits":
        return ("The FIA's own lists of deleted lap times. No list names the turn for every lap, so the turn has no fact.",
                f"{r['found']:,} of {r['cases']:,} lap times on the lists of {many(r['sessions'], 'session')} are found ({pc(r['share'])}). The limit was 95%." + (f" "
                f"{many(r['lists_not_readable'], 'list')} could not be read." if r["lists_not_readable"] else ""))
    if k == "ghost":
        return ("The official time of the second sector.", f"In {many(r['cases'], 'race')} with {r['laps']:,} laps, the time in the second sector, worked out from the car's own speed, "
                f"misses by {s(r['miss_s'], 3)}. "
                f"The field's usual lap misses by {s(r['usual_lap_s'], 3)}. {gain(r['better_by']).capitalize()}.")
    if k == "perfect":
        b, own = r["best_laps"], r["sectors"]
        off, miss = [x["off_s"] for x in own.values()], [i for i, ok in r["sectors_ok"].items() if not ok]
        over = "".join(f" In {place(i)} {i[:4]} nine of ten sectors are within {own[i]['nine_of_ten_within_s']:.3f} s, where the limit was 0.2 s." for i in miss)
        return ("The FIA's qualifying classifications and the fastest laps that Jolpica publishes. In the app's races, also the measured positions of the cars. The FIA's lists of best "
                "sectors exist for 2018 only.",
                f"{b['same']:,} of {r['cases']:,} best laps ({pc(b['share'])}) are the same to the thousandth: {pc(b['by_session']['Qualifying'])} in qualifying and "
                f"{pc(b['by_session']['Race'])} in the race. The limit was 99%. "
                f"The best sectors by the cars' own speed are typically {min(off):.2f} to {max(off):.2f} s off, depending on the race; {sum(r['sectors_ok'].values())} of {len(own)} "
                f"races keep both limits.{over}")
    if k == "setup":
        return ("The speed trap and the slow sector in the FIA's qualifying. The set-up itself is secret.",
                f"In {many(r['cases'], 'dry race')} the order of the teams from straight-line cars to corner cars agrees with qualifying at {r['agrees']['value']:.2f} on average (1 is "
                f"the same order, 0 is chance; "
                f"95% range {r['agrees']['low']:.2f} to {r['agrees']['high']:.2f}).")
    if k == "strategist":
        return ("The real finishing places.", f"With the plan that was really driven, the simulation misses the finishing place by {r['miss_places']:.2f} places in "
                f"{many(r['cases'], 'race')}. Keeping the places of the first lap that can be judged misses by "
                f"{r['keeping_the_places']:.2f}. {gain(r['better_by'], 2, ' places').capitalize()}. Its range of 8 in 10 runs holds the real place in {pc(r['range_holds'], 0)}. This "
                f"part was already known from the locked test when the rules were written.")
    if k == "safety":
        return ("The places that Jolpica publishes for every lap.", f"{r['same']:,} of {r['cases']:,} places before and after {many(r['periods'], 'period')} behind a safety car or a "
                f"red flag are the same ({pc(r['share'])}). The limit was 99%.")
    if k == "rain-switch":
        a, b = r["stops_same"]
        few = (f"Only {many(r['cases'], 'change')} of tyres in {many(r['races_with_both_kinds'], 'race')} could be measured. That is too few to tell: 10 were needed.")
        many_ = "" if r["cases"] < 10 else (f"{r['cases']} changes in {r['races_measured']} races could be measured. The page names the quicker tyre in {pc(r['right']['value'])}, the "
                f"tyre most cars were on in {pc(r['most_used']['value'])}.")
        return ("Two cars that were left out, and the pit stops that Jolpica publishes. No second source names the kind of tyre.", f"{many_ or few} {a} of {b} stops are on the lap that "
                f"Jolpica gives.")
    if k == "season":
        return ("The FIA's championship points document after the last race of 2026.", f"{r['cases'] - r['wrong']} of {r['cases']} rows of both championships have the same place and "
                f"the same points: {r['drivers']} drivers and {r['teams']} teams.")
    raise KeyError(k)


def lost(k):
    """The owner's decision of 2026-12-30: a feature with "passed" that missed a limit written before the run loses it. Its state and one sentence with the figures, from the result file."""
    if C.get(k, {}).get("answer") != "does not agree" or "sectors_ok" not in C[k]:
        return None
    r, own = C[k], C[k]["sectors"]
    miss = [i for i, ok in r["sectors_ok"].items() if not ok]
    where = " and ".join(f"in {place(i)} nine of ten best sectors were within {own[i]['nine_of_ten_within_s']:.3f} s of the official ones" for i in miss)
    return dict(state=f"missed its limit in {'one race' if len(miss) == 1 else f'{len(miss)} races'} of 2026",
                line=f"On 2026, {r['best_laps']['same']:,} of {r['cases']:,} best laps were right. But {where}, and the limit written before was 0.2 s.")


if __name__ == "__main__":
    note = "These are checks against facts, not a second locked test. They give no feature \"passed\", but one that missed its limit lost it."
    out = {k: dict(zip(("answer", "against", "said"), (C[k]["answer"], *words(k, C[k])))) for k in NUMBER}
    f = ROOT / "web" / "src" / "lib" / "facts.json"
    f.write_text(json.dumps(dict(note=note, features=out), ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    names = {x["id"]: x["name"] for x in json.loads((ROOT / "configs" / "features.json").read_text(encoding="utf-8")) if x.get("id")}
    print("| No. | Feature | Answer | What came out |\n| --- | --- | --- | --- |")
    for k, n in NUMBER.items():
        print(f"| {n} | {names[k]} | {out[k]['answer']} | {out[k]['said']} |")
