"""Read chosen files from pinned TracingInsights commits without checking the repos out."""

import json
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG = json.loads((ROOT / "configs" / "data.json").read_text(encoding="utf-8"))
DATA = Path(os.environ.get("F1DATA", CONFIG["data_dir"])).expanduser()
GB = 1024**3
OPENED = ROOT / "configs" / "locked_test_opened.json"  # written only after the owner has said yes to the locked test
LAST = int(os.environ.get("F1_LAST", 2025))  # the last season that any script reads
if LAST not in range(2018, 2026) and not (LAST == 2026 and OPENED.exists()):
    raise RuntimeError(f"{LAST} is locked")
# The locked test and its rehearsal keep their tables, results and page data apart from the ones of the app.
REPOS = Path(os.environ.get("F1_REPOS", DATA / "repos"))
RESULTS = Path(os.environ.get("F1_RESULTS", ROOT / "results"))
WEB = Path(os.environ.get("F1_WEB", ROOT / "web" / "public" / "data"))


WORKERS = int(os.environ.get("TASKS", 5))  # processes at the same time


def repo_dir(repo: str) -> Path:
    return REPOS / str(repo)


def data_size_gb() -> float:
    return sum(f.stat().st_size for f in REPOS.parent.rglob("*") if f.is_file()) / GB


def check_disk(extra_gb: float = 0.0) -> None:
    """Stop before a download that could break either disk limit."""
    used, free = data_size_gb(), shutil.disk_usage(DATA).free / GB
    if used + extra_gb > CONFIG["max_data_gb"]:
        raise RuntimeError(f"f1data would hold {used + extra_gb:.1f} GB (limit 8)")
    if free - extra_gb < CONFIG["min_free_gb"]:
        raise RuntimeError(f"drive would keep {free - extra_gb:.1f} GB free (limit 12)")


def git(repo: str, *args: str, stdin: bytes | None = None) -> bytes:
    return subprocess.run(
        ["git", "-C", str(repo_dir(repo)), *args], input=stdin, stdout=subprocess.PIPE, check=True
    ).stdout


def ensure_repo(repo: str) -> None:
    """Fetch the pinned commit and its file list, but no file contents."""
    sha, path = CONFIG["repos"][str(repo)], repo_dir(repo)
    if not (path / ".git").exists():
        path.mkdir(parents=True, exist_ok=True)
        git(repo, "init", "-q")
        git(repo, "remote", "add", "origin", f"https://github.com/TracingInsights/{repo}.git")
        git(repo, "config", "remote.origin.promisor", "true")
        git(repo, "config", "remote.origin.partialclonefilter", "blob:none")
    have = subprocess.run(
        ["git", "-C", str(path), "rev-parse", "-q", "--verify", "HEAD"], capture_output=True, text=True
    ).stdout.strip()
    if have != sha:
        (path / ".git" / "shallow.lock").unlink(missing_ok=True)  # left behind when the power failed
        git(repo, "fetch", "-q", "--depth", "1", "--filter=blob:none", "--no-tags", "origin", sha)
        git(repo, "update-ref", "--no-deref", "HEAD", sha)


def scratch(repo: str, name: str) -> str:
    """An empty store beside the others for the raw files of one race, so that they can be deleted again without touching anything else."""
    path = repo_dir(f"tmp-{name}")
    if path.exists():  # left behind when the power failed
        drop_scratch(path.name)
    path.mkdir(parents=True)
    git(path.name, "init", "-q")
    git(path.name, "remote", "add", "origin", f"https://github.com/TracingInsights/{repo}.git")
    git(path.name, "config", "remote.origin.promisor", "true")
    git(path.name, "config", "remote.origin.partialclonefilter", "blob:none")
    return path.name


def drop_scratch(name: str) -> None:
    """Delete a store made by `scratch`, and nothing else."""
    path = repo_dir(name)
    if not name.startswith("tmp-") or path.parent != REPOS:
        raise ValueError(f"not a scratch store: {name}")

    def unlock(function, target, _):
        os.chmod(target, 0o700)
        function(target)

    shutil.rmtree(path, onexc=unlock)


def tree(repo: str) -> dict[str, str]:
    """Path -> blob id for the pinned commit."""
    out = {}
    for rec in git(repo, "ls-tree", "-r", "-z", CONFIG["repos"][str(repo)]).decode("utf-8").split("\0"):
        if rec:
            meta, path = rec.split("\t", 1)
            out[path] = meta.split()[2]
    return out


def _missing(repo: str, ids: list[str]) -> list[str]:
    env = {**os.environ, "GIT_NO_LAZY_FETCH": "1"}
    out = subprocess.run(
        ["git", "-C", str(repo_dir(repo)), "cat-file", "--batch-check"],
        input="\n".join(ids).encode() + b"\n", stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env,
    ).stdout.decode()
    return [line.split()[0] for line in out.splitlines() if line.endswith("missing")]


def fetch(repo: str, ids: list[str]) -> int:
    """Fetch blobs in one batch. Returns how many were missing."""
    need = _missing(repo, sorted(set(ids))) if ids else []
    if need:
        git(
            repo, "-c", "fetch.negotiationAlgorithm=noop", "fetch", "-q", "origin", "--no-tags",
            "--no-write-fetch-head", "--filter=blob:none", "--stdin", stdin="\n".join(need).encode() + b"\n",
        )
    return len(need)


def read_many(repo: str, files: dict[str, str]):
    """Yield (path, bytes) using one long-running cat-file process."""
    proc = subprocess.Popen(
        ["git", "-C", str(repo_dir(repo)), "cat-file", "--batch"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE,
    )
    try:
        for path, blob in files.items():
            proc.stdin.write(blob.encode() + b"\n")
            proc.stdin.flush()
            head = proc.stdout.readline().split()
            if len(head) != 3:
                raise RuntimeError(f"cannot read {path}: {head}")
            body = proc.stdout.read(int(head[2]))
            proc.stdout.read(1)
            yield path, body
    finally:
        proc.stdin.close()
        proc.wait()
