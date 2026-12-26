"""The agent behind "why is this car slow?": one small network names the cause from the checks opened so far, another picks the next check. Both are small enough for a few lines of TypeScript."""

import numpy as np
import torch
from torch import nn

from . import faults as F

COST = 0.05  # taken off the reward for every check
HIDDEN = 64
K = len(F.NAMES)
SIZE = F.START + 2 * K + F.WIDTH
OWNER = np.concatenate([np.full(n, i) for i, n in enumerate(F.CHECKS.values())])  # which check each reading belongs to


class Small(nn.Module):
    def __init__(self, out: int):
        super().__init__()
        self.a, self.b, self.c = nn.Linear(SIZE, HIDDEN), nn.Linear(HIDDEN, HIDDEN), nn.Linear(HIDDEN, out)

    def forward(self, x):
        return self.c(torch.relu(self.b(torch.relu(self.a(x)))))


class Cases:
    """x: opening values and all readings; can: which checks can be read."""

    def __init__(self, x, can, cause, also=None):
        self.x, self.can, self.cause = torch.tensor(np.asarray(x), dtype=torch.float32), torch.tensor(np.asarray(can), dtype=torch.float32), torch.tensor(np.asarray(cause), dtype=torch.long)
        self.also = self.cause if also is None else torch.tensor(np.asarray(also), dtype=torch.long)

    def __len__(self):
        return len(self.cause)

    def __getitem__(self, i):
        return Cases(self.x[i], self.can[i], self.cause[i], self.also[i])


def state(c: Cases, opened: torch.Tensor) -> torch.Tensor:
    """What the agent has seen: the opening values, which checks are open, which of those could be read, and their readings. Everything else is zero."""
    can = opened * c.can
    return torch.cat([c.x[:, : F.START], opened, can, c.x[:, F.START :] * can[:, OWNER]], 1)


def names(namer: Small, c: Cases, opened: torch.Tensor) -> torch.Tensor:
    with torch.no_grad():
        return torch.softmax(namer(state(c, opened)), 1)


def right(p: torch.Tensor, c: Cases) -> torch.Tensor:
    """Two causes at once: naming either one counts."""
    g = p.argmax(1)
    return (g == c.cause) | (g == c.also)


def train_namer(c: Cases, seed: int, passes: int = 40, batch: int = 512) -> Small:
    """Learns to name the cause from any set of opened checks, so that every order of checks can be judged with the same network."""
    torch.manual_seed(seed)
    net, rng = Small(len(F.CAUSES)), np.random.default_rng(seed)
    opt = torch.optim.AdamW(net.parameters(), 2e-3, weight_decay=1e-3)
    steps = passes * (len(c) // batch)
    plan = torch.optim.lr_scheduler.OneCycleLR(opt, 4e-3, total_steps=steps)
    for _ in range(passes):
        order = rng.permutation(len(c))
        for i in range(0, len(c) - batch + 1, batch):
            q = c[order[i : i + batch]]
            many = torch.tensor(rng.integers(0, K + 1, batch))
            opened = (torch.rand(batch, K).argsort(1).argsort(1) < many[:, None]).float()
            opt.zero_grad()
            nn.functional.cross_entropy(net(state(q, opened)), q.cause, label_smoothing=0.02).backward()
            opt.step()
            plan.step()
    return net.eval()


def after_each(namer: Small, c: Cases, opened: torch.Tensor) -> torch.Tensor:
    """Chance given to the true cause if each check were opened next."""
    out = torch.zeros(len(c), K)
    for k in range(K):
        more = opened.clone()
        more[:, k] = 1
        out[:, k] = names(namer, c, more).gather(1, c.cause[:, None])[:, 0]
    return out


def searcher(namer: Small, c: Cases):
    """Knows the answer: opens the check that raises the chance of the true cause most, and stops when no check raises it by more than its cost.

    Gives every state with the choice made; K means stop.
    """
    opened, going, seen, chosen = torch.zeros(len(c), K), torch.ones(len(c), dtype=torch.bool), [], []
    for _ in range(K):
        now = names(namer, c, opened).gather(1, c.cause[:, None])[:, 0]
        then = after_each(namer, c, opened).masked_fill(opened > 0, -1)
        best, k = then.max(1)
        # One more check can be of use only together with a second one, so it also goes on while the cause is not yet the likeliest.
        stop = (best - now < COST) & (now > 0.5)
        k = torch.where(stop, torch.full_like(k, K), k)
        seen.append((torch.arange(len(c))[going], opened[going].clone()))
        chosen.append(k[going])
        go = going & ~stop
        opened[go, k[go]] = 1
        going = go
        if not going.any():
            break
    at, op = (torch.cat(v) for v in zip(*seen))
    return at, op, torch.cat(chosen)


def train_copy(namer: Small, c: Cases, seed: int, passes: int = 12, batch: int = 1024) -> Small:
    torch.manual_seed(seed + 100)
    at, opened, choice = searcher(namer, c)
    net, rng = Small(K + 1), np.random.default_rng(seed)
    opt = torch.optim.AdamW(net.parameters(), 2e-3, weight_decay=1e-3)
    for _ in range(passes):
        order = rng.permutation(len(at))
        for i in range(0, len(at) - batch + 1, batch):
            j = order[i : i + batch]
            opt.zero_grad()
            nn.functional.cross_entropy(net(state(c[at[j]], opened[j])).masked_fill(torch.cat([opened[j] > 0, torch.zeros(batch, 1, dtype=torch.bool)], 1), -1e9), choice[j]).backward()
            opt.step()
    return net.eval()


def scores(picker: Small, c: Cases, opened: torch.Tensor, may_stop: bool = True) -> torch.Tensor:
    closed = torch.cat([opened > 0, torch.full((len(c), 1), not may_stop)], 1)
    return picker(state(c, opened)).masked_fill(closed, -1e9)


def run(picker: Small, namer: Small, c: Cases, most: int = K, may_stop: bool = True, start=None, out=None) -> tuple[torch.Tensor, torch.Tensor]:
    """The agent on its own: opens checks until it stops, or exactly `most` of them. Returns what is open and the chances of each cause.

    `start` names checks that are open from the beginning, and `out` marks causes that the timing data rules out: they get no chance at all.
    """
    opened, going = torch.zeros(len(c), K), torch.ones(len(c), dtype=torch.bool)
    if start:
        opened[:, [F.NAMES.index(k) for k in start]] = 1
    with torch.no_grad():
        for _ in range(most):
            k = scores(picker, c, opened, may_stop).argmax(1)
            going = going & (k < K)
            if not going.any():
                break
            opened[going, k[going]] = 1
    p = names(namer, c, opened)
    if out is not None:
        p = p.masked_fill(torch.as_tensor(np.asarray(out, bool)), 0)
        p = p / p.sum(1, keepdim=True)
    return opened, p


def answers(p: torch.Tensor, limit: float) -> torch.Tensor:
    """The cause that is named. Below the certainty limit it is "not enough evidence"."""
    top, cause = p.max(1)
    return torch.where(top >= limit, cause, torch.full_like(cause, F.CAUSES.index("not enough evidence")))


def reward(picker: Small, namer: Small, c: Cases) -> torch.Tensor:
    opened, p = run(picker, namer, c)
    return right(p, c).float() - COST * opened.sum(1)


def improve(picker: Small, namer: Small, c: Cases, seed: int, rounds: int = 400, batch: int = 2048) -> Small:
    """Reinforcement learning from the copy: tries checks by chance, and makes choices likelier that earned more than usual."""
    torch.manual_seed(seed + 200)
    net, rng = Small(K + 1), np.random.default_rng(seed + 7)
    net.load_state_dict(picker.state_dict())
    guess = Small(1)  # the usual reward from a state, to compare with
    opt = torch.optim.Adam([*net.parameters(), *guess.parameters()], 5e-4)
    for _ in range(rounds):
        q = c[rng.integers(0, len(c), batch)]
        opened, going, log, value, paid, live, spread = torch.zeros(batch, K), torch.ones(batch, dtype=torch.bool), [], [], [], [], []
        for _ in range(K + 1):
            d = torch.distributions.Categorical(logits=scores(net, q, opened, True))
            k = d.sample()
            log.append(d.log_prob(k))
            spread.append(d.entropy())
            value.append(guess(state(q, opened))[:, 0])
            live.append(going.float())
            go = going & (k < K)
            paid.append(-COST * go.float())
            opened = opened.clone()
            opened[go, k[go]] = 1
            going = go
            if not going.any():
                break
        end = right(names(namer, q, opened), q).float()
        left = torch.flip(torch.cumsum(torch.flip(torch.stack(paid), [0]), 0), [0]) + end
        log, value, live, spread = (torch.stack(v) for v in (log, value, live, spread))
        better = left - value
        loss = (-(log * better.detach()) * live).sum() / batch + 0.5 * ((better**2) * live).sum() / batch - 0.01 * (spread * live).sum() / batch
        opt.zero_grad()
        loss.backward()
        opt.step()
    return net.eval()


def fixed(c: Cases, k: int, order=None) -> torch.Tensor:
    """The first k checks of one order, or of a random order for each case."""
    if order is None:
        return (torch.rand(len(c), K, generator=torch.Generator().manual_seed(5)).argsort(1).argsort(1) < k).float()
    opened = torch.zeros(len(c), K)
    opened[:, order[:k]] = 1
    return opened
