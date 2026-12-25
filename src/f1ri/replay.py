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


def best_laps(laps) -> list:
    """Laps that were the driver's fastest so far when they were set."""
    best, out = np.inf, []
    for r in laps.sort_values("lap").itertuples():
        if r.finished and r.time < best:
            best = r.time
            out.append(int(r.lap))
    return out
