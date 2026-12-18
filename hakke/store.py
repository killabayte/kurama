"""Durable checkpoints. Treat repository contents as untrusted data."""
import contextlib
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import uuid

ROOT = Path(__file__).resolve().parents[1]


class Stop(Exception):
    """A recoverable stop explained by the CLI."""


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def encode(data):
    return json.dumps(data, sort_keys=True, ensure_ascii=False, allow_nan=False)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(data):
    return hashlib.sha256(encode(data).encode()).hexdigest()


def atomic(path, data):
    text = data if isinstance(data, str) else encode(data) + "\n"
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False) as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, path)
    fd = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def repo(path):
    base = Path(path).expanduser().resolve(strict=True)
    proc = subprocess.run(["git", "-C", base, "rev-parse", "--show-toplevel"],
                          text=True, capture_output=True, timeout=30)
    if proc.returncode:
        raise Stop(f"Expected a Git worktree at {base}")
    return Path(proc.stdout.rstrip("\n")).resolve(strict=True)


def home():
    state = Path(os.environ.get("XDG_STATE_HOME", Path.home()/".local/state"))
    for key in ("KURAMA_HOME", "MURAKUMO_HOME"):
        if key in os.environ:
            if not os.environ[key]:
                raise Stop(f"Set {key} to a nonempty directory")
            return Path(os.environ[key]).expanduser().resolve()
    current, old = state/"kurama", state/"murakumo"
    if os.path.lexists(old):
        if os.path.lexists(current):
            raise Stop("Two state roots found. Select one with KURAMA_HOME.")
        return old.resolve()
    return current.resolve()


def project(root):
    return home()/digest(str(root))[:20]


@contextlib.contextmanager
def locked(repos):
    folder = home()/"locks"
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    with contextlib.ExitStack() as stack:
        for root in sorted(set(repos)):
            f = stack.enter_context((folder/digest(str(root))).open("a"))
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                raise Stop(f"Another Kurama process is using {root}") from None
        yield


def validate(config):
    for key in ("shinobi", "shogun", "niten", "kagami"):
        spec = config[key]
        pairs = [("model", "effort")]
        if key in {"shogun", "niten"}:
            pairs.append(("reviewer", "reviewer_effort"))
        for name, level in pairs:
            if (not re.fullmatch(r"[A-Za-z0-9][\w.:/-]*", spec[name])
                    or spec[level] not in ("low", "medium", "high", "xhigh", "max", "ultra")):
                raise Stop(f"Bad model configuration for {key}")
    if config["kagami"]["effort"] != "max" or config["shinobi"]["effort"] != "xhigh":
        raise Stop("Kagami requires max and Shinobi requires xhigh")


def create(repos, family, config, turns, limit, repairs, local):
    validate(config)
    if any(home().is_relative_to(Path(r)) for r in repos):
        raise Stop("Choose KURAMA_HOME outside all target repositories")
    if not turns or any(not isinstance(t, str) or not t.strip() for t in turns):
        raise Stop("Supply at least one nonempty task message")
    if len(set(repos)) != len(repos):
        raise Stop("Each repository must be distinct")
    run_id = uuid.uuid4().hex[:12]
    path = project(repos[0])/"runs"/run_id
    path.mkdir(mode=0o700, parents=True)
    state = dict(schema=1, id=run_id, repos=repos, family=str(family), models=config,
                 turns=turns, created=now(), phase="research", local=local,
                 max_calls=limit, max_repairs=repairs, repairs=0, calls=[], events=[],
                 handoffs=[], approval=None, plan=None, findings=None, pending=None)
    atomic(path/"task.md", "\n\n".join(turns))
    atomic(path/"kagami.json", {"solo": {"model": config["kagami"]["model"], "kagami": "max"}})
    save(path, state, "created")
    return path


def load(root, name):
    if not re.fullmatch("[0-9a-f]{12}", name):
        raise Stop("Supply the 12-character run ID printed by Kurama")
    path = project(root)/"runs"/name
    state = read(path/"state.json")
    if state["schema"] != 1 or state["repos"][0] != str(root) or state["id"] != name:
        raise Stop("Run identity or state version mismatch")
    return path, state


def save(path, state, event):
    state["updated"] = now()
    state["events"].append([state["updated"], state["phase"], event])
    atomic(path/"state.json", state)


def stages(plan):
    """Read Shogun's stage headings, ignoring examples in fenced code."""
    items, fence = [], None
    for line in plan.splitlines():
        if fence:
            if re.fullmatch(r" {0,3}" + re.escape(fence[0]) + "{"+str(len(fence))+",}\\s*", line):
                fence = None
            continue
        match = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
        if match:
            fence = match[1]
        elif re.match(r"^##\s+Stage\b", line, re.I):
            match = re.fullmatch(r"## Stage ([1-9]\d*):\s+(.+)", line)
            if not match or int(match[1]) != len(items)+1 or not match[2].strip():
                raise Stop("Expected ordered '## Stage N: title' headings")
            items.append(match[2].strip())
    if fence or not items or len(set(items)) != len(items):
        raise Stop("Require at least one distinct stage and closed code fences")
    return items
