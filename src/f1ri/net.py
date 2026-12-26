"""The telemetry network: a small 1D convolution network that fills in hidden parts of a window, and can then be used for other tasks."""

import json
from pathlib import Path

import numpy as np
import torch
from torch import nn

from . import gitstore as g
from . import windows as W
from .power import wait_for_battery

CONFIG = json.loads((g.ROOT / "configs" / "network.json").read_text(encoding="utf-8"))
CAR = 5  # speed, throttle, brake, gear and engine speed; the sideways position is left out, because the source has none (see DATA.md)
MEAN, SPREAD = np.array([200, 60, 0.2, 5.4, 10700], np.float32), np.array([75, 43, 0.4, 1.8, 900], np.float32)
FIRST_UNSEEN = 2024  # pre-training must never read this season or a later one


class Net(nn.Module):
    """In: the car's channels (0 where hidden or missing), how the track turns, and which points are known. Out: features for every point."""

    def __init__(self, width=CONFIG["width"], dilations=tuple(CONFIG["dilations"]), kernel=CONFIG["kernel"]):
        super().__init__()
        self.stem = nn.Conv1d(CAR + 2, width, kernel, padding="same")
        self.blocks = nn.ModuleList(nn.Sequential(nn.GroupNorm(1, width), nn.Conv1d(width, width, kernel, padding="same", dilation=d), nn.GELU(), nn.Conv1d(width, width, 1)) for d in dilations)
        self.norm = nn.GroupNorm(1, width)
        self.fill = nn.Conv1d(width, CAR, 1)

    def features(self, x):
        x = self.stem(x)
        for b in self.blocks:
            x = x + b(x)
        return self.norm(x)

    def forward(self, x):
        return self.fill(self.features(x))


class Reader(nn.Module):
    """The network with a new final layer that names one of several classes from a window."""

    def __init__(self, net: Net, classes: int):
        super().__init__()
        self.net, self.last = net, nn.Linear(2 * CONFIG["width"], classes)

    def pooled(self, x):
        h = self.net.features(x)
        return torch.cat([h.mean(2), h.amax(2)], 1)

    def forward(self, x):
        return self.last(self.pooled(x))


class Laps:
    """Laps of several races in memory, and windows cut from them."""

    def __init__(self, files: list[Path], share: float = 1.0):
        points, turn, self.start, self.size, self.race, self.turn_at, self.who = [], [], [], [], [], [], []
        at = turned = 0
        step = round(1 / share)
        for k, f in enumerate(files):
            z = np.load(f)
            p = z["points"][::step, :, :CAR]
            points.append(p.reshape(-1, CAR))
            turn.append(z["turning"])
            n = p.shape[1]
            self.start += [at + i * n for i in range(len(p))]
            self.size += [n] * len(p)
            self.race += [k] * len(p)
            self.turn_at += [turned] * len(p)
            self.who += list(zip(z["driver"][::step].tolist(), z["team"][::step].tolist(), z["lap"][::step].tolist()))
            at, turned = at + len(p) * n, turned + n
        self.points, self.turn = np.concatenate(points), np.concatenate(turn)
        self.start, self.size, self.race, self.turn_at = (np.array(v) for v in (self.start, self.size, self.race, self.turn_at))
        self.files = files

    def __len__(self):
        return len(self.start)

    def cut(self, lap: np.ndarray, first: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Windows from chosen laps and points: scaled car channels (0 where missing), known points, and turning. All are (windows, channels, points)."""
        i = first[:, None] + np.arange(W.WINDOW)
        raw = self.points[self.start[lap][:, None] + i]
        known = raw[..., 0] != W.MISSING
        car = np.where(known[..., None], (raw / W.SCALE[:CAR].astype(np.float32) - MEAN) / SPREAD, 0).astype(np.float32)
        return car.transpose(0, 2, 1), known, self.turn[self.turn_at[lap][:, None] + i].astype(np.float32)


def together(car, shown, turn) -> torch.Tensor:
    """The network's input: hidden points are set to 0 and marked."""
    shown = torch.as_tensor(shown, dtype=torch.float32)[:, None]
    return torch.cat([torch.as_tensor(car) * shown, torch.as_tensor(turn)[:, None], shown], 1)


def hide(rng, n: int, low: int, high: int) -> np.ndarray:
    """Which points stay visible: one or two stretches of each window are hidden."""
    at, out = np.arange(W.WINDOW), np.ones((n, W.WINDOW), bool)
    for k in range(2):
        size = rng.integers(low, high // (k + 1) + 1, n)
        first = (rng.random(n) * (W.WINDOW - size + 1)).astype(int)
        here = (at >= first[:, None]) & (at < (first + size)[:, None])
        out &= ~(here & ((rng.random(n) < 0.5) | (k == 0))[:, None])
    return out


def pretrain_files(held_out: bool) -> list[Path]:
    out = []
    for y in CONFIG["pretrain"]["seasons"]:
        if y >= FIRST_UNSEEN:
            raise ValueError("pre-training may only read seasons before 2024")
        files = sorted((g.DATA / "points" / str(y)).glob("*.npz"))
        out += [f for i, f in enumerate(files, 1) if (i in (5, 15)) == held_out]
    return out


def quick():
    """16-bit arithmetic for training, nearly twice as fast on this processor. Weights stay 32-bit, and nothing is scored this way."""
    return torch.autocast("cpu", torch.bfloat16)


def fit(model: nn.Module, groups: list, x: torch.Tensor, y: torch.Tensor, passes: int, batch: int, rng) -> None:
    """Train a model to name the class of each window. `groups` holds parts of the model with their learning rates; the optimiser starts fresh every time."""
    make = torch.optim.AdamW([dict(params=part.parameters(), lr=rate) for part, rate in groups], weight_decay=0.05)
    steps = max(1, len(x) // batch)
    plan = torch.optim.lr_scheduler.OneCycleLR(make, [rate for _, rate in groups], total_steps=steps * passes, pct_start=0.1)
    model.train()
    for _ in range(passes):
        order = rng.permutation(len(x))
        for k in range(steps):
            if k % 50 == 0:
                wait_for_battery()
            i = order[k * batch : (k + 1) * batch]
            with quick():
                out = model(x[i])
            loss = nn.functional.cross_entropy(out.float(), y[i], label_smoothing=0.05)
            make.zero_grad()
            loss.backward()
            make.step()
            plan.step()


def size_of(net: nn.Module) -> int:
    return sum(p.numel() for p in net.parameters())
