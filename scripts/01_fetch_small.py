"""Fetch the small files (no telemetry) for seasons up to 2025. 2026 is locked and is skipped."""

import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from f1ri import gitstore as g

SMALL = {"rcm.json", "session_info.json", "drivers.json", "session_laptimes.json", "weather.json", "corners.json"}
SEASONS = [str(y) for y in range(2018, g.LAST + 1)]


def job(repo):
    g.ensure_repo(repo)
    files = g.tree(repo)
    if repo == "DDocs":
        want = {p: b for p, b in files.items()
                if p.endswith(".json") and p.startswith(tuple(f"extracted/{y}/" for y in SEASONS))}
    else:
        want = {p: b for p, b in files.items() if p.rsplit("/", 1)[-1] in SMALL}
    return repo, len(want), g.fetch(repo, list(want.values()))


if __name__ == "__main__":
    g.check_disk(1.0)
    with ThreadPoolExecutor(4) as ex:
        for repo, files, new in ex.map(job, ["DDocs", *SEASONS]):
            print(f"{repo}: {files} files, {new} newly fetched", flush=True)
    print(f"f1data {g.data_size_gb():.2f} GB")
