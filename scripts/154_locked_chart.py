"""The chart of the README: every feature of the locked test in 2025 and in 2026, against its closest baseline. Everything drawn comes from the saved result files.

    python scripts/154_locked_chart.py        writes docs/img/locked-test-*.svg: wide and narrow (for a phone), each for a light and a dark page

One scale for all: how much smaller the error is than that of the closest baseline that counts, in percent. Where higher is better, the error is what is missing to 1.
"""

# ruff: noqa: E501
import importlib
import json
import sys
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "src")]
W = importlib.import_module("145_locked_words")
OUT = ROOT / "docs" / "img"
NAMES = {"stewards": "Steward agent", "slow": "Why is this car slow?", "fingerprint": "Driver fingerprint", "tyres": "Tyre management", "fit": "Track fit", "pits": "Pit crew and strategy",
         "reliability": "Reliability", "driver-or-car": "Driver or car", "forecast": "Tyre-wear forecast", "what-if": "What if they'd pitted earlier?", "mistakes": "Mistake finder",
         "similar": "Find similar laps", "progress": "Driver progress", "following": "Following another car", "development": "Development race", "turning": "Turning points",
         "overtake": "Overtake chance", "telemetry": "Does telemetry help?"}
LOW, HIGH = -65, 65
LIGHT = dict(ink="#1f2328", quiet="#59636e", grid="#d1d9e0", zero="#59636e", passed="#0969da", failed="#cf222e", other="#6e7781", back="#ffffff")
DARK = dict(ink="#f0f6fc", quiet="#9198a1", grid="#3d444d", zero="#9198a1", passed="#58a6ff", failed="#ff7b72", other="#9198a1", back="#0d1117")


def closest(r, counts):
    """The gain over the closest baseline that counts, with its range if the file has one, in percent of that baseline's error."""
    if r["ours"] is None:
        return None
    higher, found = "higher is better" in r["measure"], []
    for n in counts:
        error = 1 - r["baselines"][n] if higher else r["baselines"][n]
        g = r["better_than"].get(n) or {"value": r["ours"] - r["baselines"][n]}
        found.append({k: 100 * g[k] / error for k in ("value", "low", "high") if k in g})
    return min(found, key=lambda g: g["value"])


def rows():
    """The features that had passed before, and the others. Within each: passed, failed, no verdict, and the larger gain first."""
    new, old = W.results()
    rule = W.rules()
    states = {f["n"]: f for f in json.loads((ROOT / "results" / "features.json").read_text(encoding="utf-8"))}
    out = []
    for k, r in new.items():
        counts = list(rule[k]["better"]) or list(r["baselines"])
        out.append(dict(id=k, name=NAMES[k], before=bool(rule[k]["n"]) and states[rule[k]["n"]]["before_2026"] == "passed", verdict=r["verdict"],
                        now=closest(r, counts), was=closest(old[k], counts)))
    order = {"passed": 0, "failed": 1}
    return sorted(out, key=lambda q: (not q["before"], order.get(q["verdict"], 2), -(q["now"] or {"value": -999})["value"]))


def short(q):
    """The verdict in a few words. Some clearly beat every baseline and still failed: they missed another condition of their rule."""
    if q["verdict"] == "failed" and q["now"].get("low", -1) > 0:
        return "failed another rule"
    return {"passed": "passed", "failed": "failed", W.FEW: "too few cases"}.get(q["verdict"], "artificial faults only")


def percent(v):
    v = round(v)
    return f"{W.MINUS if v < 0 else '+' if v > 0 else ''}{abs(v)}%"


def describe(data):
    """The chart in words, for the text description."""
    held = [q["name"] for q in data if q["before"] and q["verdict"] == "passed"]
    fell = [f"{q['name']} ({percent(q['was']['value'])} to {percent(q['now']['value'])})" for q in data if q["before"] and q["verdict"] == "failed"]
    return ("Chart of the locked test: how much smaller the error of each feature was than that of its closest baseline, in 2025 and in 2026. "
            f"Of the features that had passed before, {' and '.join(held)} held in 2026. These failed: {', '.join(fell)}.")


def draw(data, c, narrow):
    wide = 400 if narrow else 900
    left, right = (16, wide - 16) if narrow else (232, wide - 176)
    step, size = (46, 14) if narrow else (28, 14)
    x = lambda v: left + (min(max(v, LOW), HIGH) - LOW) / (HIGH - LOW) * (right - left)  # noqa: E731
    text = lambda a, b, t, col="ink", anchor="start", weight=400, s=size: f'<text x="{a:.1f}" y="{b:.1f}" fill="{c[col]}" text-anchor="{anchor}" font-weight="{weight}" font-size="{s}" stroke="{c["back"]}" stroke-width="{4 if narrow else 0}" paint-order="stroke">{escape(t)}</text>'  # noqa: E731

    def mark(v, y, verdict):
        a = x(v)
        if verdict == "passed":
            return f'<circle cx="{a:.1f}" cy="{y}" r="6" fill="{c["passed"]}"/>'
        if verdict == "failed":
            return f'<path d="M{a - 5:.1f} {y - 5}l10 10m0 -10l-10 10" stroke="{c["failed"]}" stroke-width="3.2" stroke-linecap="round"/>'
        return f'<rect x="{a - 5:.1f}" y="{y - 5}" width="10" height="10" fill="{c["other"]}"/>'

    was = lambda v, y: f'<circle cx="{x(v):.1f}" cy="{y}" r="4.5" fill="{c["back"]}" stroke="{c["quiet"]}" stroke-width="2"/>'  # noqa: E731
    body, y = [], 24
    title = ["2025 against 2026: did it still beat", "its closest baseline?"] if narrow else ["2025 against 2026: did it still beat its closest baseline?"]
    for t in title:
        body.append(text(16, y, t, weight=700, s=17))
        y += 22
    # The key
    keys = [("was", "2025"), ("passed", "2026, passed"), ("failed", "2026, failed"), ("few", "2026, no verdict")]
    a = 16
    for i, (k, t) in enumerate(keys):
        if narrow and i == 2:
            a, y = 16, y + 22
        inner = was(0, y) if k == "was" else mark(0, y, k)
        body += [f'<g transform="translate({a + 8 - x(0):.1f} 0)">{inner}</g>', text(a + 22, y + 5, t, "quiet")]
        a += 170 if narrow else {0: 82, 1: 134, 2: 128}.get(i, 0)
    y += 24
    for t in (["Pale bar: 95% range in 2026. Left of the line: worse than", "the baseline. A bar across it: could be chance."] if narrow else
              ["Pale bar: 95% range in 2026. Left of the line: worse than the baseline. A bar across the line: it could be chance."]):
        body.append(text(16, y, t, "quiet", s=13))
        y += 18
    top, grid = y + 4, []
    y = top
    for group, head in ((True, "Had passed on 2024 and 2025"), (False, "Had not passed before")):
        y += 24
        body.append(text(16, y, head, weight=700))
        y += 8 if narrow else 6
        for q in (q for q in data if q["before"] is group):
            if narrow:
                body += [text(16, y + 14, q["name"]), text(wide - 16, y + 14, short(q), "quiet", "end")]
                m = y + 30
            else:
                m = y + 14
                body += [text(16, m + 5, q["name"]), text(right + 18, m + 5, short(q), "quiet")]
            now, old = q["now"], q["was"]
            if now is None:
                body.append(text(x(0) + 10, m + 5, "no lap to test it on", "quiet", s=13))
            else:
                col = c[q["verdict"]] if q["verdict"] in ("passed", "failed") else c["other"]
                if "low" in now:
                    body.append(f'<rect x="{x(now["low"]):.1f}" y="{m - 4}" width="{x(now["high"]) - x(now["low"]):.1f}" height="8" rx="4" fill="{col}" fill-opacity="0.25"/>')
                body += [f'<line x1="{x(old["value"]):.1f}" x2="{x(now["value"]):.1f}" y1="{m}" y2="{m}" stroke="{c["quiet"]}" stroke-width="1.5"/>', was(old["value"], m), mark(now["value"], m, q["verdict"])]
            y += step
    bottom = y + 6
    for v in (-50, -25, 0, 25, 50):
        zero = v == 0
        grid.append(f'<line x1="{x(v):.1f}" x2="{x(v):.1f}" y1="{top + 8}" y2="{bottom}" stroke="{c["zero" if zero else "grid"]}" stroke-width="{1.5 if zero else 1}"/>')
        body.append(text(x(v), bottom + 18, "0" if zero else percent(v), "quiet", "middle", s=13))
    foot = ["Error against that of the closest baseline", "that counts. Right is better."] if narrow else ["How much smaller the error is than that of the closest baseline that counts. Right is better."]
    y = bottom + 40
    for t in foot:
        body.append(text((left + right) / 2, y, t, "quiet", "middle", s=13))
        y += 18
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {wide} {y}" width="{wide}" height="{y}" role="img" aria-label="{escape(describe(data))}" '
            f'font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Noto Sans,Helvetica,Arial,sans-serif">\n' + "\n".join(grid + body) + "\n</svg>\n")


def files():
    data = rows()
    return {f"locked-test-{'narrow' if narrow else 'wide'}-{'dark' if c is DARK else 'light'}.svg": draw(data, c, narrow) for narrow in (False, True) for c in (LIGHT, DARK)}


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name, svg in files().items():
        (OUT / name).write_text(svg, encoding="utf-8", newline="\n")
    for q in rows():
        print(q["before"], q["name"], q["verdict"], q["was"] and round(q["was"]["value"], 1), "->", q["now"] and {k: round(v, 1) for k, v in q["now"].items()})
    print(describe(rows()))
