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


def checkout(step):
    """The inputs of a checkout step in block form or in braces on one line, or None when they stand somewhere else."""
    keys = [i for i, (column, _) in enumerate(step) if column == step[0][0]]
    at = next((i for i in keys if pair(step[i][1])[0] == "with"), None)
    if at is None:
        return None if any(pair(step[i][1])[0] == "<<" for i in keys) else {}
    value = pair(step[at][1])[1]
    if value.startswith("{") and value.endswith("}"):
        inputs = dict(pair(key+":"+text) for key, text in
                      re.findall(r"""([\w'"<-]+)\s*:\s*("[^"]*"|'[^']*'|[^,}]*)""", value))
    elif value:
        return None
    else:
        below = step[at+1:next((i for i in keys if i > at), len(step))]
        inputs = dict(pair(body) for column, body in below if column == below[0][0])
    return None if "<<" in inputs else {key.lower(): value for key, value in inputs.items()}


def pins(folder):
    """The repositories that the CI of a checkout tests against, with each `ref` that it gives for them.

    This is no YAML parser. It reads the inputs of the checkout steps in the two usual forms. The second result names
    every place that can hide a repository or a pin from it."""
    found, unread = {}, []
    for path in sorted((folder/".github/workflows").glob("*.y*ml")):
        lines, read = rows(path.read_text(encoding="utf-8")), set()
        for start, (dash, body) in enumerate(lines):
            if body != "-":
                continue
            end = next((i for i in range(start+1, len(lines)) if lines[i][0] <= dash), len(lines))
            step = lines[start+1:end]
            uses = [i for i, (column, body) in enumerate(step) if column == step[0][0] and pair(body)[0] == "uses"]
            if not uses or not pair(step[uses[0]][1])[1].lower().startswith("actions/checkout@"):
                continue
            read.add(start+1+uses[0])
            inputs = checkout(step)
            repository = (inputs or {}).get("repository")
            if inputs is None or repository is not None and not re.fullmatch(r"[\w.-]+/[\w.-]+", repository):
                unread.append(f"{path.name}: a checkout with an unread "+("`with`" if inputs is None else "`repository`"))
            elif repository:  # without one, a step checks out its own repository
                found.setdefault(repository, set()).add(inputs.get("ref", ""))
        for i, (_, body) in enumerate(lines):
            call = re.search(r"""(?:^|[{,]\s*)["']?uses["']?\s*:\s*["']?([^\s"',}]+)""", body)
            if not call or i in read:
                continue
            if call[1].lower().startswith("actions/checkout@"):
                unread.append(f"{path.name}: a checkout step in an unread form")
            elif "/.github/workflows/" in call[1] and not (call[1].startswith("./") and (folder/call[1]).is_file()):
                unread.append(f"{path.name}: the workflow {call[1]} is not in this checkout")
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
        if name not in live:
            state[name] = {"state": "planned"}
        elif not (folder/".git").exists() or git(folder, "rev-parse", "HEAD").returncode:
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
            state[name] = {"state": "present", "revision": git(folder, "rev-parse", "HEAD").stdout.strip(),
                           "dirty": bool(git(folder, "status", "--porcelain").stdout.strip()), "stale": stale}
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
