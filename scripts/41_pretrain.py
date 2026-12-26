"""Teach the telemetry network to fill in hidden parts of a lap, on 2018 to 2023 without labels, and check it on races it never saw.

    python scripts/41_pretrain.py 0.05     a twentieth of the laps: how long would the full run take?
    python scripts/41_pretrain.py 1        the full run; it saves after every pass and carries on where it stopped
"""

import json
import sys
import time
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import gitstore as g
from f1ri import net as N
from f1ri import windows as W
from f1ri.power import wait_for_battery

P = N.CONFIG["pretrain"]
MODELS = g.DATA / "models"
UNITS = dict(speed="km/h", throttle="%", brake="share", gear="gears", rpm="rpm")


def held_out_windows(rng, each=6):
    """Fixed windows without any missing reading from the held-out races, and what is usual at each place in that race."""
    files = N.pretrain_files(True)
    laps = N.Laps(files, 0.2)
    lap = np.repeat(np.arange(len(laps)), each)
    first = (rng.random(len(lap)) * (laps.size[lap] - W.WINDOW + 1)).astype(int)
    car, known, turn = laps.cut(lap, first)
    ok = known.all(1)
    usual = np.zeros_like(car)
    for k, f in enumerate(files):
        q = np.load(f)["points"][:, :, : N.CAR].astype(np.float32)
        q[q == W.MISSING] = np.nan
        middle = ((np.nanmedian(q, axis=0) / W.SCALE[: N.CAR]).astype(np.float32) - N.MEAN) / N.SPREAD
        here = np.flatnonzero(laps.race[lap] == k)
        usual[here] = middle[first[here][:, None] + np.arange(W.WINDOW)].transpose(0, 2, 1)
    return car[ok], turn[ok], usual[ok], laps.race[lap][ok], [f"{f.parent.name} {f.stem}" for f in files]


def check(net, data):
    """Error inside hidden stretches: the network, a straight line across, and the middle of all laps at that place, which knows the race and is shown for scale only."""
    car, turn, usual, race, names = data
    out, at = {}, np.arange(W.WINDOW)
    net.eval()
    for size in (8, 16, 32):
        a = (W.WINDOW - size) // 2
        b = a + size
        shown = np.ones((len(car), W.WINDOW), bool)
        shown[:, a:b] = False
        with torch.no_grad():
            filled = np.concatenate([net(N.together(car[i : i + 4096], shown[i : i + 4096], turn[i : i + 4096])).numpy() for i in range(0, len(car), 4096)])
        w = ((at[a:b] - (a - 1)) / (size + 1)).astype(np.float32)
        line = car[:, :, [a - 1]] * (1 - w) + car[:, :, [b]] * w
        bad = {n: ((q - car[:, :, a:b]) ** 2).mean(2) for n, q in dict(network=filled[:, :, a:b], straight_line=line, middle_of_all_laps=usual[:, :, a:b]).items()}
        rows = {c: {n: round(float(np.sqrt(e[:, k].mean()) * N.SPREAD[k]), 3) for n, e in bad.items()} for k, c in enumerate(W.CHANNELS[: N.CAR])}
        by = {n: np.array([e[race == r].mean(0) for r in range(len(names))]) for n, e in bad.items()}
        rows["races_where_the_network_is_better_for_speed"] = f"{int((by['network'][:, 0] < by['straight_line'][:, 0]).sum())} of {len(names)}"
        out[f"{size * W.STEP_M} m hidden"] = rows
    return out


if __name__ == "__main__":
    share = float(sys.argv[1])
    torch.manual_seed(P["seed"])
    torch.set_num_threads(8)
    MODELS.mkdir(exist_ok=True)
    save, net = MODELS / f"pretrain-{share:g}.pt", N.Net()
    laps = N.Laps(N.pretrain_files(False), share)
    steps = len(laps) * P["windows_per_lap"] // P["batch"]
    total, done, spent, losses = steps * P["passes"], 0, 0.0, []
    make = torch.optim.AdamW(net.parameters(), lr=P["learning_rate"], weight_decay=0.01)
    plan = torch.optim.lr_scheduler.OneCycleLR(make, P["learning_rate"], total_steps=total, pct_start=0.1)
    if save.exists():
        state = torch.load(save, weights_only=True)
        net.load_state_dict(state["net"])
        make.load_state_dict(state["make"])
        plan.load_state_dict(state["plan"])
        done, spent, losses = state["done"], state["spent"], state["losses"]
    print(f"{len(laps)} laps from {len(laps.files)} races, {N.size_of(net):,} parameters, {total} steps, starting after {done}", flush=True)
    for turn_no in range(done // steps, P["passes"]):
        rng, began, sums = np.random.default_rng([P["seed"], turn_no]), time.time(), 0.0
        order = rng.permutation(np.repeat(np.arange(len(laps)), P["windows_per_lap"]))
        net.train()
        for k in range(steps):
            if k % 50 == 0 and (stopped := time.time()) and wait_for_battery():
                began += time.time() - stopped
            lap = order[k * P["batch"] : (k + 1) * P["batch"]]
            car, known, turn = laps.cut(lap, (rng.random(len(lap)) * (laps.size[lap] - W.WINDOW + 1)).astype(int))
            shown = known & N.hide(rng, len(lap), *P["hidden_points"])
            ask = torch.as_tensor((known & ~shown)[:, None], dtype=torch.float32)
            with N.quick():
                guess = net(N.together(car, shown, turn))
            loss = (torch.nn.functional.smooth_l1_loss(guess.float(), torch.as_tensor(car), reduction="none", beta=0.2) * ask).sum() / (ask.sum() * N.CAR)
            make.zero_grad()
            loss.backward()
            torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0)
            make.step()
            plan.step()
            sums += float(loss.detach())
            if k == 50 and turn_no == 0:
                each = (time.time() - began) / 51
                print(f"{each * 1000:.0f} ms a step, about {each * total / 60:.0f} minutes for this run", flush=True)
        done, spent = done + steps, spent + time.time() - began
        losses.append(round(sums / steps, 5))
        torch.save(dict(net=net.state_dict(), make=make.state_dict(), plan=plan.state_dict(), done=done, spent=spent, losses=losses), save)
        print(f"pass {turn_no + 1} of {P['passes']}: loss {losses[-1]}, {spent / 60:.1f} minutes so far", flush=True)
    data = held_out_windows(np.random.default_rng(1))
    result = dict(share_of_laps=share, laps=len(laps), races=len(laps.files), parameters=N.size_of(net), minutes=round(spent / 60, 1), loss_by_pass=losses,
                  held_out_races=data[4], windows_checked=len(data[0]), units=UNITS, typical_error=check(net, data))
    (g.ROOT / "results" / f"pretrain{'' if share == 1 else '_' + str(round(share * 100)) + '_percent'}.json").write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(result["typical_error"], indent=1))
