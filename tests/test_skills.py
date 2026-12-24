"""The two skills that deny tools, and the README, name the tools that the headers deny."""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
DENIED = ["Edit", "Write", "NotebookEdit", "Agent", "WebSearch", "WebFetch"]
SKILLS = (ROOT/"skills/kurama/SKILL.md", ROOT/".claude/skills/add-skill/SKILL.md")


class Skills(unittest.TestCase):
    def test_the_denied_tools_are_named_as_the_headers_deny_them(self):
        for path in SKILLS:
            with self.subTest(header=path.parent.name):
                header = path.read_text(encoding="utf-8").split("\n---\n")[0]
                self.assertIn("disable-model-invocation: true", header.splitlines())
                self.assertEqual(re.findall(r"^disallowed-tools: (.*)$", header, re.M), [" ".join(DENIED)])
        # One sentence in each of the three texts says what Claude Code denies, and it names these six tools.
        for path in (*SKILLS, ROOT/"README.md"):
            with self.subTest(text=path.parent.name+"/"+path.name):
                said = re.findall(r"Claude Code denies ([^.]*)\.", path.read_text(encoding="utf-8"))
                self.assertEqual([re.findall(r"`(\w+)`", sentence) for sentence in said], [DENIED])
