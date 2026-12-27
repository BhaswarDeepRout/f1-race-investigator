"""Checksums of everything that the locked test uses: code, settings, choices, models and the data of earlier seasons. The files themselves stay where they are.

    python scripts/141_freeze.py write    after the rehearsal: writes configs/frozen.json
    python scripts/141_freeze.py check    before the test: stops if anything changed. The locked test calls this itself
"""

import hashlib
import importlib
import importlib.metadata as M
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
OUT = ROOT / "configs" / "frozen.json"
PACKAGES = ("numpy", "pandas", "pyarrow", "scipy", "scikit-learn", "lightgbm", "torch")


def checksum(f):
    """Of text without the difference between Windows and other line ends, so that a fresh copy of the repo gives the same."""
    b = f.read_bytes()
    return hashlib.sha256(b if f.suffix in (".npz", ".npy", ".pt", ".parquet") else b.replace(b"\r\n", b"\n")).hexdigest()


def scripts():
    """The scripts of the steps, and every script that one of them loads."""
    L = importlib.import_module("140_locked_test")
    todo = ["140_locked_test", "141_freeze"]
    todo += [c[0][:-3] for _, c in L.steps(2025) if c[0].endswith(".py")]
    seen = []
    while todo:
        n = todo.pop()
        if n not in seen:
            seen.append(n)
            todo += re.findall(r'"(\d\d\d?_\w+)(?:\.py)?"', (ROOT / "scripts" / f"{n}.py").read_text(encoding="utf-8"))
    return [f"scripts/{n}.py" for n in seen]


def website():
    """The simulation in TypeScript and what it loads."""
    todo, seen = [ROOT / "web" / "tools" / "check-tyres.mjs"], []
    while todo:
        f = todo.pop()
        if f not in seen:
            seen.append(f)
            for q in re.findall(r'(?:from|import\()\s*"(\.[^"]+)"', f.read_text(encoding="utf-8")):
                todo += [p for e in ("", ".ts", ".tsx") if (p := (f.parent / (q + e)).resolve()).is_file()]
    return [f.relative_to(ROOT).as_posix() for f in seen]


def in_repo():
    choices = [f"results/{f.name}" for f in (ROOT / "results").glob("*.json") if "choice" in f.name] + ["results/slow_looks.json", "results/telemetry_test.json",
               "results/season_settings.json", "results/locked_2025_rehearsal.json"]
    configs = [f"configs/{f.name}" for f in (ROOT / "configs").glob("*.json") if f.name not in ("frozen.json", "locked_test_opened.json", "features.json", "audit.json")]
    return sorted({*scripts(), *website(), *choices, *configs, *(f"src/f1ri/{f.name}" for f in (ROOT / "src" / "f1ri").glob("*.py"))})


def state():
    L = importlib.import_module("140_locked_test")
    data = Path(json.loads((ROOT / "configs" / "data.json").read_text(encoding="utf-8"))["data_dir"]).expanduser()
    return dict(python=sys.version.split()[0], packages={p: M.version(p) for p in PACKAGES}, code_and_settings={f: checksum(ROOT / f) for f in in_repo()},
                data={f.relative_to(data).as_posix(): checksum(f) for f in sorted(L.wanted(data, 2026))})


def together(files):
    return hashlib.sha256("".join(f"{k} {v}\n" for k, v in sorted(files.items())).encode()).hexdigest()


def differences(old, new):
    out = [k for k in ("python", "packages") if old[k] != new[k]]
    for part in ("code_and_settings", "data"):
        out += [f for f in sorted({*old[part], *new[part]}) if old[part].get(f) != new[part].get(f)]
    return out


if __name__ == "__main__":
    now = state()
    if sys.argv[1] == "write":
        OUT.write_text(json.dumps(now, indent=1) + "\n", encoding="utf-8", newline="\n")
        for part in ("code_and_settings", "data"):
            print(part, len(now[part]), "files", together(now[part]))
        print("frozen.json", checksum(OUT), "test script", now["code_and_settings"]["scripts/140_locked_test.py"])
    else:
        changed = differences(json.loads(OUT.read_text(encoding="utf-8")), now)
        if changed:
            sys.exit("Changed since the freeze: " + ", ".join(changed[:20]))
        print("Nothing changed since the freeze.")
