"""The checks behind /add-skill: the catalog rules, the examples and the catalog against local checkouts."""
import contextlib
import copy
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import tempfile
from textwrap import indent
import unittest
from unittest.mock import patch

SKILL=Path(__file__).resolve().parents[1]/".claude/skills/add-skill"
spec=importlib.util.spec_from_file_location("family", SKILL/"scripts/family.py")
family=importlib.util.module_from_spec(spec)
spec.loader.exec_module(family)

SMALL={"schema": "kurama.family.v1", "home": "a", "projects": {
    "a": {"status": "published", "repository": "o/a", "entry": "SKILL.md", "ci": ["b"],
          "needs": [{"on": "b", "kind": "runtime", "required": True}]},
    "b": {"status": "published", "repository": "o/b", "entry": "SKILL.md"}}}


class Family(unittest.TestCase):
    def test_catalog_and_cases(self):
        catalog=family.parse((family.HERE/"family.json").read_text(encoding="utf-8"))
        needs=lambda name: {row["id"]: row["required"] for row in family.used_by(catalog, name) if "required" in row}
        self.assertEqual(needs("omokage"), {"kurama": False})  # an optional integration
        self.assertEqual(needs("shogun"), {"shinobi": True, "niten": True, "kagami": True, "kurama": True})
        cases=json.loads((SKILL/"references/cases.json").read_text(encoding="utf-8"))
        self.assertEqual(sorted(case["decision"] for case in cases), ["COMPOSE", "CREATE", "EXTEND", "REJECT", "REUSE"])
        for case in cases:  # an example names only what the catalog has
            for name, _, key in (ref.partition(".") for ref in case["cites"]):
                project=catalog["projects"][name]
                self.assertIn(key, {**project["capabilities"], **project["exclusions"]})

    def test_catalog_rules(self):
        def broken(change, text=None):
            catalog=copy.deepcopy(SMALL)
            change(catalog)
            self.assertRaises(family.Invalid, family.parse, text or json.dumps(catalog))
        broken(lambda c: None, json.dumps(SMALL).replace('"b": {', '"a": {'))  # a duplicate ID
        broken(lambda c: c["projects"]["a"]["needs"][0].update(on="c"))  # an unresolved required reference
        broken(lambda c: c["projects"]["a"]["needs"][0].update(on="c", required=False))  # and an optional one
        broken(lambda c: c["projects"]["b"].update(status="planned"))  # a required project that is only planned
        broken(lambda c: c["projects"]["b"].update(needs=[{"on": "a", "kind": "data", "required": True}]))  # a cycle
        broken(lambda c: c.update(loops=[{"route": ["b", "a"]}]))  # a loop with no bound
        broken(lambda c: c["projects"]["b"].update(entry="../SKILL.md"))
        loop=copy.deepcopy(SMALL)  # a repair route with a bound, and an optional need for a planned project
        loop["loops"]=[{"route": ["b", "a"], "bound": "--max-repairs"}]
        loop["projects"]["c"]={"status": "planned"}
        loop["projects"]["b"]["needs"]=[{"on": "c", "kind": "data", "required": False}]
        family.parse(json.dumps(loop))

    def test_checkouts(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name).resolve()
        def git(name, *args):
            return subprocess.run(["git", "-C", root/name, "-c", "user.name=Local", "-c", "user.email=test@example.org",
                                   *args], check=True, capture_output=True, text=True).stdout.strip()
        for name in "ab":
            (root/name).mkdir()
            git(name, "init", "-q")
            (root/name/"SKILL.md").write_text(name)
            git(name, "add", "-A")
            git(name, "commit", "-qm", "one")
        old=git("b", "rev-parse", "HEAD")
        git("b", "commit", "-q", "--allow-empty", "-m", "two")
        (root/"a/.github/workflows").mkdir(parents=True)
        (root/"a/.github/workflows/ci.yml").write_text(
            "jobs:\n  test:\n    steps:\n    - uses: actions/checkout@v4\n      with:\n        ref: '"
            + git("b", "rev-parse", "HEAD")+"'\n        repository: o/b\n")
        git("a", "add", "-A")
        git("a", "commit", "-qm", "pin")
        catalog=family.parse(json.dumps(SMALL))
        before=sorted((path, path.stat().st_mtime_ns) for path in root.rglob("*"))
        state, behind=family.inspect(catalog, root, root/"a")
        self.assertEqual([state["a"]["stale"], state["a"]["dirty"], behind], [[], False, []])
        self.assertEqual(state["b"]["revision"], git("b", "rev-parse", "HEAD"))
        self.assertEqual(before, sorted((path, path.stat().st_mtime_ns) for path in root.rglob("*")))  # no write
        # Git names the commit of a checkout and cannot read its status. An edit that nobody can list is not "no
        # edit": the checkout is neither clean nor part of a complete answer.
        def check():
            out=io.StringIO()
            with patch.object(family, "HERE", root/"a"), contextlib.redirect_stdout(out), \
                    patch.object(family, "inspect", lambda c, f, real=family.inspect: real(c, f, root/"a")):
                self.assertEqual(family.main(["check", "--family", str(root)]), 0)
            return json.loads(out.getvalue())
        (root/"a/family.json").write_text(json.dumps(SMALL))
        self.assertEqual([check()["complete"], check()["projects"]["b"]["dirty"]], [True, False])
        (root/"b/SKILL.md").write_text("edited")
        index=root/"b/.git/index"
        saved=index.read_bytes()
        index.write_bytes(b"no index")
        row=check()
        self.assertEqual([row["complete"], row["projects"]["b"]["state"], row["projects"]["b"]["dirty"],
                          row["projects"]["b"]["stale"], row["projects"]["b"]["revision"]],
                         [False, "present", None, ["Git cannot read its status"], git("b", "rev-parse", "HEAD")])
        index.write_bytes(saved)
        self.assertEqual([check()["complete"], check()["projects"]["b"]["dirty"]], [True, True])
        git("b", "checkout", "-q", "SKILL.md")
        (root/"a/family.json").unlink()
        git("b", "reset", "-q", "--hard", old)  # the producer is older than the commit that its consumer tests
        self.assertEqual([row["producer"] for row in family.inspect(catalog, root, root/"a")[1]], ["b"])
        catalog["projects"]["a"].update(ci=[], contracts=["docs/integration.md"])  # the catalog is stale
        self.assertEqual(family.inspect(catalog, root, root/"a")[0]["a"]["stale"],
                         ["no file docs/integration.md", "its CI tests against b"])
        (root/"b/.git").rename(root/"gone")
        self.assertEqual(family.inspect(catalog, root, root/"a")[0]["b"], {"state": "absent"})

    def test_pins(self):
        """Workflow reader cases. The producer's HEAD includes OLD but does not descend from NEW."""
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name).resolve()
        def git(name, *args):
            return subprocess.run(["git", "-C", root/name, "-c", "user.name=Local", "-c", "user.email=test@example.org",
                                   *args], check=True, capture_output=True, text=True).stdout.strip()
        for name in "ab":
            (root/name/".github/workflows").mkdir(parents=True)
            git(name, "init", "-q")
            (root/name/"SKILL.md").write_text(name)
            git(name, "add", "-A")
            git(name, "commit", "-qm", "one")
        old=git("b", "rev-parse", "HEAD")
        git("b", "commit", "-q", "--allow-empty", "-m", "two")
        new=git("b", "rev-parse", "HEAD")
        git("b", "reset", "-q", "--hard", old)
        use="  - uses: actions/checkout@v4\n"
        block=lambda ref: use+f"    with:\n      repository: o/b\n      ref: {ref}\n"
        flow=lambda ref: use+f"    with: {{repository: o/b, ref: {ref}}}\n"
        note=lambda slug: f"  - name: note\n    run: echo ok\n    env:\n      repository: {slug}\n      ref: main\n"
        loose, value="a CI checkout of b pins no commit", "ci.yml: an unread `uses` value"
        for title, steps, ci, stale, behind in (
                ("block", block("OLD"), ["b"], [], []),
                ("flow, quoted and reversed", use+"    with: {'ref': 'OLD', path: x, \"repository\": \"o/b\"}\n", ["b"], [], []),
                ("block, not reachable", block("NEW"), ["b"], [], ["NEW"]),
                ("flow, not reachable", flow("NEW"), ["b"], [], ["NEW"]),
                ("flow, and the catalog has the same hole", flow("NEW"), [], ["its CI tests against b"], ["NEW"]),
                ("block and flow", block("OLD")+flow("NEW"), ["b"], [], ["NEW"]),
                ("capital letters, which GitHub accepts", use+"    with: {Repository: o/b, Ref: NEW}\n", ["b"], [], ["NEW"]),
                ("another key of the step", block("NEW")+"    env:\n      ref: OLD\n", ["b"], [], ["NEW"]),
                ("no checkout", note("o/b"), [], [], []),
                ("a checkout and notes", block("OLD")+note("o/b")+note("o/z"), ["b"], [], []),
                ("text of a script", "  - run: |\n      cat <<X\n      - uses: actions/checkout@v4\n        with: *x\n", [], [], []),
                ("its own repository", use+"    with:\n      ref: ${{ github.sha }}\n", [], [], []),
                ("no ref", use+"    with: {repository: o/b}\n", ["b"], [loose], []),
                ("short ref", block("abc12"), ["b"], [loose], []),
                ("branch", flow("main"), ["b"], [loose], []),
                ("dynamic ref", block("${{ inputs.ref }}"), ["b"], [loose], []),
                ("dynamic repository", use+"    with:\n      repository: ${{ matrix.slug }}\n", [],
                 ["ci.yml: a checkout with an unread `repository`"], []),
                ("alias", use+"    with: *pin\n", [], ["ci.yml: a checkout with an unread `with`"], []),
                ("merge key", use+"    with:\n      <<: *pin\n", [], ["ci.yml: a checkout with an unread `with`"], []),
                ("step in braces",
                 r'  - {uses: actions/checkout@v4, name: "Say \"hello\", uses: o/z@v1", with: {repository: o/b, ref: NEW}}' "\n",
                 [], ["ci.yml: a step in an unread form"], []),
                ("unrelated inputs in braces",
                 "  - {uses: o/z@v1, with: {repository: o/b, uses: actions/checkout@v4}}\n"
                 "  - {run: echo ok, env: {uses: actions/checkout@v4}}\n",
                 [], [], []),
                ("folded name of the action", block("OLD")+block("NEW").replace("actions", ">-\n      actions"), ["b"], [value], []),
                ("name of the action on the next line", block("OLD")+block("NEW").replace("actions", "\n      actions"),
                 ["b"], [value], []),
                ("alias for the action", block("OLD")+block("NEW").replace("actions/checkout@v4", "*co"), ["b"], [value], []),
                ("alias for a step", block("OLD")+"  - *co\n", ["b"], ["ci.yml: a step in an unread form"], []),
                ("`uses` in the environment", "  - run: echo ok\n    env:\n      uses: actions/checkout@v4\n", [], [], []),
                ("`uses` as an input", "  - uses: o/z@v1\n    with:\n      uses: actions/checkout@v4\n", [], [], [])):
            with self.subTest(title):
                (root/"a/.github/workflows/ci.yml").write_text(
                    "jobs:\n  test:\n    runs-on: ubuntu-latest\n    steps:\n"
                    + indent(steps.replace("OLD", old).replace("NEW", new), "    "))
                catalog=copy.deepcopy(SMALL)
                catalog["projects"]["a"]["ci"]=ci
                state, found=family.inspect(catalog, root, root/"a")
                self.assertEqual(state["a"]["stale"], stale)
                self.assertEqual([row["pin"] for row in found], [new for _ in behind])
        catalog["projects"]["a"]["ci"]=[]
        far="o/z/.github/workflows/test.yml@v1"
        for job, stale in (("\n    uses: ./.github/workflows/ci.yml", []),
                           (f"\n    uses: {far}", [f"ci.yml: the workflow {far} is not in this checkout"]),
                           ("\n    uses: *far", [value]),
                           (f" {{uses: {far}}}", ["ci.yml: `test` in an unread form"]),
                           ("\n    steps: *steps", ["ci.yml: `steps` in an unread form"]),
                           ("\n    steps: [{uses: actions/checkout@v4}]", ["ci.yml: `steps` in an unread form"]),
                           ("\n    strategy:\n      matrix:\n        include:\n          - uses: actions/checkout@v4", [])):
            with self.subTest(job):
                (root/"a/.github/workflows/ci.yml").write_text(f"jobs:\n  test:{job}\n")
                self.assertEqual(family.inspect(catalog, root, root/"a")[0]["a"]["stale"], stale)
