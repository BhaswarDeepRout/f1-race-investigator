"""What a slow lap looks like when the timing data does not explain it. Never a cause: only which kind of artificial fault its readings are closest to."""

import numpy as np

from . import faults as F

NONE = F.CAUSES.index("not enough evidence")
KINDS = [k for k, c in enumerate(F.CAUSES) if c not in F.FACTS]  # the six kinds that timing data cannot show, and "not enough evidence"
OWNER = np.concatenate([np.full(n, i) for i, n in enumerate(F.CHECKS.values())])


def left_out(tyre_age: np.ndarray, good_age: np.ndarray) -> np.ndarray:
    """What the page never says: everything the timing data can show, and tyre wear when the tyres are no older than on the good laps."""
    out = np.zeros((len(tyre_age), len(F.CAUSES)), bool)
    out[:, [F.CAUSES.index(c) for c in F.FACTS]] = True
    out[:, F.CAUSES.index("tyre wear")] = np.isfinite(good_age) & (tyre_age <= good_age + 1e-6)
    return out


def without(p: np.ndarray, out: np.ndarray) -> np.ndarray:
    p = np.where(out, 0, p)
    total = p.sum(1, keepdims=True)
    p = np.divide(p, total, out=np.zeros_like(p), where=total > 0)
    p[total[:, 0] == 0, NONE] = 1  # nothing is left
    return p


def columns(x: np.ndarray, can: np.ndarray) -> np.ndarray:
    """What a reader sees with every check open: the opening values, all readings (0 where a check cannot be read), and which checks can be read."""
    return np.concatenate([x[:, : F.START], x[:, F.START :] * can[:, OWNER], can], 1).astype(np.float32)


def check_of(column: int) -> int | None:
    """Which check a column belongs to. None for the opening values."""
    k = column - F.START
    return None if k < 0 else int(OWNER[k]) if k < F.WIDTH else k - F.WIDTH


def asked(tree, x: np.ndarray) -> np.ndarray:
    """How many checks a decision tree opens for each case, beyond the four that are open anyway."""
    free, t = {F.NAMES.index(k) for k in F.FIRST}, tree.tree_
    path = tree.decision_path(x)
    return np.array([len({check_of(t.feature[n]) for n in path.indices[path.indptr[i] : path.indptr[i + 1]] if t.feature[n] >= 0} - free - {None}) for i in range(len(x))])


def by_rule(x: np.ndarray, can: np.ndarray, out: np.ndarray) -> np.ndarray:
    """The simplest reader: one limit for each kind, taken from how the recipes were written. The kind that passes its limit by most is named."""
    r, seen = {k: x[:, F.START + F.AT[k].start : F.START + F.AT[k].stop] for k in F.CHECKS}, can[:, F.NAMES.index("braking")] > 0
    over = np.zeros((len(x), len(F.CAUSES)))
    over[:, F.CAUSES.index("tyre wear")] = r["tyres"][:, 1] / 1.0  # a second or more by the wear of the race
    over[:, F.CAUSES.index("lifting to save fuel or energy")] = r["throttle"][:, 1] / 1.0 * seen  # 200 m more with both pedals up
    over[:, F.CAUSES.index("loss of power")] = -r["straights"][:, 0] / 0.6 * seen  # top speed down by 6 km/h
    over[:, F.CAUSES.index("loss of grip or damage")] = -r["corners"][:, 2] / 1.0 * seen  # fast corners 10 km/h slower
    over[:, F.CAUSES.index("braking problem")] = np.maximum(-r["braking"][:, 2], r["braking"][:, 1]) / 0.6 * seen  # softer, or 12 m longer
    over[:, F.CAUSES.index("driver mistake")] = r["corners"][:, 4] / 0.5 * seen  # one corner costs half a second more than any other
    over = np.where(out, 0, over)
    named, p = over.argmax(1), np.zeros_like(over)
    named = np.where(over.max(1) >= 1, named, NONE)
    p[np.arange(len(x)), named] = 1
    return p
