"""Reliability: how often a team's cars stopped before the end, counted by what a source says about it. Never a guess at a cause.

The published results name a cause up to 2023. For 2024 and 2025 they only say "Retired", so a stop of those years is "reason unknown", unless the race director noted an incident.
"""

from scipy.stats import beta

MECHANICAL = {
    "battery", "brakes", "cooling system", "differential", "driveshaft", "electrical", "electronics", "engine", "exhaust", "front wing", "fuel leak", "fuel pressure", "fuel pump", "gearbox",
    "hydraulics", "mechanical", "oil leak", "overheating", "power loss", "power unit", "radiator", "rear wing", "steering", "suspension", "transmission", "turbo", "tyre", "undertray", "vibrations",
    "water leak", "water pressure", "water pump", "wheel", "wheel nut",
}
CRASH = {"accident", "collision", "collision damage", "damage", "debris", "spun off"}
OTHER = {"illness", "out of fuel", "puncture"}  # named, but neither a part of the car that failed nor a crash
ENDS = ("finished", "mechanical", "crash", "other", "unknown", "disqualified", "did not start")

# One team under another name in the season before.
SAME = {"AlphaTauri": "RB", "Racing Bulls": "RB", "Toro Rosso": "RB", "Alfa Romeo": "Sauber", "Alfa Romeo Racing": "Sauber", "Kick Sauber": "Sauber", "Audi": "Sauber", "Racing Point": "Aston Martin",
        "Force India": "Aston Martin", "Renault": "Alpine"}
HOLD = 100  # starts: how strongly a team's share is pulled towards the field's. Chosen on 2019 to 2023
PAIR = 0.07  # how alike the two cars of a team end the same race, measured on 2019 to 2023


def kind(status: str, place: str, noted: bool) -> str:
    """How a car's race ended, as far as a source says. `noted`: the race director's messages noted a collision, or a car forced off, with this car when it stopped."""
    s = status.strip().lower()
    if place == "W" or s in ("did not start", "withdrew", "did not qualify", "did not prequalify"):
        return "did not start"
    if s in MECHANICAL:
        return "mechanical"
    if s in CRASH:
        return "crash"
    if s in OTHER:
        return "other"
    if s == "disqualified":
        return "disqualified"  # not a stop: the car did not fail and did not crash
    if s.startswith("+") or s in ("finished", "lapped"):
        return "finished"
    return "crash" if noted else "unknown"


# F1DB's reasons are free words, so they are sorted by what is in them. Contact comes first: "accident damage" is a crash, whatever broke.
CONTACT = ("accident", "collision", "spun", "crash", "debris", "contact")
NEITHER = ("puncture", "tyre", "illness", "unwell", "injur", "out of fuel", "disqualified")
PART = ("engine", "power", "gearbox", "transmission", "hydraulic", "brake", "suspension", "electr", "battery", "oil", "water", "coolant", "cooling", "fuel", "heating", "turbo", "exhaust",
        "clutch", "wheel", "steering", "driveshaft", "halfshaft", "differential", "undertray", "floor", "wing", "radiator", "mechanical", "technical", "vibration", "throttle", "pneumatic",
        "bodywork", "software", "sensor")


def named(reason: str) -> str:
    """What F1DB's reason says: a failure of the car, a crash, neither, or nothing known. A failure counts only if a part of the car, or "mechanical", is named."""
    s = reason.strip().lower()
    for kind, words in (("crash", CONTACT), ("other", NEITHER), ("mechanical", PART)):
        if any(w in s for w in words):
            return kind
    return "unknown"


def record(k: int, n: int, pair: float = PAIR) -> tuple[float, float, float]:
    """A team's own share and its exact 95% range, pulled towards nothing."""
    few = 1 + max(0.0, pair)
    a, b = k / few, (n - k) / few
    return k / n, float(beta.ppf(0.025, a, b + 1)) if k else 0.0, float(beta.ppf(0.975, a + 1, b)) if k < n else 1.0


def unexplained(end: str, noted: bool) -> bool:
    """The car stopped and the race director noted no incident with it. The same rule for every season, because the published causes end with 2023."""
    return end in ("mechanical", "crash", "other", "unknown") and not noted


def share(k: int, n: int, prior: float, hold: float = HOLD, pair: float = PAIR) -> tuple[float, float, float]:
    """A share pulled towards the field's, as if there were `hold` starts more, with its 95% range. Two cars of a team in one race count as less than two if they tend to end alike."""
    few = 1 + max(0.0, pair)
    a, b = k / few + hold * prior, (n - k) / few + hold * (1 - prior)
    return float(a / (a + b)), float(beta.ppf(0.025, a, b)), float(beta.ppf(0.975, a, b))
