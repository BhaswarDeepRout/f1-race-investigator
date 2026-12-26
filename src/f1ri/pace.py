"""True race pace: what each driver's laps would have taken without the effects of tyres, fuel and traffic. One regression for each race."""

import numpy as np
import pandas as pd

from .laps import CLEAR, blocks, with_traffic

NEAR = (1.0, CLEAR)  # seconds to the car ahead on the road at the start of the lap: closer than the first, closer than the second
SPIKE = 3.0  # laps further from the fit than this many times the usual miss are left out (a mistake, a yellow flag that was not shown, lifting to save fuel)
ENOUGH = 10  # clean laps before a driver gets a result
SETTINGS = dict(smooth=1.0, hold=1.0)  # chosen on 2022 and 2023, see results/pace_settings.json


def parts(d: pd.DataFrame, laps: int, tyres: list[str]) -> dict[str, np.ndarray]:
    """The columns of the regression by group: lap number, tyres (kind, then age) and traffic."""
    lap = np.zeros((len(d), laps))
    lap[np.arange(len(d)), d.lap.to_numpy(int) - 1] = 1
    kind = np.stack([(d.compound == k).to_numpy(float) for k in tyres], 1)
    age = d.life.fillna(d.life.median()).to_numpy(float)
    gap = d.ahead_s.to_numpy(float)
    return dict(lap=lap, tyre=np.concatenate([kind, kind * age[:, None] / 10], 1), traffic=np.stack([gap < NEAR[0], (gap >= NEAR[0]) & (gap < NEAR[1])], 1).astype(float))


def solve(y: np.ndarray, who: np.ndarray, drivers: int, p: dict, smooth: float, hold: float, prior: np.ndarray | None = None) -> dict:
    """Least squares with two gentle pulls: the lap effect towards a straight line without sudden steps, tyres and traffic towards no effect, or towards `prior`."""
    D = np.zeros((len(y), drivers))
    D[np.arange(len(y)), who] = 1
    X = np.concatenate([D, p["lap"], p["tyre"], p["traffic"]], 1)
    n, k = p["lap"].shape[1], p["tyre"].shape[1] + p["traffic"].shape[1]
    bend = np.diff(np.eye(n), 2, axis=0) * smooth
    level = np.r_[np.zeros(drivers), np.ones(n) / np.sqrt(n), np.zeros(k)][None] * 10  # the lap effect is 0 on average; the level belongs to the drivers
    pull = np.concatenate([np.concatenate([np.zeros((len(bend), drivers)), bend, np.zeros((len(bend), k))], 1), level,
                           np.concatenate([np.zeros((k, drivers + n)), np.eye(k) * hold], 1), np.concatenate([np.zeros((n, drivers)), np.eye(n) * 0.05, np.zeros((n, k))], 1)])
    usual = np.median(y)
    A, goal, m = np.concatenate([X, pull]), np.r_[y - usual, np.zeros(len(pull))], p["tyre"].shape[1]
    if prior is not None:  # what earlier seasons say about these tyres and about traffic
        goal[len(y) + len(bend) + 1 : len(y) + len(bend) + 1 + k] = prior * hold
    # Older tyres and a car ahead never make a car faster. Where the laps seem to say so, something else changed, such as the rain, and the effect is left out.
    use, floor = np.ones(A.shape[1], bool), np.r_[np.arange(drivers + n + m // 2, drivers + n + m), np.arange(drivers + n + m, A.shape[1])]
    while True:
        b = np.zeros(A.shape[1])
        b[use] = np.linalg.lstsq(A[:, use], goal, rcond=None)[0]
        wrong = floor[b[floor] < 0]
        if not len(wrong):
            break
        use[wrong] = False
    return dict(driver=b[:drivers] + usual, lap=b[drivers : drivers + n], tyre=b[drivers + n : drivers + n + m], traffic=b[drivers + n + m :])


def fit(race: pd.DataFrame, smooth: float = SETTINGS["smooth"], hold: float = SETTINGS["hold"]) -> dict | None:
    """Fit one race. `race` needs every lap (for traffic); only clean laps with a known tyre are used."""
    d = with_traffic(race)
    laps = int(d.lap.max())
    d = d[d.clean & d.compound.notna()]
    d = d[d.groupby("drv").lap.transform("size") >= 3]
    if d.drv.nunique() < 5 or len(d) < 100:
        return None
    drivers, tyres = sorted(d.drv.unique()), sorted(d.compound.unique())
    for _ in range(2):  # the second time without the odd laps found in the first
        who = d.drv.map({c: i for i, c in enumerate(drivers)}).to_numpy()
        p = parts(d, laps, tyres)
        b = solve(d.time.to_numpy(float), who, len(drivers), p, smooth, hold)
        miss = d.time.to_numpy(float) - expect(b, who, p)
        keep = np.abs(miss - np.median(miss)) <= SPIKE * 1.4826 * np.median(np.abs(miss - np.median(miss))) + 0.2
        if _ == 0:
            d = d[keep]
            d = d[d.drv.isin(d.drv.value_counts().index[d.drv.value_counts() >= 2])]
            drivers = sorted(d.drv.unique())
    return dict(d=d, who=who, drivers=drivers, tyres=tyres, laps=laps, p=p, b=b)


def expect(b: dict, who: np.ndarray, p: dict) -> np.ndarray:
    return b["driver"][who] + sum(p[k] @ b[k] for k in ("lap", "tyre", "traffic"))


def steps(f: dict) -> pd.DataFrame:
    """For each driver: the plain average of the laps used, and what tyres, fuel and track, and traffic added compared with the average driver."""
    out = pd.DataFrame(dict(drv=f["d"].drv.to_numpy(), raw=f["d"].time.to_numpy(float), **{k: f["p"][k] @ f["b"][k] for k in ("tyre", "lap", "traffic")}))
    g = out.groupby("drv").mean()
    g["laps"] = out.groupby("drv").size()
    g = g[g.laps >= ENOUGH]
    for k in ("tyre", "lap", "traffic"):
        g[k] -= g[k].mean()
    g["pace"] = g.raw - g.tyre - g.lap - g.traffic
    return g


def left_out_stints(race: pd.DataFrame, smooth: float, hold: float, folds: int = 5) -> pd.DataFrame:
    """Predict the average lap of each driver's last stint from the rest of the race. One fifth of the drivers at a time, so that the others still show what the track did."""
    d = with_traffic(race)
    good = d[d.clean & d.compound.notna()].assign(part=lambda x: x.stint)
    n = good.groupby(["drv", "part"]).size()
    rows, names = [], [c for c in sorted(good.drv.unique()) if (n.loc[c] >= 5).sum() >= 2]
    for k in range(folds):
        test = {c: n.loc[c][n.loc[c] >= 5].index.max() for c in names[k::folds]}
        out = good.drv.isin(test) & (good.part == good.drv.map(test))
        known = race.copy()
        hidden = set(good.index[out])
        known["clean"] = known.clean & ~known.index.isin(hidden)
        f = fit(known, smooth, hold)
        if f is None:
            continue
        T = good[out & good.drv.isin(f["drivers"]) & good.compound.isin(f["tyres"])]
        if T.empty:  # a kind of tyre that nobody else used
            continue
        p = parts(T, f["laps"], f["tyres"])
        guess = expect(f["b"], T.drv.map({c: i for i, c in enumerate(f["drivers"])}).to_numpy(), p)
        K = known[known.clean]
        for c, q in pd.Series(guess, index=T.index).groupby(T.drv):
            mine, others = K[K.drv == c], K[~K.drv.isin(test)]
            now, then = others[others.lap.isin(T.lap[q.index])], others[others.lap.isin(mine.lap)]
            moved = now.groupby("drv").time.mean() - then.groupby("drv").time.mean()
            rows.append(dict(drv=c, laps=len(q), real=T.time[q.index].mean(), model=q.mean(), plain=mine.time.mean(), moved=mine.time.mean() + (moved.median() if moved.notna().any() else 0)))
    return pd.DataFrame(rows)


def draws(race: pd.DataFrame, rounds: int = 200, size: int = 5) -> dict[str, np.ndarray]:
    """Each driver's pace against the average driver in repeats of the regression on resampled blocks of each driver's laps."""
    f, rng, got = fit(race), np.random.default_rng(0), {}
    for _ in range(rounds):
        rows = [q.iloc[blocks(np.arange(len(q)), size, rng)] for _, q in f["d"].groupby("drv", sort=True)]
        d = pd.concat(rows)
        who = d.drv.map({c: i for i, c in enumerate(f["drivers"])}).to_numpy()
        b = solve(d.time.to_numpy(float), who, len(f["drivers"]), parts(d, f["laps"], f["tyres"]), **SETTINGS)
        level = b["driver"] - b["driver"].mean()
        for c, v in zip(f["drivers"], level):
            got.setdefault(c, []).append(v)
    return {c: np.array(v) for c, v in got.items()}


def spread(v: np.ndarray) -> tuple[float, float]:
    """95% range."""
    return float(np.quantile(v, 0.025)), float(np.quantile(v, 0.975))
