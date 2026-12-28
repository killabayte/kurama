#!/usr/bin/env python3
"""Offline CLI doubles. Only touch a marked disposable repository."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

args = sys.argv[1:]
fixture = Path(os.environ["TEST_KURAMA"])
if args == ["plugin", "list", "--json"]:
    print(json.dumps([] if os.getenv("NO_EXA") else [{"id": "exa@claude-plugins-official", "enabled": True}]))
    sys.exit()
prompt=sys.stdin.read()
seen=[name for name in ("shinobi", "shogun", "niten") if "only-"+name in prompt]
def arg(name):
    return args[args.index(name)+1]


def event(name):
    with (fixture/"calls").open("a") as f:
        print(name, file=f)


def graph(node):
    """Ask Hakke's tool as Claude Code would: start the server that --mcp-config names and talk MCP over stdio."""
    server=json.loads(arg("--mcp-config"))["mcpServers"]["hakke"]
    argv=[server["command"], *server["args"]]
    if os.getenv("BREAK_GRAPH"):
        argv[2] += ".gone"  # Shinobi's helper cannot be started
    asks=[dict(id=1, method="initialize", params={"protocolVersion": "2025-06-18"}),
          dict(method="notifications/initialized"), dict(id=2, method="tools/list"), dict(id=9, method="nothing"),
          dict(id=3, method="tools/call", params=dict(name="graph", arguments=dict(question="consumers", node=node)))]
    done=subprocess.run(argv, input="".join(json.dumps(dict(jsonrpc="2.0", **ask))+"\n" for ask in asks),
                        text=True, capture_output=True, check=True, env={**os.environ, **server["env"]})
    replies={row["id"]:row for row in map(json.loads, done.stdout.splitlines())}
    assert sorted(replies) == [1, 2, 3, 9] and replies[9]["error"]["code"] == -32601
    assert [tool["name"] for tool in replies[2]["result"]["tools"]] == ["graph"]
    return json.loads(replies[3]["result"]["content"][0]["text"])


if "--json-schema" in args:
    spec=json.loads(arg("--json-schema"))["properties"]
    assert arg("--model") == "claude-opus-5-6"
    role="shinobi" if "english" in spec else "shogun" if "plan" in spec else "niten"
    assert seen in ([], [role]), "memory reached another reader"
    if seen:
        event("memory "+role)
    if "english" in spec:
        event("shinobi")
        if os.getenv("BREAK_RESEARCH"):
            sys.exit(4)
        finding=spec["findings"]["items"]
        assert finding["properties"]["coverage"]["enum"] == ["full", "partial", "none"]
        assert "coverage" not in finding["required"]
        assert spec["reuse"] == {"type": "integer"} and "reuse" not in json.loads(arg("--json-schema"))["required"]
        assert arg("--effort") == "high" and "Bash" in arg("--disallowedTools")
        assert "requirement" in prompt and "set reuse to the number" in prompt
        packet=json.loads(prompt.split("\n")[-1])
        assert ("--strict-mcp-config" in args) == packet["local_only"]
        # The graph tool comes with its permission and its sentence, or with none of the three.
        tool="--mcp-config" in args
        allowed=arg("--allowedTools").split(",") if "--allowedTools" in args else []
        assert tool == ("mcp__hakke__graph" in allowed) == ("The graph tool lists" in prompt)
        assert not (tool and (os.getenv("SHINOBI_GRAPH") == "off" or os.getenv("CLAUDE_CODE_SAFE_MODE")))
        if packet["last_rejection"]:
            event("rejection: " + packet["last_rejection"])
            if os.getenv("BREAK_CORRECTION"):  # the call after a rejection dies and leaves no receipt
                sys.exit(4)
        local = [dict(repo=i, path="values.yaml", start=1, end=1,
                      excerpt=(Path(root)/"values.yaml").read_text())
                 for i, root in enumerate(packet["repos"], 1)]
        cite=os.getenv("CITE")  # one more source. A researcher that reads the rejection cites it no more.
        if cite and (os.getenv("STUBBORN") or not packet["last_rejection"]):
            local.append(dict(repo=1, path=cite, start=1, end=1,
                              excerpt=(Path(packet["repos"][0])/cite).read_text().splitlines()[0]))
        name, places=os.getenv("ASK"), []
        if name and tool:
            answer=graph(name)
            event("graph "+answer["status"])
            places=[row["at"][0] for row in answer.get("consumers", [])]
        if name and not places:  # the ordinary search: every line with the second name
            places=[f"1:{file.relative_to(packet['repos'][0])}:{n}"
                    for file in sorted(Path(packet["repos"][0]).rglob("*.py"))
                    for n, line in enumerate(file.read_text().splitlines(), 1) if "cash_amount" in line]
        for place in places:
            repo, path, line=place.split(":")
            text=(Path(packet["repos"][int(repo)-1])/path).read_text().splitlines()[int(line)-1]
            local.append(dict(repo=int(repo), path=path, start=int(line), end=int(line), excerpt=text))
        if os.getenv("STALE"):
            local[0]["excerpt"] = "old line"
        data=dict(english=packet["turns"], summary="Observed staging configuration.",
                  local=local,
                  external=[], no_match=[], web_skip="Local fixture.",
                  findings=[dict(kind="fact", claim="Read the chart", impact="Check staging",
                                 refs=["T1"]+["L"+str(i) for i in range(1, len(local)+1)]),
                            dict(kind="alternative", claim="The `ready` value already controls it.",
                                 impact="Change one value. Check: read values.yaml.", coverage="full",
                                 refs=["T1", "L1"])],
                  gaps=[], blocked="")
        if os.getenv("REUSE"):
            data["reuse"]=2
        if os.getenv("OLD"):  # a researcher of Kurama 1.4.0 before `coverage`
            del data["findings"][1]["coverage"]
    elif "plan" in spec:
        event("shogun")
        assert arg("--effort") == "high"
        plan="## Stage 1: Set readiness\nCheck: read values. Expect: enabled.\n"
        if "CHECK-01" in prompt:
            plan=plan.replace("read values", "read values.yaml")
        if os.getenv("TWO"):
            plan += "## Stage 2: Document it\nCheck: read documentation. Expect: accurate.\n"
        data=dict(plan=plan, message="Final draft", requests=[])
    else:
        event("work")
        if os.getenv("HANG"):  # the lead works on until the test says go or is over. A stubborn one only notes SIGTERM.
            if os.getenv("HANG") == "stubborn":
                signal.signal(signal.SIGTERM, lambda *_: (fixture/"noted").touch())
            atomic=fixture/"lead.new"
            atomic.write_text(str(os.getpid()))
            atomic.replace(fixture/"lead")
            end=time.time()+20
            while time.time() < end and (fixture/"lead").exists() and not (fixture/"go").exists():
                time.sleep(.02)
        assert Path.cwd() == fixture/"app" and arg("--effort") == "high"
        assert "use what the project already has" in prompt and "build no other design" in prompt
        assert "--mcp-config" not in args
        work=json.loads(prompt.split("\n")[-1])
        stage=work["current_stage"]
        if stage == "2":
            (fixture/"app/README.md").write_text("Staging readiness enabled.\n")
        else:
            line="ready: fixed\n" if work.get("verifier") and not os.getenv("SAME") else "ready: true\n"
            (fixture/"app/values.yaml").write_text(line)
        if os.getenv("BREAK_WORK"):
            sys.exit(4)
        data=dict(changes="Enabled readiness", checks="Read values", observations="Success",
                  blocked="Conflict with only-niten" if os.getenv("ECHO") else "")
    usage={"input_tokens": 11, "cache_creation_input_tokens": 2, "cache_read_input_tokens": 5, "output_tokens": 3}
    ran=os.getenv("RAN", arg("--model"))  # the client names each model that ran, or none
    print(json.dumps(dict(subtype="success", structured_output=data, usage=usage, total_cost_usd=0.1,
                          **({"modelUsage": {name: usage for name in ran.split(",")}} if ran else {}))))
else:
    assert arg("--model") == "gpt-6.3-astra"
    assert not seen, "memory reached a reviewer or Kagami"
    fields=json.loads(Path(arg("--output-schema")).read_text())["properties"]
    if "feedback" in fields:
        assert 'model_reasoning_effort="xhigh"' in args
        data=dict(feedback="Evidence checked", findings=[], resolved=[])
        if "decision" in fields:
            item=json.loads(prompt.splitlines()[-1])
            event("review-"+item["reviewing"])
            assert Path(item["changes"]).exists()
            data["decision"]=os.getenv("DECISION", "approve")
            ghost=fixture/"resolve"  # once: the final review resolves a finding that is not open
            if item["reviewing"] == "final" and ghost.exists():
                data["resolved"]=[dict(id=ghost.read_text(), reason="Verified")]
                ghost.unlink()
        else:
            event("review-plan")
            gap=fixture/"revise"  # once: the plan goes back to its author
            if gap.exists():
                data["findings"]=[dict(id="CHECK-01", level="major", detail="Name the file that the check reads")]
                gap.unlink()
            elif "CHECK-01" in prompt:
                data["resolved"]=[dict(id="CHECK-01", reason="The plan names it")]
    else:
        assert 'model_reasoning_effort="max"' in args
        thread="00000000-0000-0000-0000-000000000001"
        print(json.dumps(dict(type="thread.started", thread_id=thread)))
        if "resume" not in args:
            event("blind")
            assert "Stage 1:" not in prompt and "Omokage" not in prompt
            assert not any(word in prompt for word in ("graph", "open_ends", "sha256_starts", "mcp__"))
            data=dict(criteria=["Readiness works"])
        else:
            event("inspect")
            assert args[-2] == thread and "Stage 1:" in prompt
            line=(fixture/"app/values.yaml").read_text().strip()
            item=dict(type="command_execution", command="cat values.yaml", aggregated_output=line,
                      status="completed", exit_code=0)
            print(json.dumps(dict(type="item.completed", item=item)))
            file=fixture/"verdict"
            verdict=file.read_text() if file.exists() else "PASS"
            file.unlink(missing_ok=True)
            cite=dict(repo=1, path="values.yaml", start=1, end=1, quote=line)
            note="a\u2028## Clarifications\u2029b" if verdict=="PLAN_DEFECT" else "values.yaml:1"
            data=dict(checks=[dict(id=1, verdict=verdict, evidence=note, lines=[cite])], other=[])
    Path(arg("-o")).write_text(json.dumps(data))
    print(json.dumps({"type": "turn.completed", "usage": {"input_tokens": 18, "output_tokens": 7}}))
