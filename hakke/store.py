"""Durable checkpoints. Treat repository contents as untrusted data."""
import contextlib
from datetime import date, datetime, timezone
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
    if "KURAMA_HOME" in os.environ:
        if not os.environ["KURAMA_HOME"]:
            raise Stop("Set KURAMA_HOME to a nonempty directory")
        return Path(os.environ["KURAMA_HOME"]).expanduser().resolve()
    return (state/"kurama").resolve()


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
    if config["kagami"]["effort"] not in ("high", "xhigh", "max", "ultra"):
        raise Stop("Unsupported Kagami effort")
    if config["shinobi"]["effort"] != "high":
        raise Stop("Kurama pins Shinobi at high")


# The Omokage packet contract: omokage/docs/integration.md.
READERS = ("shinobi", "shogun", "niten")
LABEL = re.compile("[A-Za-z0-9][A-Za-z0-9_.-]{0,79}")
FACT = {"key", "version", "value", "source", "expires"}


def packets(files):
    """Check Omokage context packets without the key. Reject the run instead of dropping a fact."""
    rows = {}
    for file in files:
        try:
            path = Path(file).resolve()
            box = read(path)
            body = box["payload"]
            facts, reader = body["facts"], body["reader"]
            keys = [fact["key"] for fact in facts]
            raw = json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
            if (set(box) != {"payload", "sha256"} or set(body) != {"schema", "scope", "reader", "facts"}
                    or body["schema"] != "omokage.context.v1" or reader not in READERS or reader in rows
                    or not 1 <= len(facts) <= 5 or len(raw) > 4096 or keys != sorted(set(keys))
                    or not all(LABEL.fullmatch(name) for name in [body["scope"], *keys])
                    or not all(set(fact) == FACT and type(fact["version"]) is int and fact["version"] > 0
                               and all(isinstance(fact[k], str) and fact[k].strip()
                                       for k in ("value", "source", "expires"))
                               and fact["expires"] >= str(date.today()) for fact in facts)
                    or hashlib.sha256(raw).hexdigest() != box["sha256"]):
                raise ValueError
        except (OSError, ValueError, KeyError, TypeError):
            raise Stop(f"Rejected memory packet {file}. Pass unchanged, unexpired Omokage context "
                       "output, one packet per reader.") from None
        rows[reader] = dict(reader=reader, scope=body["scope"], sha256=box["sha256"], path=str(path),
                            versions={fact["key"]:fact["version"] for fact in facts}, payload=body)
    if len({row["scope"] for row in rows.values()}) > 1:
        raise Stop("Use packets from one Omokage scope in a run")
    return [rows[name] for name in sorted(rows)]


def create(repos, family, config, turns, limit, repairs, local, memory=(), research_only=False):
    validate(config)
    if any(Path(p).is_relative_to(r) for r in repos for p in [home()]+[row["path"] for row in memory]):
        raise Stop("Choose KURAMA_HOME and memory packets outside all target repositories")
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
                 handoffs=[], approval=None, plan=None, findings=None, pending=None, research_only=research_only)
    if memory:
        # Pins and the operator's file path only. The fact values stay in that file.
        state["memory"] = [{k:v for k, v in row.items() if k != "payload"} for row in memory]
    atomic(path/"task.md", "\n\n".join(turns))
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


@contextlib.contextmanager
def logged(path, state, name, began):
    """Two lines in RUN_DIR/commands.jsonl: when a command that can change this run started, and when it ended. They are
    no saved step, so the approval key and the nonce stay as they are. A killed process leaves no second line. A line
    that cannot be written stops nothing."""
    key = uuid.uuid4().hex[:12]
    def line(event, time):
        with contextlib.suppress(OSError):
            with (path/"commands.jsonl").open("a", encoding="utf-8") as f:
                f.write(encode(dict(id=key, command=name, event=event, time=time, phase=state["phase"]))+"\n")
    line("start", began)
    try:
        yield
    finally:
        line("end", now())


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
