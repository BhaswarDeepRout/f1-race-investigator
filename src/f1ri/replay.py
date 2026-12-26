"""Turn one race into the small file the replay page loads."""

import base64

import numpy as np

HZ = 2  # positions a second; the website moves the cars smoothly between them
UNIT = 0.25  # metres for one step in the file


def progress(line_share: np.ndarray, lap: int, began: float, when: np.ndarray, ended: float) -> np.ndarray:
    """Laps driven since the start line, for one lap. The share jumps at the line, so early high and late low values are moved by one lap."""
    s = line_share.copy()
    span = max(ended - began, 1)
    s[(s > 0.5) & (when - began < 0.25 * span)] -= 1
    s[(s < 0.5) & (when - began > 0.75 * span)] += 1
    return lap - 1 + s


def on_grid(when: np.ndarray, done: np.ndarray, grid: np.ndarray, first: float, last: float) -> np.ndarray:
    """Laps driven at each moment of the grid. A car never moves backwards. Before the first and after the last reading it stands still."""
    order = np.argsort(when, kind="stable")
    w, d = when[order], np.maximum.accumulate(done[order])
    return np.interp(np.clip(grid, first, last), w, d)


def pack(laps_done: np.ndarray, length: float) -> tuple[int, str]:
    """Start position in steps, and one byte per moment with the steps moved. A step that does not fit is carried to the next moment."""
    steps = np.round(laps_done * length / UNIT).astype(np.int64)
    out = np.zeros(len(steps) - 1, np.uint8)
    at = int(steps[0])
    for i, target in enumerate(steps[1:]):
        out[i] = min(max(int(target) - at, 0), 255)
        at += int(out[i])
    return int(steps[0]), base64.b64encode(out.tobytes()).decode()


def unpack(start: int, text: str, length: float) -> np.ndarray:
    return np.concatenate([[start], start + np.cumsum(np.frombuffer(base64.b64decode(text), np.uint8).astype(np.int64))]) * UNIT / length


SAMPLES = 512  # points in one speed trace
STEP = 0.1  # km/h for one step in a trace
LONG_HOLE, FALLING_HOLE = 1.8, 1.2  # seconds without a speed reading from which positions beat a straight line; sooner where the speed falls (results/speed_holes.json)
FALLING = 30  # km/h lost over the hole


def lap_places(t: np.ndarray, speed: np.ndarray, lap_time: float) -> np.ndarray:
    """Share of the lap driven at each reading, from the car's own speed. Smoother and truer than its measured position."""
    d = np.concatenate([[0], np.cumsum((speed[1:] + speed[:-1]) / 2 * np.diff(t))])
    return d / np.interp(lap_time, t, d)


def pin(places: np.ndarray, t: np.ndarray, splits: list[float], sectors: list[float]) -> np.ndarray:
    """Shift the places slightly so that the car is at the end of each sector exactly when the official sector times say so."""
    at = np.interp(splits, t, places)
    if np.any(np.abs(at - sectors) > 0.02) or not np.all(np.diff([0, *at, 1]) > 0):
        return places
    return np.interp(places, [0, *at, 1], [0, *sectors, 1])


# A frozen reading: the source repeats the last speed although the car is speeding up or slowing down. How the rule was checked: results/frozen_readings.json
SAME = 0.3  # seconds: a shorter repeat is normal, because readings come about every 0.24 s
CHANGED = 8  # km/h between the repeated speed and the next reading; less than this and the car really was at that speed
NO_DATA = 2.0  # seconds without a new message after which nothing is known, whatever the next reading says
OFF = 0.2  # seconds off the throttle or on the brake
HARDEST_STOP, HARDEST_START = 200, 120  # km/h per second; faster changes between two readings are not possible for these cars


def whole(v: np.ndarray) -> np.ndarray:
    """Real readings are whole numbers. In between, the source fills in a straight line."""
    return np.abs(v - np.round(v)) < 1e-3


def readings(speed: np.ndarray, rpm: np.ndarray, throttle: np.ndarray) -> np.ndarray:
    """Rows with a real message from the car. A filled-in speed can be a whole number by chance, so the other values must be whole too."""
    return whole(speed) & whole(rpm) & whole(throttle)


def frozen(t: np.ndarray, speed: np.ndarray, rpm: np.ndarray, throttle: np.ndarray, brake: np.ndarray) -> np.ndarray:
    """Rows where the speed is a repeat of an old reading, not a new one.

    The same speed must last at least SAME seconds while the car moves, and one of these must hold:
    1. no new message arrived (the engine speed is also exactly the same, or the throttle reads above 100%, which the source writes when it has no data), and the next
       reading differs by at least CHANGED km/h or the stretch lasts NO_DATA seconds;
    2. the driver was off the throttle or on the brake for OFF seconds of it, and the next reading is at least CHANGED km/h lower;
    3. the next reading differs by more than a car can brake or accelerate.
    A steady speed with the throttle open and a normal next reading is kept. The first row of the stretch is a real reading, unless its throttle is above 100%.
    """
    out = np.zeros(len(t), bool)
    cut, real = np.flatnonzero(np.diff(speed) != 0), np.flatnonzero(readings(speed, rpm, throttle))
    for a, b in zip(np.r_[0, cut + 1], np.r_[cut, len(speed) - 1]):
        if t[b] - t[a] < SAME or speed[a] < 20 or not whole(speed[a]):
            continue
        k = np.searchsorted(real, b, side="right")
        change, wait = (speed[real[k]] - speed[b], t[real[k]] - t[b]) if k < len(real) else (0.0, 1.0)
        off = np.diff(t[a : b + 1])[(throttle[a:b] <= 5) | (brake[a:b] > 0)].sum()
        silent = np.ptp(rpm[a : b + 1]) == 0 or throttle[a : b + 1].max() > 100.5
        unheard = silent and (abs(change) >= CHANGED or t[b] - t[a] >= NO_DATA)
        if unheard or (off >= OFF and change <= -CHANGED) or not -HARDEST_STOP * wait <= change <= HARDEST_START * wait:
            out[a + (throttle[a] <= 100.5) : b + 1] = True
    return out


def without_frozen(t: np.ndarray, speed: np.ndarray, rpm: np.ndarray, throttle: np.ndarray, brake: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Speed with frozen rows treated like any missing reading, that is as a straight line between real ones, and which rows are real readings."""
    stuck = frozen(t, speed, rpm, throttle, brake)
    real = readings(speed, rpm, throttle) & ~stuck
    v = speed.astype(float).copy()
    if real.sum() > 1:
        # Rows between two real readings that touch a frozen stretch were drawn towards the frozen value, so they are drawn again too.
        at = np.flatnonzero(real)
        for a, b in zip(np.r_[0, at], np.r_[at, len(t) - 1]):
            if stuck[a : b + 1].any():
                v[a : b + 1] = np.interp(t[a : b + 1], t[at], speed[at])
    return v, real


def holes(t: np.ndarray, real: np.ndarray, longest: float = 0.6) -> list[tuple[int, int, bool, bool]]:
    """Stretches of a lap without a real speed reading for longer than `longest` seconds: first and last index, and whether each end is a real reading."""
    real = np.flatnonzero(real)
    if len(real) < 2:
        return [(0, len(t) - 1, False, False)]
    ends = [(0, real[0], False, True), *((a, b, True, True) for a, b in zip(real, real[1:])), (real[-1], len(t) - 1, True, False)]
    return [(int(a), int(b), x, y) for a, b, x, y in ends if t[b] - t[a] > longest]


HOLE = 0.6  # seconds without a real reading that count as missing
LIMIT = 0.10  # a lap with a larger share missing is not compared with others; chosen and checked in results/missing_limit.json


def missing_share(t: np.ndarray, real: np.ndarray, lap_time: float) -> float:
    """Share of the lap's time that lies in holes longer than HOLE."""
    return float(sum(min(t[b], lap_time) - t[a] for a, b, *_ in holes(t, real, HOLE) if t[a] < lap_time) / lap_time)


def rebuild(t: np.ndarray, speed: np.ndarray, real: np.ndarray, metres: np.ndarray, measured: np.ndarray, longest: float | None = None) -> np.ndarray:
    """Speed with its long holes filled from the car's measured positions instead of a straight line.

    `real` marks the real speed readings, `metres` is the distance along the lap from the position readings, and `measured` marks the real ones of those.
    In each hole a smooth curve is fitted that meets the real speeds at its ends and covers the measured distance.
    """
    v = speed.astype(float).copy()
    top = speed[real].max() + 5 if real.any() else speed.max() + 5  # nothing measured says the car went faster than this
    for a, b, left, right in holes(t, real, longest or FALLING_HOLE):
        span = t[b] - t[a]
        if longest is None and span <= LONG_HOLE and not (left and right and v[a] - v[b] >= FALLING):
            continue
        inside = np.flatnonzero(measured[a : b + 1]) + a
        if len(inside) < 3 or span <= 0:
            continue
        x = (t[a : b + 1] - t[a]) / span
        base = np.interp(x, [0, 1], [speed[a], speed[b]])
        shapes = [x * (1 - x)] + ([x * (1 - x) * (1 - 2 * x)] if len(inside) > 5 else []) + ([x * (1 - x) * (1 - 2 * x) ** 2] if span > 2 else [])
        shapes += ([1 - x] if not left else []) + ([x] if not right else [])

        def driven(y, x=x, span=span):
            return np.concatenate([[0], np.cumsum((y[1:] + y[:-1]) / 2 * np.diff(x))]) * span / 3.6

        k = inside - a
        goal = metres[inside] - driven(base)[k]
        table = np.column_stack([np.ones(len(k)), *(driven(q)[k] for q in shapes)])
        # A light pull towards the straight line keeps the curve calm where positions are few.
        calm = np.eye(table.shape[1]) * 0.02
        calm[0, 0] = 0
        fit = np.linalg.lstsq(np.vstack([table, calm]), np.concatenate([goal, np.zeros(table.shape[1])]), rcond=None)[0][1:]
        v[a : b + 1] = np.clip(base + sum(w * q for w, q in zip(fit, shapes)), 30, top)
    return v


def trace(places: np.ndarray, speed: np.ndarray) -> np.ndarray:
    """Speed at evenly spaced places around the lap."""
    keep = np.concatenate([[True], np.diff(places) > 0])
    return np.interp(np.arange(SAMPLES) / (SAMPLES - 1), places[keep], speed[keep])


def read_speed(d, metres: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Speed of one lap without frozen readings, with long holes rebuilt, and which rows are real readings. `d` holds the telemetry of the lap."""
    t, speed, rpm, throttle, brake = (d[c].to_numpy(float) for c in ("t", "speed", "rpm", "throttle", "brake"))
    xy = d[["x", "y"]].to_numpy(float)
    v, real = without_frozen(t, speed, rpm, throttle, brake)
    return rebuild(t, v, real, metres, whole(xy).all(axis=1)), real


def lap_trace(d, share: np.ndarray, r, sectors: list[float], official: float) -> dict:
    """Everything the telemetry chart needs from one lap, before it is packed. `r` is the row of the lap table."""
    t = d.t.to_numpy()
    metres = np.maximum.accumulate(progress(share, 1, 0, t, r.time)) * official
    v, real = read_speed(d, metres)
    places = lap_places(t, v, r.time)
    splits = [round(float(r.s1), 3), round(float(r.s1 + r.s2), 3)] if r.s1 > 0 and r.s2 > 0 else None
    if splits:
        places = pin(places, t, splits, sectors)
    gaps = [[round(float(places[a]), 4), round(float(places[b]), 4)] for a, b, *_ in holes(t, real)]
    return dict(speed=trace(places, v), splits=splits, gaps=gaps, places=places, filled=v, real=real, missing=missing_share(t, real, r.time))


def pack_speed(v: np.ndarray) -> str:
    """Speeds in steps of STEP km/h, as 16-bit numbers (low byte first). Nothing is limited or carried on, so every point stands alone."""
    goal = np.round(v / STEP)
    if not np.isfinite(goal).all() or goal.min() < 0 or goal.max() > 65535:
        raise ValueError("a speed does not fit")
    return base64.b64encode(goal.astype("<u2").tobytes()).decode()


def unpack_speed(text: str) -> np.ndarray:
    return np.frombuffer(base64.b64decode(text), "<u2") * STEP


def best_laps(laps, usable=None) -> tuple[list, list]:
    """Laps that were the driver's fastest so far when they were set, and laps that would have been but cannot be compared (not in `usable`).

    Lap 1 starts from a standstill behind the line, so it is not compared.
    """
    best, out, left = np.inf, [], []
    for r in laps.sort_values("lap").itertuples():
        if r.lap > 1 and r.finished and r.time < best:
            if usable is not None and int(r.lap) not in usable:
                left.append(int(r.lap))
                continue
            best = r.time
            out.append(int(r.lap))
    return out, left
