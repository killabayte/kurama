"""The checks behind /add-skill: the catalog rules, the examples and the catalog against local checkouts."""
import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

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
            "steps:\n  - uses: actions/checkout@v4\n    with:\n      ref: '"
            + git("b", "rev-parse", "HEAD")+"'\n      repository: o/b\n")
        git("a", "add", "-A")
        git("a", "commit", "-qm", "pin")
        catalog=family.parse(json.dumps(SMALL))
        before=sorted((path, path.stat().st_mtime_ns) for path in root.rglob("*"))
        state, behind=family.inspect(catalog, root, root/"a")
        self.assertEqual([state["a"]["stale"], state["a"]["dirty"], behind], [[], False, []])
        self.assertEqual(state["b"]["revision"], git("b", "rev-parse", "HEAD"))
        self.assertEqual(before, sorted((path, path.stat().st_mtime_ns) for path in root.rglob("*")))  # no write
        git("b", "reset", "-q", "--hard", old)  # the producer is older than the commit that its consumer tests
        self.assertEqual([row["producer"] for row in family.inspect(catalog, root, root/"a")[1]], ["b"])
        catalog["projects"]["a"].update(ci=[], contracts=["docs/integration.md"])  # the catalog is stale
        self.assertEqual(family.inspect(catalog, root, root/"a")[0]["a"]["stale"],
                         ["no file docs/integration.md", "its CI tests against b"])
        (root/"b/.git").rename(root/"gone")
        self.assertEqual(family.inspect(catalog, root, root/"a")[0]["b"], {"state": "absent"})
