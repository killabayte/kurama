#!/usr/bin/env python3
"""The checks behind /add-skill: the rules of the family catalog, and the catalog against the local checkouts.

Read only. It starts no model and changes no repository. It decides nothing: the maintainer session does."""
import argparse
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parents[4]  # the checkout that holds this skill and family.json
SHA = re.compile("[0-9a-f]{7,40}")


class Invalid(ValueError):
    """The catalog breaks a rule, so it is no evidence."""


def parse(text):
    def unique(items):
        keys = [key for key, _ in items]
        twice = sorted({key for key in keys if keys.count(key) > 1})
        if twice:
            raise Invalid("Duplicate ID "+twice[0])
        return dict(items)
    catalog = json.loads(text, object_pairs_hook=unique)
    projects = catalog["projects"]
    live = lambda name: projects[name]["status"] == "published"
    if catalog.get("schema") != "kurama.family.v1" or catalog.get("home") not in projects:
        raise Invalid("Unknown catalog schema or home project")
    for name, project in projects.items():
        if project["status"] not in ("published", "planned"):
            raise Invalid(f"{name}: the status is published or planned")
        if live(name) and not (project.get("repository") and project.get("entry")):
            raise Invalid(f"{name}: a published project has a repository and an entry")
        for path in files(project):
            if PurePosixPath(path).is_absolute() or ".." in PurePosixPath(path).parts:
                raise Invalid(f"{name}: {path} must stay inside the checkout")
        for edge in project.get("needs", []):
            if edge["kind"] not in ("runtime", "data"):
                raise Invalid(f"{name}: a need is a runtime call or a data exchange")
            # An optional need may name a planned project: it is unavailable, not wrong.
            if edge["on"] not in projects or edge.get("required") and live(name) and not live(edge["on"]):
                raise Invalid(f"{name} needs {edge['on']}: it is unknown, or it is required and only planned")
    def walk(name, trail):  # A project cannot wait for itself. A repair route is a loop with a bound, not a need.
        if name in trail:
            raise Invalid("Prerequisite cycle: "+" > ".join(trail[trail.index(name):]+[name]))
        for edge in projects[name].get("needs", []):
            if edge.get("required"):
                walk(edge["on"], trail+[name])
    for name in projects:
        walk(name, [])
    for loop in catalog.get("loops", []):
        if not loop.get("bound") or any(name not in projects for name in loop["route"]):
            raise Invalid("A loop has a bound and known projects: "+" > ".join(loop["route"]))
    return catalog


def files(project):
    return [path for path in [project.get("entry"), *project.get("contracts", []), project.get("members"),
                              project.get("stages")] if path]


def used_by(catalog, name):
    """Who relies on a project and how: the reverse of the needs, the CI pins and the review membership."""
    rows = []
    for other, project in catalog["projects"].items():
        rows += [{"id": other, "kind": edge["kind"], "required": bool(edge.get("required")), "what": edge.get("what")}
                 for edge in project.get("needs", []) if edge["on"] == name]
        if name in project.get("ci", []):
            rows.append({"id": other, "kind": "ci"})
        if project.get("members") and catalog["projects"][name]["status"] == "published":
            rows.append({"id": other, "kind": "review"})
    return rows


def git(folder, *args):
    return subprocess.run(["git", "-c", "core.fsmonitor=false", "-C", str(folder), *args], capture_output=True,
                          text=True, env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"})


def rows(text):
    """The lines of a workflow as column and content, a list dash apart. No comments and no text of `run: |` blocks."""
    found, block = [], None
    for line in text.splitlines():
        body, column = line.strip(), len(line)-len(line.lstrip())
        if not body or body.startswith("#") or block is not None and column > block:
            continue
        body, block = re.sub(r"\s+#.*$", "", body), None
        while body == "-" or body.startswith("- "):
            found.append((column, "-"))
            rest = body[1:].lstrip()
            body, column = rest, column+len(body)-len(rest)
        body = re.sub(r"^&\S+\s*", "", body)  # the name of an anchor says nothing about what follows
        if re.search(r"(^|:\s+)[|>][-+\d]*$", body):
            block = column
        if body:
            found.append((column, body))
    return found


def pair(body):
    """A `key: value` line without quotes and without the name of an anchor."""
    key, _, value = body.partition(":")
    return key.strip(" '\""), re.sub(r"^&\S+\s*", "", value.strip()).strip("'\"")


def parts(value):
    """The items between brackets on one line, or None when they do not close on it. An inner item stays whole."""
    found, depth, quote, escaped = [""], 0, "", False
    for i, sign in enumerate(value[1:-1], 1):
        if escaped:
            escaped = False
        elif quote:
            if quote == '"' and sign == "\\":
                escaped = True
            elif quote == "'" and sign == "'" and value[i+1] == "'":
                escaped = True
            elif sign == quote:
                quote = ""
        elif sign in "'\"" and found[-1].rstrip()[-1:] in ("", ":", ",", "{", "["):
            quote = sign
        else:
            depth += (sign in "{[")-(sign in "}]")
        if sign == "," and not depth and not quote:
            found.append("")
        else:
            found[-1] += sign
    closed = len(value) > 1 and value[0]+value[-1] in ("{}", "[]") and not depth and not quote
    return [item.strip() for item in found if item.strip()] if closed else None


def checkout(step):
    """The inputs of a checkout step in block form or in braces on one line, or None when they stand somewhere else."""
    keys = [i for i, (column, _) in enumerate(step) if column == step[0][0]]
    at = next((i for i in keys if pair(step[i][1])[0] == "with"), None)
    if at is None:
        return {}
    value = pair(step[at][1])[1]
    if value.startswith("{") and parts(value) is not None:
        inputs = dict(map(pair, parts(value)))
    elif value:
        return None
    else:
        below = step[at+1:next((i for i in keys if i > at), len(step))]
        inputs = dict(pair(body) for column, body in below if column == below[0][0])
    return None if "<<" in inputs else {key.lower(): value for key, value in inputs.items()}


def hidden(value, level):
    """Whether an alias, or brackets in place of `jobs`, a job, its `steps` or a step, can hold a checkout.

    Only a `uses` of a job or of a step counts, not one in `env`, `with`, a matrix or a text."""
    if not value.startswith(("{", "[")):
        return value.startswith("*")
    items = parts(value)
    if items is None:
        return True
    if level == "steps":
        return any(hidden(item, "step") for item in items)
    own = dict(map(pair, items))
    if level == "jobs":
        return any(hidden(job, "job") for job in own.values())
    return ("<<" in own or hidden(own.get("steps", ""), "steps") or "uses" in own and bool(re.match(
        r"actions/checkout@|[^\w.]|$|(?!\./)[\w./-]+/\.github/workflows/", own["uses"], re.I)))


def pins(folder):
    """The repositories that the CI of a checkout tests against, with each `ref` that it gives for them.

    This is a limited reader for direct checkout steps in workflow files. It reads block inputs and one-line
    mappings and reports selected forms it cannot interpret. It does not inspect the implementation of actions or
    establish that every checkout has been found."""
    found, unread = {}, []
    for path in sorted((folder/".github/workflows").glob("*.y*ml")):
        lines, above = rows(path.read_text(encoding="utf-8")), []
        say = lambda what: unread.append(f"{path.name}: {what}")
        for start, (column, body) in enumerate(lines):
            # `above` holds the keys that this line stands below. A dash can stand in the column of its key.
            while above and (above[-1][0] > column or above[-1][0] == column and (body != "-" or above[-1][1] == "-")):
                above.pop()
            keys, (key, value) = [name for _, name in above], ("-", "") if body == "-" else pair(body)
            above.append((column, key))
            if (keys or [key])[0] != "jobs":
                continue
            if len(keys) < 2 or len(keys) == 2 and key == "steps":  # `jobs`, a job, or its steps
                if hidden(value, ("jobs", "job", "steps")[len(keys)]):
                    say(f"`{key}` in an unread form")
            elif len(keys) == 2 and key == "uses":
                if not re.match(r"[\w.]", value):
                    say("an unread `uses` value")
                elif not (value.startswith("./") and (folder/value).is_file()):
                    say(f"the workflow {value} is not in this checkout")
            elif len(keys) == 3 and keys[2] == "steps" and key == "-":
                step = lines[start+1:next((i for i in range(start+1, len(lines)) if lines[i][0] <= column), len(lines))]
                inputs = dict(pair(text) for at, text in step if at == step[0][0])
                if step and hidden(step[0][1], "step") or "<<" in inputs:
                    say("a step in an unread form")
                elif "uses" in inputs and not re.match(r"[\w.]", inputs["uses"]):
                    say("an unread `uses` value")
                elif inputs.get("uses", "").lower().startswith("actions/checkout@"):
                    inputs = checkout(step)
                    repository = (inputs or {}).get("repository")
                    if inputs is None or repository is not None and not re.fullmatch(r"[\w.-]+/[\w.-]+", repository):
                        say("a checkout with an unread "+("`with`" if inputs is None else "`repository`"))
                    elif repository:  # without one, a step checks out its own repository
                        found.setdefault(repository, set()).add(inputs.get("ref", ""))
    return found, unread


def inspect(catalog, family, here=HERE):
    """What the local checkouts show against the catalog. It changes nothing in them."""
    projects = catalog["projects"]
    live = sorted(name for name, project in projects.items() if project["status"] == "published")
    ids = {projects[name]["repository"]: name for name in live}
    where = lambda name: here if name == catalog["home"] else Path(family)/name
    state, tested = {}, {}
    for name, project in projects.items():
        folder = where(name)
        head = name in live and (folder/".git").exists() and git(folder, "rev-parse", "HEAD")
        if name not in live:
            state[name] = {"state": "planned"}
        elif not head or head.returncode:
            state[name] = {"state": "absent"}  # no checkout, or one that Git cannot read
        else:
            stale = [f"no file {path}" for path in files(project) if not (folder/path).is_file()]
            tested[name], unread = pins(folder)
            stale += unread
            ci = sorted(ids.get(slug, slug) for slug in tested[name])
            if ci != sorted(project.get("ci", [])):
                stale.append("its CI tests against "+(", ".join(ci) or "no sibling"))
            stale += [f"a CI checkout of {ids[slug]} pins no commit" for slug, refs in tested[name].items()
                      if slug in ids and not all(map(SHA.fullmatch, refs))]
            runtime = sorted(edge["on"] for edge in project.get("needs", [])
                             if edge["kind"] == "runtime" and edge.get("required"))
            for key, names in (("members", live), ("stages", runtime)):  # the files that own these two lists
                path = folder/project.get(key, "")
                if project.get(key) and path.is_file() and sorted(json.loads(path.read_text("utf-8"))) != names:
                    stale.append(f"{project[key]} names other projects")
            status = git(folder, "status", "--porcelain")
            if status.returncode:  # no output is no proof: edits that nobody can list are not "no edits"
                stale.append("Git cannot read its status")
            state[name] = {"state": "present", "revision": head.stdout.strip(), "stale": stale,
                           "dirty": None if status.returncode else bool(status.stdout.strip())}
    # A consumer is tested against one commit of a producer. A checkout without that commit shows another producer.
    behind = [{"consumer": name, "producer": ids[slug], "pin": ref}
              for name, found in tested.items() for slug, refs in found.items() for ref in sorted(refs)
              if ids.get(slug) in tested and SHA.fullmatch(ref)
              and git(where(ids[slug]), "merge-base", "--is-ancestor", ref, "HEAD").returncode]
    return state, behind


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("check",))
    parser.add_argument("--family", default=HERE.parent, help="the folder of the sibling checkouts")
    args = parser.parse_args(argv)
    try:
        catalog = parse((HERE/"family.json").read_text(encoding="utf-8"))
        state, behind = inspect(catalog, args.family)
        gaps = behind or any(row["state"] == "absent" or row.get("stale") for row in state.values())
        out = {"projects": {name: {**row, "used_by": used_by(catalog, name)} for name, row in state.items()},
               "behind": behind, "loops": catalog.get("loops", []),
               "complete": not gaps}  # every published project is here, with no stale entry and no pair behind a pin
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        print(json.dumps({"error": f"{type(error).__name__}: {error}"}), file=sys.stderr)
        return 2
    print(json.dumps(out, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
