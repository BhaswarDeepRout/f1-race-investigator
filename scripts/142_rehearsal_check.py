"""Does the rehearsal of the locked test give the published numbers? The same scores for 2025, once from the tables that the rehearsal built again and once from the tables of the app.

    python scripts/142_rehearsal_check.py        writes results/locked_rehearsal_check.json
"""

import importlib
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "src"), str(HERE)]
L = importlib.import_module("140_locked_test")
ONE = "import importlib, json, sys; sys.path[:0] = ['scripts', 'src']; L = importlib.import_module('140_locked_test'); print('RESULT' + json.dumps(L.SCORES[sys.argv[1]](2025)))"


def results(name):
    return json.loads((HERE.parent / "results" / f"{name}.json").read_text(encoding="utf-8"))


def from_the_app(name):
    env = {**os.environ, "F1_LAST": "2025", "PYTHONUTF8": "1", "PYTHONWARNINGS": "ignore"}
    q = subprocess.run([sys.executable, "-c", ONE, name], env=env, cwd=HERE.parent, stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8")
    if q.returncode:
        raise RuntimeError(f"{name}: {q.stderr[-1500:]}")
    return json.loads(q.stdout.split("RESULT")[1])


def main():
    built = results("locked_2025_rehearsal")["features"]
    subprocess.run(["node", "tools/check-tyres.mjs", "locked"], env={**os.environ, "F1_LAST": "2025"}, cwd=HERE.parent / "web", stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, check=True)
    names = [k for k in L.RULES if built[k]["cases"] and k != "mistakes"]  # its laps for 2025 alone were never fetched for the app
    with ThreadPoolExecutor(3) as ex:
        app = dict(zip(names, ex.map(from_the_app, names)))
    out = {k: dict(built_again=built[k]["ours"], tables_of_the_app=app[k]["ours"], cases=[built[k]["cases"], app[k]["cases"]],
                   largest_difference=round(max([abs(built[k]["ours"] - app[k]["ours"])] + [abs(v - app[k]["baselines"][b]) for b, v in built[k]["baselines"].items()]), 4)) for k in names}
    steward, old = results("steward_check_2")["by_season"], results("telemetry_test")
    out["published"] = dict(stewards_2025=steward.get("2025"), telemetry_2025={k: round(v["auc_by_season"]["2025"], 4) for k, v in old["scores"].items() if k in ("text only", "text plus telemetry")})
    (HERE.parent / "results" / "locked_rehearsal_check.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
