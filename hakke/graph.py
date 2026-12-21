"""One tool for Hakke's researcher, served over stdio (MCP): Shinobi's graph questions. Leads, never evidence.

    python3 graph.py SHINOBI_HELPER LOG CALL REPO [REPO ...]

It runs Shinobi's helper with an argument list and no shell. It writes one line per question to LOG, without the
names asked for, and a probe run under SHINOBI_HOME, which it removes at the end. Whatever fails, the answer says
to search as usual: the graph never blocks research."""
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time

QUESTIONS = ("consumers", "dependencies", "path")
PROBE = "Graph questions of a Kurama research call. This run holds no request."
FALLBACK = "The graph gave no answer. Search with your own tools, as you would without it."
TOOL = {"name": "graph",
        "description": "List what uses a Python or Terraform name in the run's repositories (consumers), what it "
                       "uses (dependencies) or how one reaches another (path, from the user to what it uses). "
                       "The rows are leads, never evidence: open each place, read open_ends and search the files "
                       "that the graph does not read.",
        "inputSchema": {"type": "object", "required": ["question", "node"], "additionalProperties": False,
                        "properties": {"question": {"type": "string", "enum": list(QUESTIONS)},
                                       "node": {"type": "string", "description": "A name, PATH::NAME or "
                                                "REPO:PATH::NAME. REPO counts from 1. A Terraform module is "
                                                "its folder."},
                                       "other": {"type": "string", "description": "Where a path ends."},
                                       "depth": {"type": "integer", "minimum": 1, "maximum": 30},
                                       "limit": {"type": "integer", "minimum": 1, "maximum": 500}}}}


class Graph:
    def __init__(self, helper, log, call, repos):
        self.tool, self.log, self.call, self.repos, self.run = helper, Path(log), int(call), repos, None

    def helper(self, *args, stdin=""):
        done = subprocess.run([sys.executable, self.tool, *args], input=stdin, text=True, encoding="utf-8",
                              capture_output=True, timeout=120)
        if done.returncode:
            raise ValueError((done.stderr.strip().splitlines() or ["no reason given"])[-1][:300])
        return json.loads(done.stdout)

    def ask(self, question=None, node=None, other=None, depth=6, limit=40, **unknown):
        started, answer = time.monotonic(), None
        try:
            names = [node] if other is None else [node, other]
            # A name that starts with a dash would reach the helper as an option.
            if (unknown or question not in QUESTIONS or type(depth) is not int or type(limit) is not int
                    or any(not isinstance(name, str) or not name.strip() or name.startswith("-") for name in names)):
                raise ValueError("Ask consumers NODE, dependencies NODE or path NODE OTHER")
            if self.run is None:
                roots = [arg for repo in self.repos for arg in ("--repo", repo)]
                self.run = self.helper("init", "--offline", *roots, stdin=PROBE)["run"]
            answer = self.helper("graph", self.run, question, *names, "--depth", str(depth), "--limit", str(limit))
            if not isinstance(answer, dict) or answer.get("status") == "off":
                raise ValueError("Shinobi's graph is switched off")
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
            answer = {"status": "unavailable", "note": FALLBACK, "reason": str(exc)[:300]}
        try:
            with self.log.open("a", encoding="utf-8") as out:
                out.write(json.dumps({"call": self.call, "question": question if question in QUESTIONS else None,
                                      "status": str(answer.get("status")),
                                      "seconds": round(time.monotonic()-started, 1)})+"\n")
        except OSError:
            pass
        return answer

    def close(self):
        home = os.getenv("SHINOBI_HOME")
        if self.run and home and Path(self.run).parent == Path(home).resolve():
            shutil.rmtree(self.run, ignore_errors=True)


def reply(graph, message):
    """The result of one request, or None for a notification."""
    method, params = message.get("method"), message.get("params") or {}
    if "id" not in message:
        return None
    if method == "initialize":
        return {"result": {"protocolVersion": params.get("protocolVersion", "2024-11-05"),
                           "capabilities": {"tools": {}}, "serverInfo": {"name": "hakke-graph", "version": "1"}}}
    if method == "ping":
        return {"result": {}}
    if method == "tools/list":
        return {"result": {"tools": [TOOL]}}
    if method == "tools/call" and params.get("name") == TOOL["name"]:
        given = params.get("arguments")
        answer = graph.ask(**given) if isinstance(given, dict) else graph.ask()
        return {"result": {"content": [{"type": "text", "text": json.dumps(answer, ensure_ascii=False)}],
                           "isError": False}}
    return {"error": {"code": -32601, "message": "Method not found"}}


def main(argv):
    graph = Graph(argv[0], argv[1], argv[2], argv[3:])
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))  # leave through `finally`
    try:
        for line in sys.stdin:
            try:
                message = json.loads(line)
            except ValueError:
                continue
            answer = reply(graph, message) if isinstance(message, dict) else None
            if answer is not None:
                print(json.dumps({"jsonrpc": "2.0", "id": message["id"], **answer}), flush=True)
    finally:
        graph.close()


if __name__ == "__main__":
    main(sys.argv[1:])
