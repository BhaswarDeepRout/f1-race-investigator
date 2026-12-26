"""Why is this car slow? The ten checks, and the recipes that put an artificial fault into a real lap. Written down before any training.

Every recipe changes the speed, throttle and brake of a normal lap so that it takes a chosen time longer, and sets what the timing data would show. The car still obeys how hard cars
accelerate and brake in that race. Artificial faults alone do not prove that anything works in a real race.
"""

import numpy as np

CAUSES = ["tyre wear", "traffic", "lifting to save fuel or energy", "loss of power", "loss of grip or damage", "braking problem", "driver mistake", "flags", "weather", "pit stop",
          "not enough evidence"]
CHECKS = {"tyres": 2, "ahead": 2, "flags": 1, "weather": 3, "straights": 3, "corners": 5, "braking": 3, "throttle": 2, "mate": 2, "pits": 2}  # name: how many numbers it reads
NAMES = list(CHECKS)
START = 2  # known before any check: the time lost on this lap, and how much of it is new since the two laps before
TELEMETRY = ("straights", "corners", "braking", "throttle")
WIDTH = sum(CHECKS.values())
AT = {k: slice(sum(list(CHECKS.values())[:i]), sum(list(CHECKS.values())[: i + 1])) for i, k in enumerate(CHECKS)}
SIZES = {"train": ((0.8, 1.2), (1.8, 3.0)), "held out": ((1.2, 1.8), (3.0, 4.5))}  # seconds lost on the lap
HELD_TRACKS = ("sao-paulo-grand-prix", "brazilian-grand-prix", "abu-dhabi-grand-prix", "monaco-grand-prix")  # never in training: the circuits of the app and of the unseen races
HELD_PAIR = ("tyre wear", "traffic")  # the one combined fault, only for testing


# --- The checks -------------------------------------------------------------------------------------------------------------------

def shape(usual: np.ndarray, corners: list[float], step: float) -> dict:
    """What a circuit is made of, from the driver's usual lap: corners with their slowest place, straights between them, and places of hard braking."""
    v, n = usual[:, 0], len(usual)
    v = np.interp(np.arange(n), np.flatnonzero(np.isfinite(v)), v[np.isfinite(v)])
    at, wide, spots = [round(c * n) for c in corners], int(80 / step), []
    for k in at:
        lo, hi = max(0, k - wide), min(n, k + wide + 1)
        s = lo + int(v[lo:hi].argmin())
        if not spots or s - spots[-1] > wide // 2:
            spots.append(s)
    ends = [0, *spots, n - 1]
    straights = [(a, b) for a, b in zip(ends, ends[1:]) if (b - a) * step >= 350]
    brakes = []
    for s in spots:
        lo = max(0, s - int(350 / step))
        top = lo + int(v[lo : s + 1].argmax())
        if v[top] - v[s] >= 80:
            brakes.append((top, s))
    return dict(spots=np.array(spots), speed=v[spots], straights=straights, brakes=brakes)


def telemetry(now: np.ndarray, usual: np.ndarray, sh: dict, lost: np.ndarray, step: float) -> np.ndarray:
    """The numbers of the four telemetry checks, scaled to about one. `lost` is the time lost on each step."""
    v, u = now[:, 0], usual[:, 0]
    half = [(a, (a + b) // 2, b) for a, b in sh["straights"]] or [(0, len(v) // 2, len(v))]
    with np.errstate(all="ignore"):
        top = np.nanmedian([np.nanmax(v[a:b]) - np.nanmax(u[a:b]) for a, _, b in half])
        first = np.nanmedian([np.nanmedian(v[a:m] - u[a:m]) for a, m, _ in half])
        late = np.nanmedian([np.nanmedian(v[m:b] - u[m:b]) for _, m, b in half])
        w = int(40 / step)
        drop = np.array([np.nanmin(v[max(0, s - w) : s + w + 1]) - np.nanmin(u[max(0, s - w) : s + w + 1]) for s in sh["spots"]])
        by = [np.nanmedian(drop[m]) if m.any() else 0.0 for m in (sh["speed"] < 120, (sh["speed"] >= 120) & (sh["speed"] <= 200), sh["speed"] > 200)]
        near = np.array([np.nansum(lost[max(0, s - int(150 / step)) : s + int(250 / step)]) for s in sh["spots"]])
        alone = (near.max() - np.partition(near, -2)[-2] if len(near) > 1 else near.max()) if len(near) else 0.0
        start, length, force = [], [], []
        for a, b in sh["brakes"]:
            on = [np.flatnonzero(np.nan_to_num(p[a : b + 1, 2]) > 0.5) for p in (now, usual)]
            if len(on[0]) and len(on[1]):
                start.append((on[0][0] - on[1][0]) * step)
                length.append((len(on[0]) - len(on[1])) * step)
            fall = [np.nanmax(np.r_[0, -np.diff(p[a : b + 1, 0])]) for p in (now, usual)]
            force.append(fall[0] - fall[1])
        full = np.nanmean(now[:, 1] > 95) - np.nanmean(usual[:, 1] > 95)
        coast = (np.nansum((now[:, 1] < 20) & (now[:, 2] < 0.5) & (v > 180)) - np.nansum((usual[:, 1] < 20) & (usual[:, 2] < 0.5) & (u > 180))) * step
    out = np.array([top / 10, first / 10, late / 10, *(x / 10 for x in by), near.max() if len(near) else 0.0, alone, *(np.median(x) / 20 if x else 0.0 for x in (start, length)),
                    np.median(force) / 5 if force else 0.0, full * 10, coast / 200])
    return np.clip(np.nan_to_num(out), -4, 4)


def timing(tyre_age, wear_s, ahead, ahead_end, flag, rain, wet, field, mate, pit_in, pit_out) -> dict:
    """The numbers of the checks that need no telemetry. `flag` is 0 clear, 1 yellow, 2 safety car, virtual safety car or red flag."""
    close = [max(0.0, 1 - g / 3) if np.isfinite(g) else 0.0 for g in (ahead, ahead_end)]
    known = float(np.isfinite(mate))
    return dict(tyres=[min(tyre_age, 60) / 30, min(wear_s, 4)], ahead=close, flags=[flag / 2], weather=[float(rain), float(wet), float(np.clip(field, -2, 6)) / 2],
                mate=[float(np.clip(mate if known else 0, -4, 6)) / 2, known], pits=[float(pit_in), float(pit_out)])


def row(tele: np.ndarray | None, side: dict) -> tuple[np.ndarray, np.ndarray]:
    """All readings of a case in the order of CHECKS, and which checks could be read."""
    x, can = np.zeros(WIDTH), np.ones(len(NAMES))
    for k, v in side.items():
        x[AT[k]] = v
    if tele is None:
        for k in TELEMETRY:
            can[NAMES.index(k)] = 0
    else:
        x[AT["straights"].start : AT["throttle"].stop] = tele
    return x, can


def opening(loss: float, before: list[float]) -> np.ndarray:
    """What the agent knows before any check: time lost, and how much of it is new."""
    old = [b for b in before if np.isfinite(b)]
    return np.array([min(loss, 8) / 3, np.clip(loss - np.mean(old), -4, 8) / 3 if old else 0.0])


# --- The recipes ------------------------------------------------------------------------------------------------------------------

BINS = np.arange(0, 380, 10)


def limits(speed: np.ndarray, throttle: np.ndarray, brake: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """How much speed squared a car gains on 8 m at full throttle, and loses under braking, by speed. From all laps of a race."""
    e = speed**2
    d, v = np.diff(e, axis=1), speed[:, :-1]
    gain, fall = np.zeros(len(BINS)), np.zeros(len(BINS))
    for i, b in enumerate(BINS):
        at = (v >= b) & (v < b + 10)
        g, f = d[at & (throttle[:, :-1] > 95) & (d > 0)], -d[at & (brake[:, :-1] > 0.5) & (d < 0)]
        gain[i], fall[i] = np.percentile(g, 85) if len(g) >= 20 else np.nan, np.percentile(f, 85) if len(f) >= 20 else np.nan
    for x in (gain, fall):
        ok = np.isfinite(x)
        x[~ok] = np.interp(BINS[~ok], BINS[ok], x[ok])
    return gain, fall


def drive(cap: np.ndarray, gain: np.ndarray, fall: np.ndarray, pull, stop) -> np.ndarray:
    """Speed of each lap that stays under `cap` and never accelerates or brakes harder than allowed. `pull` and `stop` scale that, by lap or by place."""
    e, (m, n) = np.minimum(cap, 380) ** 2, cap.shape
    pull, stop = np.broadcast_to(pull, (m, n)), np.broadcast_to(stop, (m, n))
    for i in range(n - 1):
        k = np.minimum(np.sqrt(e[:, i]) / 10, len(BINS) - 1).astype(int)
        e[:, i + 1] = np.minimum(e[:, i + 1], e[:, i] + gain[k] * pull[:, i])
    for i in range(n - 2, -1, -1):
        k = np.minimum(np.sqrt(e[:, i + 1]) / 10, len(BINS) - 1).astype(int)
        e[:, i] = np.minimum(e[:, i], e[:, i + 1] + fall[k] * stop[:, i])
    return np.sqrt(np.maximum(e, 25))


def recipe(cause: str, s: np.ndarray, base: np.ndarray, sh: list[dict], step: float, plan: dict) -> tuple:
    """Speed cap, pull and stop for severities `s` (0 to 1) of one cause. `plan` holds the random choices of each lap, so that only the severity changes while the wanted time is searched."""
    m, n = base.shape[:2]
    v, x = base[:, :, 0].copy(), np.arange(n)[None]
    s = s[:, None]
    grip, fast = np.zeros((m, n)), np.zeros((m, n))
    for i, z in enumerate(sh):  # 1 in the corners, fading out over 60 metres, and how fast each corner is
        for spot, speed in zip(z["spots"], z["speed"]):
            near = np.clip(1 - np.abs(x[0] - spot) * step / 60, 0, 1) ** 0.5
            grip[i], fast[i] = np.maximum(grip[i], near), np.where(near > 0, np.clip((speed - 80) / 170, 0, 1), fast[i])
    slow_part, pull, stop = v < 180, np.ones((m, n)), np.ones((m, n))
    if cause == "tyre wear":
        return v * (1 - 0.35 * s * grip), pull - 0.6 * s * slow_part, stop
    if cause == "loss of grip or damage":
        return v * (1 - s * grip * (0.12 + 0.4 * fast)) * (1 - 0.04 * s), pull, stop
    if cause == "traffic":
        share = np.ones((m, n))
        for i, z in enumerate(sh):  # each corner has its own share of the loss
            share[i] = plan["share"][i][np.abs(x[0][:, None] - z["spots"][None]).argmin(1)]
        return v * (1 - 0.45 * s * grip * share) * (1 + plan["tow"][:, None] * (1 - grip)), pull - 0.45 * s * slow_part, stop - 0.5 * s * plan["dirty"][:, None]
    if cause == "weather":
        return v * (1 - 0.45 * s * grip) * (1 - 0.05 * s), pull - 0.35 * s, stop - 0.4 * s
    if cause == "loss of power":
        return v * (1 - 0.18 * s * (v > 150) * (v - 150) / 150), pull - 0.75 * s * (v > 120), stop
    if cause == "braking problem":
        return v, pull, stop - 0.8 * s
    if cause == "lifting to save fuel or energy":
        cap = v.copy()
        for i, z in enumerate(sh):
            for top, spot in [b for b, use in zip(z["brakes"], plan["where"][i]) if use]:
                go = int(s[i, 0] * 450 / step)
                a = max(0, top - go)
                k = np.arange(a, spot)
                cap[i, a:spot] = np.minimum(cap[i, a:spot], v[i, a] * np.exp(-0.011 * (k - a)))
        return cap, pull, stop
    if cause == "driver mistake":
        cap = v.copy()
        for i, z in enumerate(sh):
            spot = z["spots"][plan["corner"][i] % len(z["spots"])]
            a, b = spot - int(plan["early"][i] * 30 / step), spot + int((30 + 90 * plan["long"][i]) / step)
            cap[i, max(0, a) : b] = np.minimum(cap[i, max(0, a) : b], v[i, spot] * (1 - 0.75 * s[i, 0]))
        return cap, pull, stop
    if cause == "flags":
        a = (plan["from"] * n).astype(int)[:, None]
        inside = (x >= a) & (x < a + (plan["zone"] / step)[:, None])
        inside = np.where(plan["whole"][:, None], True, inside)
        return v * (1 - np.where(plan["whole"][:, None], 0.35, 0.6) * s * inside), pull, stop
    if cause == "pit stop":
        a, w = np.where(plan["into"], n - int(0.05 * n), 0)[:, None], int(0.05 * n)
        return np.where((x >= a) & (x < a + w), v * (1 - 0.9 * s), v), pull, stop
    return v * (1 - 0.12 * s), pull, stop  # a little slower everywhere: nothing points to a cause


BIG = {"train": ((5, 9), (14, 24), (32, 40)), "held out": ((9, 14), (24, 32))}  # seconds lost behind the safety car, or on a lap out of the pits
ENTRY = {"train": ((1, 3), (5, 9)), "held out": ((3, 5), (9, 14))}  # and on a lap into the pits: the stop itself counts for the next lap
SHOWN_BY_TIMING = ("tyre wear", "traffic", "flags", "weather", "pit stop")  # these can be named without telemetry


def wanted(cause: str, size: str, m: int, rng) -> dict:
    """Seconds to lose for `m` cases, and what telemetry and timing must agree on: a flag over the whole lap, and into or out of the pits."""
    whole = (cause == "flags") & (rng.random(m) < 0.5)
    into = rng.random(m) < 0.5
    ranges = [ENTRY[size] if cause == "pit stop" and i else BIG[size] if cause == "pit stop" or w else SIZES[size] for w, i in zip(whole, into)]
    return dict(want=np.array([rng.uniform(*r[rng.integers(len(r))]) for r in ranges]), whole=whole, into=into)


def plan_for(m: int, corners: int, rng) -> dict:
    return dict(tow=rng.uniform(0, 0.03, m), where=rng.random((m, 40)) < 0.5, corner=rng.integers(0, max(corners, 1), m), early=rng.random(m), long=rng.random(m), into=rng.random(m) < 0.5,
                zone=rng.uniform(300, 1200, m), whole=np.zeros(m, bool), dirty=rng.random(m), share=rng.random((m, 40)), **{"from": rng.uniform(0, 0.8, m)})


def put_in(causes: list[str], base: np.ndarray, sh: list[dict], step: float, want: np.ndarray, gain, fall, rng, whole=None, into=None) -> np.ndarray:
    """Laps `base` (laps, places, channels) with one cause, or two together, that lose `want` seconds. The severity is found by halving."""
    m, n = base.shape[:2]
    plan, t0 = plan_for(m, max(len(z["spots"]) for z in sh), rng), (step * 3.6 / np.maximum(base[:, :, 0], 15)).sum(1)
    plan |= {k: v for k, v in (("whole", whole), ("into", into)) if v is not None}
    if "lifting to save fuel or energy" in causes:  # at least the first hard braking zone
        plan["where"][:, 0] = True

    def lap(s):
        cap, pull, stop = base[:, :, 0].copy(), np.ones((m, n)), np.ones((m, n))
        for c in causes:
            a, b, d = recipe(c, s, base, sh, step, plan)
            tow = a > base[:, :, 0]  # behind another car the straights are a little faster
            cap = np.where(tow & (len(causes) == 1), a, np.minimum(cap, a))
            pull, stop = np.minimum(pull, b), np.minimum(stop, d)
        room = 1.15  # laps are not always at the limit, so an untouched lap must stay as it was
        return np.minimum(drive(cap, gain * room, fall * room, np.maximum(pull, 0.1), np.maximum(stop, 0.12)), cap)

    lo, hi = np.zeros(m), np.ones(m)
    for _ in range(11):
        mid = (lo + hi) / 2
        t = (step * 3.6 / np.maximum(lap(mid), 15)).sum(1) - t0
        lo, hi = np.where(t < want, mid, lo), np.where(t < want, hi, mid)
    s = (lo + hi) / 2
    out = base.copy()
    out[:, :, 0] = lap(s)
    slower = out[:, :, 0] < base[:, :, 0] - 2
    d = np.diff(out[:, :, 0], axis=1, append=out[:, -1:, 0])
    # The pedals follow the new speed: braking where the car now slows down hard, and off the throttle where it coasts or is held back.
    hard = -fall[np.minimum(out[:, :, 0] / 10, len(BINS) - 1).astype(int)] / (2 * np.maximum(out[:, :, 0], 15)) * 0.35
    out[:, :, 2] = np.where(slower, (d < hard).astype(float), out[:, :, 2])
    if "loss of power" in causes:
        out[:, :, 1] = np.where(slower & (d >= 0), np.maximum(out[:, :, 1], base[:, :, 1]), np.where(d < hard, 0, out[:, :, 1]))
    else:
        out[:, :, 1] = np.where(slower & (d < 0), np.minimum(out[:, :, 1], 10), np.where(slower & (d < 0.4), np.minimum(out[:, :, 1], 60), out[:, :, 1]))
    return out


def surroundings(cause: str, r, want: float, rng, whole: bool = False, into: bool = False) -> tuple[dict, list[float]]:
    """What the timing data would show beside the fault: everything real about the lap `r`, except what the cause itself changes. Also the losses of the two laps before."""
    age, wear = float(r.life) if np.isfinite(r.life) else 1.0, float(r.wear_s)
    rate = wear / max(age, 1)
    x = dict(tyre_age=age, wear_s=wear, ahead=r.ahead_s, ahead_end=r.ahead_end, flag=0, rain=False, wet=False, field=r.field, mate=r.mate, pit_in=False, pit_out=False)
    before = [want * k for k in rng.uniform(0.7, 1.05, 2)] if rng.random() < 0.5 else list(rng.normal(0, 0.25, 2))  # it began earlier, or it is new
    if cause == "tyre wear":
        x["tyre_age"] = float(rng.uniform(16, 45))
        x["wear_s"] = float(max(rate * x["tyre_age"], 0) * 0.3 + want * rng.uniform(0.3, 0.9))
        before = [want * rng.uniform(0.6, 0.9), want * rng.uniform(0.75, 1.0)]
    elif cause == "traffic":
        x["ahead"], x["ahead_end"] = rng.uniform(0.2, 1.3, 2)
    elif cause == "flags":
        x["flag"] = 2 if whole else 1
        x["field"], x["mate"] = (want * rng.uniform(0.7, 1.2) if x["flag"] == 2 else want * rng.uniform(0, 0.7) for _ in range(2))
        before = [want * k for k in rng.uniform(0.5, 1.3, 2)] if whole and rng.random() < 0.5 else list(rng.normal(0, 0.25, 2))
    elif cause == "weather":
        x["rain"] = bool(rng.random() < 0.75)
        x["wet"] = bool(not x["rain"] or rng.random() < 0.3)
        x["field"], x["mate"] = want * rng.uniform(0.7, 1.2), want * rng.uniform(0.6, 1.3)
    elif cause == "pit stop":
        x["pit_in"] = bool(into)
        x["pit_out"] = not x["pit_in"]
        before = list(rng.normal(0, 0.25, 2)) if x["pit_in"] else [float(rng.normal(0, 0.25)), float(rng.uniform(2, 20))]
        if rng.random() < 1 / 7:
            x["pit_in"] = x["pit_out"] = True
        if rng.random() < 1 / 7:
            x["rain"], x["wet"] = bool(rng.random() < 0.5), True
        if rng.random() < 1 / 3:  # many stops are made under a safety car
            x["flag"] = 1 if rng.random() < 0.2 else 2
            if x["flag"] == 2:
                x["field"], x["mate"] = want * rng.uniform(0.3, 1.2), want * rng.uniform(0.3, 1.2)
                before = [want * k for k in rng.uniform(0.3, 1.3, 2)] if rng.random() < 0.5 else before
    elif cause == "driver mistake":
        before = list(rng.normal(0, 0.25, 2))
    return x, before


# --- Real laps --------------------------------------------------------------------------------------------------------------------

SLOW = 0.8  # seconds: from here a lap counts as slow
FLAG = {"clear": 0, "yellow": 1, "safety car": 2, "virtual safety car": 2, "red flag": 2}


def real_laps(full, table, weather):
    """Every slow lap of a race with its readings. `table` has the timing around each lap and `weather` whether it rained on it.

    Rain and wet-weather tyres count only when the driver's good laps did not have them, because they explain nothing otherwise.
    """
    from . import slow as S

    wet_tyre = {(r.drv, r.lap): r.compound in ("INTERMEDIATE", "WET") for r in table.itertuples()}
    life = {(r.drv, r.lap): r.life for r in table.itertuples()}
    d = table[table.finished & (table.lap > 1) & (table.loss >= SLOW) & table.good.notna() & table.time.notna()]
    for r in d.itertuples():
        now, usual = full.lap(r.drv, r.lap), full.usual(r.drv, r.good)
        rain, wet = (bool(s.get((r.drv, r.lap), False)) and np.mean([bool(s.get((r.drv, n), False)) for n in r.good]) < 0.5 for s in (weather, wet_tyre))
        before = [x for x in (full.loss.get((r.drv, r.lap - k)) for k in (2, 1)) if x is not None and np.isfinite(x)]
        tele = lost = None
        if now is not None and usual is not None and np.isnan(now[:, 0]).mean() <= 0.10:
            lost = S.seconds(now[:, 0], r.time, full.step) - S.seconds(usual[:, 0], r.time - r.loss, full.step)
            tele = telemetry(now, usual, shape(usual, [c["at"] for c in full.corners], full.step), lost, full.step)
        side = timing(float(r.life) if np.isfinite(r.life) else 1.0, r.wear_s, r.ahead_s, r.ahead_end, FLAG[r.flag], rain, wet, r.field, r.mate, r.in_lap, r.out_lap)
        x, can = row(tele, side)
        yield r, np.r_[opening(r.loss, before), x], can, dict(rain=rain, wet=wet, ahead=full.ahead.get((r.drv, r.lap)), lost=lost,
                                                            raining=bool(weather.get((r.drv, r.lap), False)), wet_now=bool(wet_tyre.get((r.drv, r.lap), False)),
                                                            good_age=age_of(r, life))


CLEAR = 2.0  # seconds to the car ahead: the limit for a clear road everywhere in the app
FACTS = ("pit stop", "flags", "weather", "traffic")  # what the timing data can show by itself
FIRST = ("pits", "flags", "weather", "ahead")  # the checks that read these facts


def age_of(r, life: dict) -> float:
    """Middle age of the tyres on the good laps that a lap is compared with."""
    v = [life[r.drv, n] for n in r.good if np.isfinite(life.get((r.drv, n), np.nan))]
    return float(np.median(v)) if v else np.nan


def ruled_out(r, info) -> list[str]:
    """Causes that the timing data excludes on this lap, by the written rule."""
    out = []
    if not (r.in_lap or r.out_lap):
        out.append("pit stop")
    if not FLAG[r.flag]:
        out.append("flags")
    if not (info["raining"] or info["wet_now"]):
        out.append("weather")
    if not r.ahead_s <= CLEAR and not r.ahead_end <= CLEAR:
        out.append("traffic")
    if np.isfinite(r.life) and np.isfinite(info["good_age"]) and r.life <= info["good_age"]:
        out.append("tyre wear")
    return out


def facts_of(r, info) -> list[str]:
    """What the timing data alone shows about a slow lap, by the written rule, most telling first. Empty when it explains nothing."""
    out = []
    if r.in_lap or r.out_lap:
        out.append("pit stop")
    if FLAG[r.flag]:
        out.append("flags")
    if (info["rain"] or info["wet"]) and r.field >= SLOW:
        out.append("weather")
    held = info["ahead"]  # lap time of the car ahead, when both cars began and ended the lap within a second of each other
    if not out and not (info["rain"] or info["wet"]) and held is not None and r.ahead_s < 1 and r.ahead_end < 1 and held - (r.time - r.loss) >= 0.5:
        out.append("traffic")
    return out


def known_cause(r, info) -> str | None:
    return next(iter(facts_of(r, info)), None)
