#!/usr/bin/env python3
"""Offline CLI doubles. Only touch a marked disposable repository."""
import json
import os
from pathlib import Path
import sys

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


if "--json-schema" in args:
    spec=json.loads(arg("--json-schema"))["properties"]
    assert arg("--model") == "claude-opus-5-5"
    role="shinobi" if "english" in spec else "shogun" if "plan" in spec else "niten"
    assert seen in ([], [role]), "memory reached another reader"
    if seen:
        event("memory "+role)
    if "english" in spec:
        event("shinobi")
        finding=spec["findings"]["items"]
        assert finding["properties"]["coverage"]["enum"] == ["full", "partial", "none"]
        assert "coverage" not in finding["required"]
        assert arg("--effort") == "xhigh" and "Bash" in arg("--disallowedTools")
        assert "requirement" in prompt
        packet=json.loads(prompt.split("\n")[-1])
        assert ("--strict-mcp-config" in args) == packet["local_only"]
        if packet["last_rejection"]:
            event("rejection: " + packet["last_rejection"])
        local = [dict(repo=i, path="values.yaml", start=1, end=1,
                      excerpt=(Path(root)/"values.yaml").read_text())
                 for i, root in enumerate(packet["repos"], 1)]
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
    elif "plan" in spec:
        event("shogun")
        assert arg("--effort") == "xhigh"
        plan="## Stage 1: Set readiness\nCheck: read values. Expect: enabled.\n"
        if os.getenv("TWO"):
            plan += "## Stage 2: Document it\nCheck: read documentation. Expect: accurate.\n"
        data=dict(plan=plan, message="Final draft", requests=[])
    else:
        event("work")
        assert Path.cwd() == fixture/"app" and arg("--effort") == "xhigh"
        work=json.loads(prompt.split("\n")[-1])
        stage=work["current_stage"]
        if stage == "2":
            (fixture/"app/README.md").write_text("Staging readiness enabled.\n")
        else:
            line="ready: fixed\n" if work.get("verifier") else "ready: true\n"
            (fixture/"app/values.yaml").write_text(line)
        if os.getenv("BREAK_WORK"):
            sys.exit(4)
        data=dict(changes="Enabled readiness", checks="Read values", observations="Success",
                  blocked="Conflict with only-niten" if os.getenv("ECHO") else "")
    usage={"input_tokens": 11, "cache_creation_input_tokens": 2, "cache_read_input_tokens": 5, "output_tokens": 3}
    print(json.dumps(dict(subtype="success", structured_output=data, usage=usage, total_cost_usd=0.1)))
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
        else:
            event("review-plan")
    else:
        assert 'model_reasoning_effort="max"' in args
        thread="00000000-0000-0000-0000-000000000001"
        print(json.dumps(dict(type="thread.started", thread_id=thread)))
        if "resume" not in args:
            event("blind")
            assert "Stage 1:" not in prompt and "Omokage" not in prompt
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
