"""The state of all 35 features against the seven points, in results/features.json, and the words and checked numbers that the app shows, in web/src/lib/features.json."""

import importlib
import json
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).resolve().parents[1] / "src"), str(Path(__file__).resolve().parent)]
from f1ri.gitstore import ROOT
from f1ri.laps import races

LOCKED = importlib.import_module("145_locked_words")
FACTS = importlib.import_module("152_facts_words")
POINTS = ["question", "data", "baseline", "unseen", "explanation", "page", "tests"]
FILES = ("compare_checks", "pace_check", "replay_checks", "wear_check", "forecast_check", "pit_check", "strategy_check", "steward_check", "consistency_check", "limits_check", "mistake_check",
         "slow_looks", "slow_page_check", "fingerprint", "fingerprint_races", "similar_check", "perfect_check", "perfect_check_first", "progress_check", "pressure_check",
         "racecraft_check", "overtake_check", "following_check", "safety_check", "turning_check",
         "fit_check", "upgrades_check", "development_check", "setup_check", "reliability_check",
        
         "steward_check_2", "consistency_check_2", "mistake_check_2", "slow_check_2", "wear_check_2", "pressure_check_2", "progress_check_2", "progress_check_3",
         "fit_check_2", "development_check_2", "turning_check_2", "drivercar_check_2", "reliability_check_2", "setup_check_2", "upgrades_check_2", "rain_check_2", "round2_part2_choices",
         "round2_part2_doubts",
         "drivercar_check", "drivercar_dev", "drivercar_compare", "rain_check", "rain_dev", "standings_check", "ask_first", "ask_check", "ask_outside", "ask_outside_2", "ask_outside_3",
         "ask_outside_4",
         "report_check", "round2_part3_choices", "round2_part3_look", "forecast_check_2")
R = {n: json.loads((ROOT / "results" / f"{n}.json").read_text(encoding="utf-8")) for n in FILES}
C, P, W, F, B, S = (R[n] for n in ("compare_checks", "pace_check", "wear_check", "forecast_check", "pit_check", "strategy_check"))
ST, CO, LI, MI, SL = (R[n] for n in ("steward_check", "consistency_check", "limits_check", "mistake_check", "slow_looks"))
FI, SI, PE, PR, PU = (R[n] for n in ("fingerprint", "similar_check", "perfect_check", "progress_check", "pressure_check"))
DC, RN, SN, A1, AK, AO, RR = (R[n] for n in ("drivercar_check", "rain_check", "standings_check", "ask_first", "ask_check", "ask_outside", "report_check"))
# Round 2, built after round 1 had been scored on the same seasons.
ST2, CO2, MI2, SL2, W2, PU2, PR2 = (R[f"{n}_check_2"] for n in ("steward", "consistency", "mistake", "slow", "wear", "pressure", "progress"))
AO2, AO3, AO4 = R["ask_outside_2"], R["ask_outside_3"], R["ask_outside_4"]
PR3 = R["progress_check_3"]  # with "no driver ever changes", and each pair of teammates counted once
TF2, DE2, TU2, DC2, RT2, SU2, UP2, RN2 = (R[f"{n}_check_2"] for n in ("fit", "development", "turning", "drivercar", "reliability", "setup", "upgrades", "rain"))
CHOICE, DOUBT = R["round2_part2_choices"], R["round2_part2_doubts"]
P3C, P3, F2 = R["round2_part3_choices"], R["round2_part3_look"], R["forecast_check_2"]  # round 2, part 3: chosen on 2018 to 2023, one look at 2024 and 2025
TF, UP, DE, SU, RT = (R[f"{n}_check"] for n in ("fit", "upgrades", "development", "setup", "reliability"))
RA, OV, FO, SA, TU = (R[f"{n}_check"] for n in ("racecraft", "overtake", "following", "safety", "turning"))
SEV, TSE, AT_MONACO = OV["seventy"], TU["seventy"], OV["app_races"]["2025-monaco"]
WIN = {n: FI["scores"][n]["100%"] for n in (FI["winner"], "LightGBM on hand-made features")}
unseen = [r["published_positions"] for r in R["replay_checks"]["unseen_races"].values()]
total = sum(r["positions"] for r in unseen)
PG, LOOKS = R["slow_page_check"]["app_races"], SL["unseen"][SL["reader"]]
LOOKS |= dict(real=dict(noted=SL2["noted_laps"], named=SL2["named"]["reader"]["noted"], others=SL2["other_laps"], others_named=SL2["named"]["reader"]["others"]))


def points(x):
    return f"{'−' if x < 0 else '+'}{abs(100 * x):.1f}"


STOPS, PAGE, GAME = S["unseen"], S["unseen"]["what_the_page_shows"], S["unseen"]["game"]


def plus(v, digits=2):
    """A number with a real minus sign."""
    return f"{'−' if round(v, digits) < 0 else '+'}{abs(v):.{digits}f}"


NUMBERS = {
    "fit": dict(firaces=TF2["races"], fiwith=f"{TF2['miss_percent']['fit']:.3f}", fipage=f"{TF2['miss_percent']['without_circuit']:.3f}", filast=f"{TF2['miss_percent']['last']:.3f}",
                fiaverage=f"{TF2['miss_percent']['average']:.3f}", fione=f"{TF['miss_percent']['fit']:.2f}", fioneplain=f"{TF['miss_percent']['recent']:.2f}"),
    "upgrades": dict(upfound=UP2["reported"], upteams=UP2["team_seasons"], upshare=f"{100 * UP2['shuffled_share']:.1f}", upsame=UP2["same_way_in_qualifying"],
                     upless=UP2["without_monaco_2025"]["reported"], upone=UP["reported"], uponeteams=UP["teams"], upat=round(100 * UP2["explains_qualifying"]["found"]),
                     upmiddle=round(100 * UP2["explains_qualifying"]["middle"]), uplow=plus(100 * UP2["better_than_middle"]["low"], 0), uphigh=plus(100 * UP2["better_than_middle"]["high"], 0),
                     upbig=plus(UP["declared"]["change"]["value"]), upnone=plus(UP["declared"]["without"]["value"])),
    "development": dict(defound=DE["reported"], deteams=DE["teams"], dechance=DE["by_chance"], deshare=f"{100 * DE['shuffled_share']:.1f}",
                        deraces=DE2["races"], denow=f"{DE2['miss_percent']['development']:.3f}", destill=f"{DE2['miss_percent']['nothing_develops']:.3f}",
                        degain=f"{DE2['better_than_nothing_develops']['value']:.3f}", delow=f"{DE2['better_than_nothing_develops']['low']:.3f}",
                            dehigh=f"{DE2['better_than_nothing_develops']['high']:.3f}",
                        deaverage=f"{DE2['miss_percent']['average']:.3f}", delast=f"{DE2['miss_percent']['last']:.3f}",
                        deone=f"{DE['miss_percent']['recent']:.3f}", deoneaverage=f"{DE['miss_percent']['average']:.3f}"),
    "setup": dict(suall=DOUBT["setup"]["races"], sugain=f"{DOUBT['setup']['better_than_straights']['value']:.3f}", sulow=plus(DOUBT["setup"]["better_than_straights"]["low"], 3),
                  suhigh=plus(DOUBT["setup"]["better_than_straights"]["high"], 3), suraces=SU2["official"]["races"],
                  **{f"su{k}": f"{SU2['official']['agrees'][k]['value']:.2f}" for k in ("lean", "straights", "corners")},
                  suoneguess=f"{SU['speed_trap']['order_agrees']['value']:.2f}", suone=f"{SU['speed_trap']['straights_only']['value']:.2f}",
                      sucorner=f"{SU2['v_slow']['agrees']['corners']['value']:.2f}"),
    "reliability": dict(rtstarts=RT2["starts"], rtraces=RT2["races"], rtfailures=RT2["failures"], rtteam=f"{RT2['log_loss']['team']:.3f}", rtfield=f"{RT2['log_loss']['field']:.3f}",
                        rtlow=plus(RT2["better_than_field"]["low"], 3), rthigh=plus(RT2["better_than_field"]["high"], 3), rtagree=CHOICE["reliability"]["reasons_compared"]["same"],
                        rtstops=CHOICE["reliability"]["reasons_compared"]["stops"], rtoneteam=f"{RT['log_loss']['team']:.3f}", rtonefield=f"{RT['log_loss']['field']:.3f}",
                        rtsame=RT["laps_agree"]["same"], rtall=RT["laps_agree"]["all"]),
    "replay": dict(right=f"{total - sum(r['wrong'] for r in unseen):,}", all=f"{total:,}"),
    "teammates": dict(mate=f"{C['teammates']['typical_miss_one_lap_s']['value']:.2f}", even=f"{C['teammates']['typical_miss_even_spread_s']['value']:.2f}", same=C["teammates"]["same_teammate_ahead"]),
    "strengths": dict(apphalf=f"{C['strengths']['halves_in_the_app']['miss_from_first_half_s']['value']:.3f}", appnone=f"{C['strengths']['halves_in_the_app']['miss_field_average_s']['value']:.3f}",
                      traps=C["strengths"]["trap_races"], trap=f"{C['strengths']['trap_agreement']['value']:.2f}", half=f"{C['strengths']['halves']['miss_from_first_half_s']['value']:.3f}",
                      none=f"{C['strengths']['halves']['miss_field_average_s']['value']:.3f}"),
    "pace": dict(races=P["races"], **{k: f"{P['typical_miss_s'][k]['value']:.2f}" for k in ("model", "plain", "moved")}),
    "ghost": dict(laps=f"{C['ghost']['laps']:,}", ghost=f"{C['ghost']['typical_miss_s']['value']:.2f}", metres=round(C["ghost"]["typical_miss_m"]),
                  field=f"{C['ghost']['typical_miss_field_lap_s']['value']:.2f}"),
    "tyres": dict(wraces=W["races"], wmiss=f"{W['miss_s_for_10_laps']['value']:.2f}", wsame=f"{W['miss_same_line']['value']:.2f}",
                  wsecond=f"{W2['miss_s_for_10_laps']['value']:.3f}", wsecondsame=f"{W2['miss_same_line']['value']:.3f}"),
    "forecast": dict(fcount=f"{F['forecasts']:,}", fraces=F["races"], ftrees=f"{F['miss_s'][F['winner']]['value']:.2f}", fline=f"{F['miss_s']['line']['value']:.2f}",
                     fsame=f"{F['miss_s']['same']['value']:.2f}",
                     fin=round(100 * F["within_range"]["value"])),
    "pits": dict(praces=B["races"], pmiss=f"{B['miss_s']['value']:.2f}", pfield=f"{B['miss_field_average_s']['value']:.2f}"),
    "what-if": dict(sraces=PAGE["races"], scars=PAGE["cases"], spage=f"{PAGE['place_miss']['value']:.1f}", snothing=f"{PAGE['nothing_changes_place_miss']['value']:.1f}",
                    spin=round(100 * PAGE["within_range"]),
                    searly=f"{STOPS['every_stop_judged_before_it']['place_miss']['value']:.1f}", stime=round(STOPS["every_stop_judged_from_the_whole_race"]["time_miss_s"]["value"]),
                    wide=S["widest_range"], soneof=round(1 / PAGE["refused"])),
    "strategist": dict(sraces=GAME["races"], gcars=GAME["cases"], gin=round(100 * GAME["within_range"]), gmiss=f"{GAME['place_miss']['value']:.1f}",
                       gstart=f"{GAME['nothing_changes_place_miss']['value']:.1f}",
                       wide=S["widest_range"]),
    "stewards": dict(stcases=ST["all"]["cases"], stusual=round(100 * ST["usual_auc"]["value"]), stmodel=round(100 * ST["regression_auc"]["value"]), stlow=points(ST["regression_better_by"]["low"]),
                     sthigh=points(ST["regression_better_by"]["high"]), stansw=round(100 * ST["all"]["answered"] / ST["all"]["cases"]), stright=round(100 * ST["all"]["right_when_answered"]),
                     stalways=round(100 * ST["all"]["always_no_penalty_on_the_answered"]),
                     stsecond=round(100 * ST2["model_auc"]["value"]), stsecondlow=points(ST2["model_better_by"]["low"]), stsecondhigh=points(ST2["model_better_by"]["high"])),
    "consistency": dict(conear=CO["nearest"], cocases=CO["all"]["cases"], cosim=round(100 * CO["all"]["similar_agree"]), corand=round(100 * CO["all"]["random_agree"]),
                        colow=points(CO["better_by"]["low"]), cohigh=points(CO["better_by"]["high"]),
                        cosecond=f"{100 * CO2['similar_agree']:.1f}", cofirst=f"{100 * CO2['old_distance_agree']:.1f}"),
    "slow": dict(slcases=f"{LOOKS['cases']:,}", slraces=len(SL["unseen"]["by_race"]), sllimit=round(100 * SL["limit"]), slsays=round(100 * LOOKS["says_something"]),
                 slright=round(100 * LOOKS["right_when_it_does"]), slall=round(100 * LOOKS["right"]),
                 slrule=round(100 * SL["unseen"]["rule"]["right"]), slnet=round(100 * SL["unseen"]["network"]["right"]),
                 sllike=sum(v["says_something"] for v in PG.values()), slrest=sum(v["slow_laps"] - v["facts"] for v in PG.values()),
                 slnoted=SL2["noted_laps"], slnamed=SL2["named"]["reader"]["noted"], slnamedrule=SL2["named"]["rule"]["noted"], slothers=SL2["other_laps"],
                 slothersnamed=SL2["named"]["reader"]["others"], slothersrule=SL2["named"]["rule"]["others"]),
    "mistakes": dict(minoted=MI2["held_out"]["noted"], mifound=MI2["held_out"]["found"], miothers=MI2["held_out"]["other_laps"], miwrong=MI2["held_out"]["others_picked"],
                     mioldfound=MI2["old_limits"]["found"], mioldwrong=MI2["old_limits"]["others_picked"], miplain=MI2["lap_at_least_0_7_slow"]["found"],
                     miplainwrong=MI2["lap_at_least_0_7_slow"]["others_picked"], mieye=MI2["labelled_by_eye"]["unseen"]["laps"], milab=MI2["labelled_by_eye"]["unseen"]["mistakes"],
                     mipicked=MI2["labelled_by_eye"]["unseen"]["picked"], miboth=MI2["labelled_by_eye"]["unseen"]["both"]),
    "limits": dict(lisess=LI["unseen"]["sessions"], lifound=f"{LI['unseen']['found']:,}", lilisted=f"{LI['unseen']['listed']:,}", lishare=round(100 * LI["unseen"]["share"]),
                   limore=LI["unseen"]["only_in_messages"]),
    "fingerprint": dict(ficorners=f"{FI['windows']:,}", firight=f"{100 * WIN[FI['winner']]['driver']['mean']:.1f}", filight=f"{100 * WIN['LightGBM on hand-made features']['driver']['mean']:.1f}",
                        ficoin=f"{100 * WIN[FI['winner']]['team_then_coin']['mean']:.1f}", fimate=round(100 * WIN[FI["winner"]]["against_teammate"]["mean"])),
    "similar": dict(siraces=SI["races"], sinear=f"{SI['sector_balance_s']['similar']:.2f}", sirandom=f"{SI['sector_balance_s']['random']:.2f}", sitime=f"{SI['sector_balance_s']['same_lap_time']:.2f}",
                    siwins=SI["races_where_better_than_random"], sipedal=f"{100 * SI['pedals_differ']['similar']:.1f}", sirandpedal=f"{100 * SI['pedals_differ']['random']:.1f}"),
    "perfect": dict(pesame=f"{PE['same']:,}", pevalues=f"{PE['values']:,}", peshare=f"{100 * PE['share']:.1f}", pefirst=f"{100 * R['perfect_check_first']['share']:.1f}"),
    "progress": dict(prseasons=PR3["seasons_predicted"], prpairs=PR3["pairs"], **{f"pr{k}": f"{v:.3f}" for k, v in PR3["miss_percent"].items()},
                     prgain=f"{PR3['better_than']['still']['value']:.3f}",
                     prlow=plus(PR3["better_than"]["still"]["low"], 3), prhigh=f"{PR3['better_than']['still']['high']:.3f}",
                     profirst=f"{PR['miss_percent']['order']:.2f}", profirstshuffled=f"{PR['miss_percent']['shuffled']:.2f}"),
    "pressure": dict(pbfield=f"{PU['kinds']['behind']['field_change_s']['value']:.2f}", pbraces=PU2["kinds"]["behind"]["races"], prraces=PU2["kinds"]["rain"]["races"],
                     **{f"p{k[0]}{n}": f"{PU2['kinds'][k]['miss_s'][v]:.3f}" for k in ("behind", "last") for n, v in dict(driver="driver", own="own_laps", all="field").items()},
                     pblow=plus(PU2["kinds"]["behind"]["driver_better_than"]["own_laps"]["low"], 3), pbhigh=plus(PU2["kinds"]["behind"]["driver_better_than"]["own_laps"]["high"], 3)),
    "racecraft": dict(raagree=RA["unseen"]["agree"], raevents=RA["unseen"]["events"], raneed=RA["needed"], rafound=RA["unseen"]["overtakes_found"], ralabel=RA["unseen"]["overtakes_labelled"],
                      ralap=f"{RA['lap_1_places']['all']:,}", rasame=f"{RA['lap_1_places']['same']:,}"),
    "overtake": dict(ovraces=OV["races"], ovlaps=f"{OV['laps']:,}", ovpasses=f"{OV['passes']:,}", ovloss=f"{OV['log_loss']:.3f}", ovusual=f"{OV['usual_log_loss']:.3f}",
                     **{f"ov{k}": round(100 * SEV[k]) for k in ("said", "happened", "low", "high")}, ovmonaco=f"{AT_MONACO['expected']:.1f}",
                     ovreal="was none" if not AT_MONACO["passes"] else "was one" if AT_MONACO["passes"] == 1 else f"were {AT_MONACO['passes']}"),
    "following": dict(foraces=FO["close"]["races"], folost=f"{FO['close']['lost_s']['value']:.2f}", folow=f"{FO['close']['lost_s']['low']:.2f}", fohigh=f"{FO['close']['lost_s']['high']:.2f}",
                      **{f"fo{k}": f"{v:.2f}" for k, v in FO["close"]["miss_s"].items()}, foheld=f"{FO['close']['car_ahead_explains_s']['value']:.2f}"),
    "safety": dict(saraces="2024 and 2025", saperiods=SA["periods"], sasame=f"{SA['official']:,}", saplaces=f"{SA['places']:,}", saunder=f"{abs(SA['stops']['under']['value']):.1f}",
                   saclear=f"{abs(SA['stops']['clear']['value']):.1f}", sacheap=f"{SA['stops']['cheaper_by']['value']:.1f}", salow=f"{SA['stops']['cheaper_by']['low']:.1f}",
                   sahigh=f"{SA['stops']['cheaper_by']['high']:.1f}", sastops=SA["stops"]["races"]),
    "turning": dict(turaces=TU["races"], tuloss=f"{TU['log_loss']:.2f}", tuusual=f"{TU['usual_log_loss']:.2f}",
                    tuswings=TU["swings"]["swings"], tuleft=TU["swings"]["left_out"], tufav=round(100 * TU["favourite_won"]["value"]),
                    tulead=round(100 * TU["leader_won"]["value"]),
                    tuclear="" if TU["favourite_better_than_leader"]["low"] > 0 else ", so no difference between the two could be shown",
                    tufixed=round(100 * TU2["seventy"]["corrected"]["happened"]), tufixedsaid=round(100 * TU2["seventy"]["corrected"]["said"]), tufixedloss=f"{TU2['log_loss']['corrected']:.3f}",
                    tuasitwas=f"{TU2['log_loss']['as_it_was']:.3f}", **{f"tu{k}": round(100 * TSE[k]) for k in ("said", "happened", "low", "high")}),
}
OLDER, LATER, PART = DC2["pairs"] - DC2["only_these_seasons"]["pairs"], DC2["only_these_seasons"], DOUBT["drivercar"]
assert TU2["correction_helps"]["low"] < 0 < TU2["correction_helps"]["high"], "the page says that the correction did not help"
NUMBERS |= {
    "driver-or-car": dict(dcknown=5, dcpairs=DC2["pairs"], dcolder=OLDER, dclater=LATER["pairs"], **{f"dc{k}": f"{v:.2f}%" for k, v in dict(
        miss=DC2["miss"]["new"], equal=DC2["miss"]["equal"], old=DC2["miss"]["old_gaps"], part=PART["miss"]["old_gaps_in_part"], latermiss=LATER["miss"]["new"], laterold=LATER["miss"]["old_gaps"],
        gain=DC2["gain_on_equal"]["value"], low=DC2["gain_on_equal"]["low"], high=DC2["gain_on_equal"]["high"], one=DC["miss"]["says"], oneequal=DC["miss"]["equal"],
            oneold=DC["miss"]["old"]).items()},
        dconepairs=DC["pairs"], dcinside=DOUBT["ranges"]["inside"]),
    "rain-switch": dict(ralaps=5, racars=3, raboth=2, rachanges=RN2["changes_measured"], raraces=RN2["races_measured"], raright=round(100 * RN2["right"]["value"]),
    ramost=round(100 * RN2["most"]["value"]),
                        ralow=points(RN2["better_than_most"]["low"]), rahigh=points(RN2["better_than_most"]["high"]), ralater=RN2["only_these_seasons"]["changes_measured"],
                            raone=RN["changes_measured"]),
    "season": dict(serows=SN["rows"], sewrong=SN["wrong"] or "none", sebase=SN["baseline_wrong"]),
    "ask": dict(askkinds=AK["kinds"], askall=A1["questions"], askright=A1["right"], askcan=A1["can"], askwrong=A1["wrong"], askrefused=A1["refused"], asknone=A1["cannot"],
                asknoneright=A1["cannot_right"], asknonewrong=A1["cannot_wrong"] or "none", askbase=A1["baseline_right"], asknow=AK["right"], asknowwrong=AK["wrong"] or "none",
                askoutside=AO["questions"], askoutanswered=AO["answered"], askoutwrong=AO["wrong"], askoutunclear=AO["unclear"], askoutrefused=AO["refused"],
                **{f"asktwo{k}": AO2[k] for k in ("questions", "answered", "wrong", "unclear", "refused")},
                **{f"askthree{k}": AO3[k] or "none" for k in ("questions", "answered", "wrong", "refused", "no_answer")}, askthreecan=AO3["questions"] - AO3["no_answer"],
                **{f"askfour{k}": AO4[k] or "none" for k in ("questions", "answered", "wrong", "refused")}, askfourcan=AO4["questions"] - AO4["no_answer"],
                askfourshare=round(100 * AO4["answered"] / (AO4["questions"] - AO4["no_answer"]))),
    "report": dict(reraces=RR["races"], resentences=f"{RR['sentences']:,}", reuntraced=RR["untraced"] or "no", repodium=RR["podium_right"], reroad=RR["road_podium_right"],
                   releader=f"{RR['leader_right']:,}", relaps=f"{RR['leader_laps']:,}", restops=RR["stops_right"]),
}
UNSEEN3 = [r["id"] for r in races("check_races")]
M3, G3 = {k: v["miss"] for k, v in P3.items() if "miss" in v}, {k: v.get("better_than", v.get("full_better_than")) for k, v in P3.items()}
DRAWN, SECTORS, ORDER = (P3[k] for k in ("drawn_place", "best_sectors", "order_by_speed"))
LED, AROUND = ({k: sum(ORDER[r][f"{a}_{k}"] for r in UNSEEN3) for k in b} for a, b in (("leader", ("laps", "same")), ("around", ("places", "same"))))


def three(name, *keys, digits=3):
    return {f"x{i}": f"{M3[name][k]:.{digits}f}" for i, k in enumerate(keys)}


def low_high(q, digits=3):
    return dict(xlow=plus(q["low"], digits), xhigh=plus(q["high"], digits))


LOOK3 = {
    "fingerprint": dict(xnow=f"{100 - 100 * M3['fingerprint']['mix 0']:.1f}", xmix=f"{100 - 100 * M3['fingerprint']['mix 0.3']:.1f}", xhand=f"{100 - 100 * M3['fingerprint']['mix 1']:.1f}"),
    "teammates": three("teammates", "1.0", "0.0") | dict(xpairs=P3["teammates"]["cases"]) | low_high(G3["teammates"]["0.0"]),
    "pace": three("pace", "all three", "without tyres", "without fuel and track", "without traffic", digits=2) | dict(xraces=P3["pace"]["cases"]),
    "racecraft": dict(xevents=P3["racecraft"]["events"], xraces=P3["racecraft"]["races"], xright=round(100 * P3["racecraft"]["right"]["value"])) | low_high(P3["racecraft"]["better_than_no_pit_stop"]),
    "strengths": dict(xold=P3C["strengths"]["cases"], x0=f"{P3C['strengths']['miss']['1.0']:.3f}", x1=f"{P3C['strengths']['miss']['0.0']:.3f}", x2=f"{P3C['strengths']['miss']['average']:.3f}"),
    "pits": three("pits", "last season counts 0", "average", "last season counts 1", digits=2) | dict(xraces=P3["pits"]["cases"]) | low_high(P3["pits"]["page_before_better_than"]["average"], 2),
    "replay": dict(xmiddle=f"{min(DRAWN[r]['drawn']['middle_m'] for r in UNSEEN3):.0f} to {max(DRAWN[r]['drawn']['middle_m'] for r in UNSEEN3):.0f}",
                   xnine=round(max(DRAWN[r]["drawn"]["nine_of_ten_within_m"] for r in UNSEEN3)),
                   xeven=f"{min(DRAWN[r]['even']['middle_m'] for r in UNSEEN3):.0f} to {max(DRAWN[r]['even']['middle_m'] for r in UNSEEN3):.0f}"),
    "forecast": {f"x{i}": f"{F2['miss_s'][k]['value']:.3f}" for i, k in enumerate(("no_tyres", "trees", "same",
    "line"))} | dict(xin=round(100 * F2["within_range"]["value"])) | low_high(F2["with_tyres_better_by"]),
    "what-if": three("what-if", "1", "0", "nothing", digits=2) | dict(xraces=P3["what-if"]["cases"]) | low_high(G3["what-if"]["0"], 2),
    "strategist": three("strategist", "1", "0", "nothing", digits=2) | dict(xraces=P3["strategist"]["cases"]) | low_high(G3["strategist"]["0"], 2),
    "report": dict(xlaps=LED["laps"], xsame=LED["same"]),
    "limits": dict(xfound=f"{100 * P3['limits']['found']['value']:.1f}", xweeks=P3["limits"]["weekends"], xmap=f"{P3['limits']['wrong_laps_by_weekend']['map']:.1f}",
                   xplain=f"{P3['limits']['wrong_laps_by_weekend']['messages as they are']:.1f}", xlaps=P3["limits"]["deleted_laps"],
                   xturn=round(100 * P3["limits"]["named_turn_has_most_extra_speed"]["value"]), xchance=round(100 * P3["limits"]["chance"])),
    "ghost": three("ghost", "1.0", "0.0") | dict(xraces=P3["ghost"]["cases"]),
    "perfect": dict(xoff=f"{max(SECTORS[r]['off_s'] for r in UNSEEN3):.2f}", xnine=f"{max(SECTORS[r]['nine_of_ten_within_s'] for r in UNSEEN3):.2f}", xn=sum(SECTORS[r]["sectors"] for r in UNSEEN3)),
    "similar": dict(x0=f"{P3C['similar']['miss']['speed 3']:.3f}", x1=f"{P3C['similar']['miss']['time 3']:.3f}", xraces=P3C["similar"]["cases"]),
    "following": three("following", "air", "pace ahead", "pace ahead in part", digits=2),
    "overtake": three("overtake", "all", "only pace"),
    "safety": three("safety", "one", "each", "clear", digits=2) | dict(xplaces=AROUND["places"], xsame=AROUND["same"], xraces=P3["safety"]["cases"]),
}
for k, v in LOOK3.items():
    NUMBERS[k] |= v
BEATS = {"fit": TF2["better_than_without_circuit"]["low"] > 0,
         "upgrades": UP2["shuffled_share"] <= 0.05 and UP2["better_than_middle"]["low"] > 0,
         "development": DE["shuffled_share"] <= 0.05 and min(q[f"better_than_{k}"]["low"] for q in (DE2, DE2["without_monaco_2025"]) for k in ("nothing_develops", "average", "last")) > 0,
         # Over all seasons, not only over the two in which the lean did better: that rule had been too easy.
         "setup": min(DOUBT["setup"]["better_than_straights"]["low"], DOUBT["setup"]["better_than_corners"]["low"]) > 0,
         "reliability": RT2["better_than_field"]["low"] > 0,
         "driver-or-car": min(DC2["gain_on_equal"]["low"], DC2["gain_on_old_gaps"]["low"], PART["gain_on_old_gaps_in_part"]["low"]) > 0, "rain-switch": RN2["better_than_most"]["low"] > 0,
         "season": SN["wrong"] == 0,
         # Its own questions do not count as a pass: whoever wrote them also built the matching.
         # The outside ones decide: in the last set at most 3 wrong answers, and at least half of the questions with an answer answered right.
         "ask": A1["right"] > A1["baseline_right"] and A1["wrong"] + A1["cannot_wrong"] <= 3 and AO4["wrong"] <= 3 and AO4["answered"] >= (AO4["questions"] - AO4["no_answer"]) / 2,
         "report": RR["untraced"] == 0 and RR["podium_right"] == RR["winner_right"] == RR["races"],
         "tyres": W2["better_by"]["low"] > 0, "forecast": F["winner_better_than_line"]["low"] > 0, "pits": B["better_by_s"]["low"] > 0,
         "what-if": min(STOPS[k]["better_than_nothing_changes"]["low"] for k in ("every_stop_judged_from_the_whole_race", "every_stop_judged_before_it", "what_the_page_shows")) > 0,
         "strategist": GAME["within_range"] >= 0.75 and GAME["better_than_nothing_changes"]["low"] > 0,
         "stewards": ST2["model_better_by"]["low"] > 0, "consistency": CO2["better_by"]["low"] > 0, "limits": LI["unseen"]["share"] >= 0.95,
         "mistakes": MI["unseen"]["finder"]["both"] >= MI["unseen"]["finder"]["labelled"] / 2 and MI["unseen"]["finder"]["flagged"] < MI["unseen"]["lap_at_least_0_7_slow"]["flagged"],
         "slow": SL["gains"]["tree minus rule"]["low"] > 0,
         "fingerprint": FI["differences_in_driver_right"][f"{FI['winner']} minus LightGBM on hand-made features"]["100%"]["low"] > 0 and FI["more_than_the_team"][FI["winner"]]["low"] > 0,
         "similar": SI["better_than_random_s"]["low"] > 0, "perfect": PE["share"] >= 0.99, 
         "progress": min(v["low"] for q in (PR3, PR3["without_monaco_2025"]) for v in q["better_than"].values()) > 0,
         "pressure": any(v["drivers_differ"] for v in PU2["kinds"].values()),
         "racecraft": RA["unseen"]["agree"] >= RA["needed"], "overtake": OV["better_than_usual_rate"]["low"] > 0 and SEV["holds"], "following": FO["close"]["better_than_no_loss"]["low"] > 0,
         "safety": SA["share"] >= 0.99, "turning": TU["better_than_the_place"]["low"] > 0 and TSE["holds"],
         "replay": total > 0 and sum(r["wrong"] for r in unseen) / total < 0.01, "teammates": C["teammates"]["better_by_s"]["low"] > 0, "ghost": C["ghost"]["better_by_s"]["low"] > 0,
         "strengths": C["strengths"]["halves"]["better_by_s"]["low"] > 0 and C["strengths"]["trap_agreement"]["low"] > 0,
         "pace": P["better_than_plain_s"]["low"] > 0 and P["better_than_moved_s"]["low"] > 0}

# Round 2, part 3. A feature that lost "passed" in the audit gets it back only if the look at 2024 and 2025 answers yes to every question that failed there,
# and its old check still holds.
AUDIT = json.loads((ROOT / "configs" / "audit.json").read_text(encoding="utf-8"))
SURE = {k: v["low"] > 0 for k, v in {
    "fingerprint": P3["fingerprint"]["page_before_better_than"]["mix 1"], "teammates": G3["teammates"]["0.0"], "ghost": G3["ghost"]["0.0"], "pits": P3["pits"]["page_before_better_than"]["average"],
    "what-if": min(G3["what-if"]["0"], G3["what-if"]["nothing"], key=lambda q: q["low"]), "strategist": min(G3["strategist"]["0"], G3["strategist"]["nothing"], key=lambda q: q["low"]),
    "pace": min(G3["pace"].values(), key=lambda q: q["low"]), "overtake": min(G3["overtake"].values(), key=lambda q: q["low"]),
    "following": min((G3["following"][k] for k in ("no loss", "pace ahead")), key=lambda q: q["low"]), "similar": min(G3["similar"].values(), key=lambda q: q["low"]),
    "forecast": F2["with_tyres_better_by"], "racecraft": P3["racecraft"]["better_than_no_pit_stop"]}.items()}
PUT_RIGHT = {k: {q: SURE[k] for q, v in AUDIT[k]["answers"].items() if v in ("no", "not shown")} for k in SURE} | {
    "replay": {"3": all(DRAWN[r]["drawn"]["middle_m"] < DRAWN[r]["even"]["middle_m"] and DRAWN[r]["drawn"]["nine_of_ten_within_m"] <= 50 for r in UNSEEN3)},
    "perfect": {"3": all(SECTORS[r]["off_s"] <= 0.1 and SECTORS[r]["nine_of_ten_within_s"] <= 0.2 for r in UNSEEN3)},
    "report": {"3": LED["same"] >= 0.95 * LED["laps"] and LED["same"] > sum(ORDER[r]["leader_as_the_lap_before"] for r in UNSEEN3), "4": True},
    "limits": {"1": P3["limits"]["better_than_messages"]["low"] > 0, "3": P3["limits"]["better_than_chance"]["low"] > 0, "5": True},
    "safety": {"3": AROUND["same"] >= 0.95 * AROUND["places"]}, "strengths": {"1": False, "5": False},
    "ask": {"4": AO4["kinds"] == AK["kinds"]}}  # the newest test was made with what the page runs, until a kind of answer is added
for k, v in AUDIT.items():
    failed = {q for q, a in v["answers"].items() if a in ("no", "not shown")}
    assert failed <= set(PUT_RIGHT.get(k, {})), (k, failed)
OLD_CHECK = {k: bool(BEATS[k]) for k in AUDIT}
BEATS |= {k: OLD_CHECK[k] and all(PUT_RIGHT[k].values()) and SURE.get(k, True) for k in AUDIT if k in PUT_RIGHT}
CANNOT_TELL = {"strengths": "too few laps to tell", "report": "too few lead changes to check"}



def played(r, what):
    """One race of the app: how close the simulation is there, and for how many cars it says nothing."""
    gone = len(r["outside"]) + len(r["too_wide"])
    text = f"{r['inside']} of {r['cars']} cars finish within the range of their real plan, and the middle of it is {r['place_miss']:.1f} places off, against {r['nothing_changes']:.1f} for {what}."
    text += " Here it is no better than that." if r["place_miss"] >= r["nothing_changes"] else ""
    return text + (f" No place is shown for {gone} {'car' if gone == 1 else 'cars'} that cannot be simulated." if gone else "")


def tyreless(name, i):
    v = P3[name]["app_races"][i]
    return f" Without tyre wear the simulation is {v['0']:.1f} places off here, with it {v['1']:.1f}." + (" So here tyre wear does not help it." if v["1"] >= v["0"] else "")


def at(r, key):
    return R[r]["app_races"].get(key)


HERE = {}  # what the check gives in each race of the app, on its own
for i, r in ((k, v) for k, v in R["replay_checks"].items() if "published_positions" in v):
    p, c = r["published_positions"], C["app_races"][i]
    HERE[i] = {
        "replay": f"{p['positions'] - p['wrong']:,} of {p['positions']:,} positions agree. Half the time a car is drawn within {DRAWN[i]['drawn']['middle_m']:.0f} m of the place "
                  f"that its own speed gives, and nine times of ten within {DRAWN[i]['drawn']['nine_of_ten_within_m']:.0f} m.",
        "teammates": f"Sector gaps are {c['teammates']['miss_s']:.2f} s off on {c['teammates']['lap_pairs']:,} pairs of laps, against {c['teammates']['even_spread_s']:.2f} s for an even spread.",
        "ghost": f"Sector 2 is {c['ghost']['miss_s']:.2f} s off on {c['ghost']['laps']:,} laps, against {c['ghost']['field_lap_s']:.2f} s for the field's usual lap.",
        "strengths": f"The first half predicts the second to {c['strengths']['miss_from_first_half_s']:.2f} s, against {c['strengths']['miss_field_average_s']:.2f} s when every car is called average."
        + (" Here it is no better than that." if c["strengths"]["miss_from_first_half_s"] >= c["strengths"]["miss_field_average_s"] else ""),
        "what-if": played(S["app_races"][i]["what_if"], "\"nothing changes\"") + tyreless("what-if", i),
        "strategist": played(S["app_races"][i]["game"], "keeping the places at the start of the game") + tyreless("strategist", i),
    }
    if v := at("pace_check", i):
        HERE[i]["pace"] = f"{v['stints']} stints that were left out are predicted to {v['model']:.2f} s, "\
                          f"against {v['plain']:.2f} s for the plain average and {v['moved']:.2f} s for the average moved with the others."
    if v := P3["pits"]["app_races"].get(i):
        HERE[i]["pits"] = f"The stops before this race predict it to {v['last season counts 0']:.2f} s, against {v['average']:.2f} s for calling every team average."
        HERE[i]["pits"] += (" Here it is no better than that." if v["last season counts 0"] >= v["average"] else "")
    if v := at("wear_check", i):
        HERE[i]["tyres"] = f"The season so far predicts a driver's wear here to {v['miss_s_for_10_laps']:.2f} s for 10 laps, against {v['same_line']:.2f} s for one line for everybody."
    if v := F2["app_races"].get(i):
        HERE[i]["forecast"] = f"On {v['forecasts']:,} forecasts it is {v['miss_s']:.2f} s off, against {v['line_s']:.2f} s for the straight line "\
                              f"and {v['no_change_s']:.2f} s for no change. The range held {100 * v['within_range']:.0f}% of the real laps."
        HERE[i]["forecast"] += (
            " It should hold 80%, so do not rely on it in this race." if v["within_range"] < 0.7 else "")

    v = ST["app_races"][i]
    HERE[i]["stewards"] = f"The agent answered {v['answered']} of {v['cases']} incidents and was right in {round(v['answered'] * v['right_when_answered'])} of them. "\
                          f"Always saying \"no penalty\" would be right in {round(v['answered'] * v['always_no_penalty_on_the_answered'])}."
    HERE[i]["stewards"] += "" if v["right_when_answered"] > v["always_no_penalty_on_the_answered"] else " Here it is no better than that."
    v = CO["app_races"][i]
    HERE[i]["consistency"] = f"For {v['cases']} incidents with enough older cases, similar ones ended the same way in {100 * v['similar_agree']:.0f}%, "\
                              f"and any with the same offence in {100 * v['random_agree']:.0f}%."
    HERE[i]["consistency"] += "" if v["similar_agree"] > v["random_agree"] else " Here similar cases say less than that."
    v = LI["app_races"][i]
    HERE[i]["limits"] = f"{v['found']} of {v['listed']} lap times on the FIA's lists are on this map."
    if v := P3["limits"]["app_races"].get(i):
        HERE[i]["limits"] += f" On {v['named_turn_has_most_extra_speed'] or 'none'} of {v['deleted_laps']} deleted race laps that could be checked, "\
                              "the car was unusually quick at the named turn above all."
    v = MI2["labelled_by_eye"]["app_races"][i]
    HERE[i]["mistakes"] = f"Of {v['laps']} laps labelled here, {v['mistakes'] or 'none'} looked like a mistake. The finder picked {v['picked'] or 'none'}"\
                          + (f", {v['both'] or 'none'} of them labelled as one." if v["picked"] else ".")
    v, own = PG[i], SL["app"]["by_race"].get(i)
    HERE[i]["slow"] = f"The timing data explains {v['facts']} of {v['slow_laps']} slow laps. Of the other {v['slow_laps'] - v['facts']}, "\
                      f"{v['says_something']} look most like one of our artificial faults, "\
                      f"and for {v['only_differences']} the page only lists what was measured differently. "
    HERE[i]["slow"] += (f"On {own['cases']} artificial faults at this circuit, it is right in {100 * own['right_when_it_does']:.0f}% of those for which it says something." if own
                        else "The track was wet, so no artificial faults could be made here to test it.")
    v = R["fingerprint_races"]["app_races"][i]
    HERE[i]["fingerprint"] = f"It names the right driver in {100 * v['right']:.0f}% of {v['corners']:,} corners, "\
                             f"against {100 * v['lightgbm']:.0f}% for LightGBM and {100 * v['chance']:.0f}% by guessing. "\
                             f"Between teammates it prefers the right one in {100 * v['against_teammate']:.0f}%."
    v = SI["app_races"][i]
    HERE[i]["similar"] = f"For the {v['laps']} laps offered here, the closest ones are {v['similar']:.2f} s apart in how the time splits "\
                         f"over the sectors, against {v['random']:.2f} s for random laps "\
                         f"and {v['same_lap_time']:.2f} s for laps with the same lap time."
    v = PE["app_races"][i]
    HERE[i]["perfect"] = "There is no official list of best sectors for this weekend in our source. Every best lap in the FIA's classification agrees with ours: "\
                         + " and ".join(f"{q['same_best_lap']} of {q['in_the_classification']} in {'the race' if s == 'Race' else 'qualifying'}" for s, q in v.items()) + "."
    v = SECTORS[i]
    HERE[i]["perfect"] += f" By the cars' own speed, the best sectors of this race are typically {v['off_s']:.2f} s off the official ones."
    v = PR["app_races"][i]
    HERE[i]["progress"] = f"For {v['pairs']} pairs of teammates, the season so far misses the gap in this race by {v['miss_season']:.2f}% "\
                          f"of the lap time, against {v['miss_level']:.2f}% for calling them level."
    v = PU["app_races"][i]
    HERE[i]["pressure"] = f"With a car close behind, {v['behind']['drivers']} drivers lost {v['behind']['change_s']:.2f} s a lap on average. "\
                          f"A driver's earlier figure misses this by {v['behind']['miss_s']['driver']:.2f} s, "\
                          f"no change by {v['behind']['miss_s']['own_laps']:.2f} s. For the last 10 laps it is {v['last']['miss_s']['driver']:.2f} s and {v['last']['miss_s']['own_laps']:.2f} s"
    HERE[i]["pressure"] += f", and in the rain {v['rain']['miss_s']['driver']:.2f} s and {v['rain']['miss_s']['own_laps']:.2f} s." if v["rain"] else ". It did not rain."
    v = RA["app_races"][i]
    HERE[i]["racecraft"] = f"It agrees with {v['agree']} of {v['events']} events labelled in this race. "\
                           f"{v['overtakes_found']} of the {v['overtakes_labelled']} labelled overtakes are counted."
    HERE[i]["racecraft"] += " The others fell on laps with a yellow flag or right after a restart, so here it misses passes." if v["overtakes_found"] < v["overtakes_labelled"] else ""
    v = OV["app_races"][i]
    HERE[i]["overtake"] = f"The chances add up to {v['expected']:.1f} passes on {v['laps']} laps, and there {'was' if v['passes'] == 1 else 'were'} {v['passes'] or 'none'}. "\
                          f"Log loss {v['log_loss']:.3f}, "\
                          f"against {v['usual_log_loss']:.3f} for the usual rate." + (" Here it is no better than that." if v["log_loss"] >= v["usual_log_loss"] else "")
    v = FO["close"]["app_races"][i]
    HERE[i]["following"] = "The race was driven on tyres for the wet, so nothing is compared." if v is None else \
        f"The average team lost {v['lost']:.2f} s a lap less than a second behind another car. "\
        f"The average of earlier seasons misses a team's loss here by {v['field']:.2f} s, no loss by {v['none']:.2f} s."
    v = SA["app_races"][i]
    HERE[i]["safety"] = "There was no period that can be measured in this race." if not v["periods"] else \
        f"The places before and after {v['periods']} periods agree with the positions published by Jolpica for {v['official']} of {v['places']} cars."
    if ORDER[i]["around_places"]:
        HERE[i]["safety"] += f" By the cars' own speed, {ORDER[i]['around_same']} of the {ORDER[i]['around_places']} places that could be checked are the same."
    v = TU["app_races"][i]
    HERE[i]["turning"] = f"The favourite was the later winner on {100 * v['favourite_won']:.0f}% of the laps, the leader on {100 * v['leader_won']:.0f}%. "\
                         f"Log loss {v['log_loss']:.2f}, against {v['usual_log_loss']:.2f} for place and stage. "\
                         f"{v['swings']['left_out'] or 'None'} of {v['swings']['swings']} moves of 20 points or more {'was' if v['swings']['left_out'] == 1 else 'were'} mostly undone and left out."

    v, season = TF2["app_races"][i], i[:4]
    page = {k: json.loads((ROOT / "web" / "public" / "data" / "races" / f"{i}-{k}.json").read_text(encoding="utf-8")) for k in ("upgrades", "drivercar")}
    HERE[i]["fit"] = "It rained, so there is no race pace to check the expected order with." if v is None else \
        f"The expected pace misses a team by {v['without_circuit']:.2f}% of a lap, against {v['last']:.2f}% for the last race and {v['average']:.2f}% for the season so far. "\
        f"With the circuit it would be {v['fit']:.2f}%." \
        + ("" if v["without_circuit"] < min(v["last"], v["average"]) else " Here it is not better than both.")
    found, less = ([(n, t["change"]) for n, t in page["upgrades"]["teams"].items() if t["reported"]],
        sorted(n for n, t in page["upgrades"]["teams"].items() if (t.get("without") or {}).get("reported")))
    HERE[i]["upgrades"] = f"The whole season of {season} is used, not this race alone. In it, {len(found) or 'no'} {'team has' if len(found) == 1 else 'teams have'} a change that stands out" \
        + (", second half against first: " + ", ".join(f"{n} ({plus(c['size'])}%, in qualifying {plus(c['qualifying'])}%)" for n, c in found) if found else "") + "." \
        + (f" Without Monaco: {', '.join(less) or 'none'}." if season == "2025" else "")
    found = [f for f in DE["found"] if str(f["year"]) == season]
    less = sorted(f"{f['team']} ({plus(f['percent'])}%)" for f in DE["without_monaco_2025"]["teams"] if f["reported"])
    HERE[i]["development"] = f"The whole season of {season} is used, not this race alone. In it, {len(found) or 'no'} {'team has' if len(found) == 1 else 'teams have'} a clear trend" \
        + (": " + ", ".join(f"{f['team']} ({plus(f['percent'])}%, in qualifying {plus(f['qualifying'])}%)" for f in found) if found else "") + "." \
        + (f" Without Monaco: {', '.join(less) or 'none'}." if season == "2025" else "")
    v = DE2["app_races"][i]
    HERE[i]["development"] += " It rained in this race, so it cannot test recent form." if v is None else \
        f" Recent form misses a team's pace in this race by {v['development']:.2f}%, a form in which nothing develops by {v['nothing_develops']:.2f}%." \
        + ("" if v["development"] < v["nothing_develops"] else " So here it does not help.")
    v, w = SU2["official"]["app_races"][i], SU2["v_trap"]["app_races"][i]
    HERE[i]["setup"] = "It rained, so there is nothing to compare." if v is None else \
        f"The order on the straights agrees with the official speed trap in qualifying at {plus(w['straights'])} (1 is the same order, 0 is chance)."
    v = RT2["app_races"][i]
    HERE[i]["reliability"] = f"Of {v['starts']} cars that started, {v['failed'] or 'none'} stopped because the car failed. The average of all teams gave {v['by_field']:.1f}."
    by = {}
    for x in page["drivercar"]["drivers"]:
        if x["driver"] and x["day"] is not None:
            by.setdefault(x["team"], []).append(x)
    two = [(a["day"] - b["day"], a["driver"][0] - b["driver"][0]) for a, b in (q for q in by.values() if len(q) == 2)]
    HERE[i]["driver-or-car"] = "It rained, so the pace of this day is not split. The parts come from the races and qualifyings before it." if not two else \
        f"The gaps between {len(two)} pairs of teammates on this day are missed by {sum(abs(r - s) for r, s in two) / len(two):.2f}%, against {sum(abs(r) for r,
            _ in two) / len(two):.2f}% if teammates were equal." \
        + (" Some cars drove slowly on purpose here, so these gaps are not normal ones." if i == "2025-monaco" else "")
    assert not RN["app"][i]["changes"]
    HERE[i]["rain-switch"] = "Most cars never changed to another kind of tyre in this race, so there is nothing to check."
    w = A1["app"][i]
    HERE[i]["ask"] = f"Of {w['questions']} test questions about this race, the first run answered {w['right']} right and {w['wrong'] or 'none'} wrong. The outside questions were not counted by race."
    v = RR["app"][i]
    HERE[i]["report"] = f"The report's plain facts take {v['sentences']} sentences here. The winner and the podium are right, " \
                        f"the leader is right on {v['leader_laps'] - len(v['leader_wrong'])} of {v['leader_laps']} laps, " \
                        f"and the laps of the winner's stops {'are the same as' if v['stops'] else 'differ from'} the published ones."
    assert v["podium"] and v["winner"]
    s_ = SN["seasons"][i[:4]]
    HERE[i]["season"] = f"The page shows the season of {i[:4]}. All {s_['drivers']['rows']} drivers and {s_['teams']['rows']} teams have their official place and total."
    assert not s_["drivers"]["wrong"] and not s_["teams"]["wrong"]

# What failed, where it was not the comparison with the baseline.
SHORT = {"turning": "beat its baseline, but its chances are too low"} if TU["better_than_the_place"]["low"] > 0 and not TSE["holds"] and TSE["happened"] > TSE["said"] else {}
ENOUGH = 10  # real positive cases that a check needs before it can pass or fail
SHORT |= {"upgrades": "found changes, but not the race they began"} if UP2["shuffled_share"] <= 0.05 and not BEATS["upgrades"] else {}
SHORT |= {"ask": "rarely wrong, but refuses most outside questions"} if AO4["wrong"] <= 3 and not BEATS["ask"] else {}
SHORT |= {k: v for k, v in {"forecast": "did not beat the same forecast without tyres", "racecraft": "no better than a simpler count", "limits": "nothing could confirm the turn",
                            "safety": "a second source agreed too rarely"}.items() if not BEATS[k]}
SHORT |= {k: "did not beat a simpler baseline" for k in ("fit", "setup", "reliability", "rain-switch", "progress") if not BEATS[k]}
assert all((UP2["without_monaco_2025"][k]["low"] > 0) == (UP2[k]["low"] > 0) for k in ("better_than_middle",)), "the text says that Monaco 2025 does not change this"
POSITIVES = {"upgrades": UP2["reported"], "mistakes": MI2["labelled_by_eye"]["unseen"]["mistakes"] + MI2["usable_in_2024_and_2025"], "stewards": ST["all"]["penalties"],
             "driver-or-car": DC2["pairs"], "rain-switch": RN2["changes_measured"]}
ROUND_2 = {"stewards", "consistency", "slow", "mistakes", "tyres", "pressure", "progress",
           "fit", "upgrades", "development", "setup", "reliability", "turning", "driver-or-car", "rain-switch"} | set(AUDIT)
ARTIFICIAL = {"slow"}  # no real case can be checked, so the check neither passes nor fails
out, app = [], {}
TWICE = LOCKED.results()
for f in json.loads((ROOT / "configs" / "features.json").read_text(encoding="utf-8")):
    row = {k: f[k] for k in ("n", "name", "group", "starts_with", "checked_against")}
    if "id" in f:
        check, weakness, least, brief = (f[k].format(**NUMBERS[f["id"]]) for k in ("check", "weakness", "least", "brief"))
        here = {i: v[f["id"]] for i, v in HERE.items() if f["id"] in v}
        ok = bool(BEATS[f["id"]])
        few = POSITIVES.get(f["id"], ENOUGH) < ENOUGH or f["id"] in CANNOT_TELL and not ok
        made = f["id"] in ARTIFICIAL
        so_far = "round 2 tried" if f["id"] in ROUND_2 else "round 1 done"
        state = so_far + (", too few cases to tell" if few else ", checked on artificial faults only" if made else (", passed" if f["id"] in ROUND_2 else "") if ok else
                          f", {SHORT['ask']}" if f["id"] == "ask" and "ask" in SHORT else ", its check failed")
        row |= dict(state=state, passed_its_check=None if few or made else ok,
                    points={p: "done" for p in POINTS} | dict(page="works on a phone; its full animation comes in round 3"),
                    question=f["question"], least=least, check=check, weakness=weakness, in_the_app=here)
        app[f["id"]] = {k: f[k] for k in ("n", "name", "group", "path", "question", "related")} | dict(
            state=CANNOT_TELL.get(f["id"], "too few cases to tell") if few else "checked on artificial faults only" if made else "passed" if ok else SHORT.get(f["id"], "did not beat its baseline"),
            least=least, check=check, weakness=weakness, here=here, brief=brief, limit=f["limit"], fan=f["fan"])
        if TWICE:  # the locked test on 2026: a failure takes "passed" away, and nothing else changes the state
            i, page = f["id"], app[f["id"]]
            if i in TWICE[0]:
                v = TWICE[0][i]["verdict"]
                page["tests"] = dict(before=page["state"], locked=LOCKED.verdict_words(v) if v.split()[0] in ("holds", "does") else v, said=LOCKED.said(i, *TWICE), line=LOCKED.short(i, TWICE[0]))
                page["state"] = LOCKED.after(page["state"], v)
                if page["state"] != page["tests"]["before"]:
                    row |= dict(state=f"{so_far}, {page['state']}", passed_its_check=False)
                row |= dict(before_2026=page["tests"]["before"], in_2026=v, line_2026=page["tests"]["line"])
            elif i == "strategist":
                page["tests"] = dict(before=page["state"], locked="no verdict of its own", said=LOCKED.game(*TWICE), line=LOCKED.wear(TWICE[0]["what-if"]["beat_the_strategist_for_information"]))
                row |= dict(line_2026=page["tests"]["line"])
        if app[f["id"]]["state"] == "passed" and (gone := FACTS.lost(f["id"])):  # it missed a limit of the check against facts of 2026
            app[f["id"]] |= dict(state=gone["state"], lost=gone["line"])
            row |= dict(state=f"{so_far}, {gone['state']}", passed_its_check=False, line_2026=f"Not in the locked test. {gone['line']}")
        app[f["id"]]["result"] = {True: "passed", False: "failed", None: "artificial" if made else "few"}[row["passed_its_check"]]
    else:
        row |= dict(state="not started", points={p: "to do" for p in POINTS})
    out.append(row)
(ROOT / "results" / "features.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
LONG = ("check", "here", "least", "weakness", "tests")  # read at the foot of a page only, so they are a file of their own that comes after the page
long = {i: {k: f[k] for k in LONG if k in f} for i, f in app.items()}
short = {i: {k: ({a: b for a, b in v.items() if a != "said"} if k == "tests" and v else v) for k, v in f.items() if k not in LONG or k == "tests"} for i, f in app.items()}
for name, data in (("features", short), ("features-long", long)):
    (ROOT / "web" / "src" / "lib" / f"{name}.json").write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
(ROOT / "web" / "src" / "lib" / "drawn.json").write_text(json.dumps({i: dict(middle=round(DRAWN[i]["drawn"]["middle_m"]), nine=round(DRAWN[i]["drawn"]["nine_of_ten_within_m"]),
                                                                              ghost=round(P3["ghost"]["app_races"][i]["1.0"], 2)) for i in P3["ghost"]["app_races"]}, indent=1) + "\n",
                                                                                  encoding="utf-8", newline="\n")
(ROOT / "results" / "audit_after.json").write_text(json.dumps({k: dict(n=v["n"], lost=v["loses"], put_right=PUT_RIGHT.get(k, {}), old_check_holds=OLD_CHECK[k], passed_now=bool(BEATS[k]))
                                                              for k, v in AUDIT.items()}, indent=1) + "\n", encoding="utf-8", newline="\n")
shown = dict(what_if={i: v["what_if"] for i, v in S["app_races"].items()}, game={i: v["game"] for i, v in S["app_races"].items()}, forecast=F2["app_races"])
(ROOT / "web" / "src" / "lib" / "chain-scores.json").write_text(
    json.dumps(dict(safety={k: SA["stops"][k]["value"] for k in ("under", "clear")}), indent=1) + "\n", encoding="utf-8", newline="\n")
(ROOT / "web" / "src" / "lib" / "ask-score.json").write_text(json.dumps({k: A1[k] for k in ("can", "right", "wrong", "refused", "cannot", "cannot_right")}
                                                               
    | dict(kinds=AK["kinds"], now_right=AK["right"], now_wrong=AK["wrong"], outside=[{k: v.get(k, 0) for k in ("questions", "answered", "wrong", "unclear", "refused",
        "no_answer")} for v in (AO, AO2, AO3, AO4)]), indent=1) + "\n",
    encoding="utf-8", newline="\n")
(ROOT / "web" / "src" / "lib" / "looks.json").write_text(json.dumps(LOOKS, indent=1) + "\n", encoding="utf-8", newline="\n")
(ROOT / "web" / "src" / "lib" / "simulated.json").write_text(json.dumps(shown, indent=1) + "\n", encoding="utf-8", newline="\n")
for f in app.values():
    print(f["name"], "|", f["check"], *(f"\n    {i}: {v}" for i, v in f["here"].items()))
print({s: sum(r["state"] == s for r in out) for s in dict.fromkeys(r["state"] for r in out)}, {k: bool(v) for k, v in BEATS.items()})
