#!/usr/bin/env python3
"""Self-test of check_config_gate.py with small XML files (python3 -m unittest)."""
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import check_config_gate  # noqa: E402

HEAD = '<?xml version="1.0"?><CLISH_MODULE xmlns="http://clish.sourceforge.net/XMLSchema"><VIEW name="enable-view">'
TAIL = "</VIEW></CLISH_MODULE>"


def module(*commands):
    body = "".join(f'<COMMAND name="{n}" access="netadmin"><ACTION>{a}</ACTION></COMMAND>' for n, a in commands)
    return HEAD + body + TAIL


class CheckConfigGate(unittest.TestCase):
    def run_on(self, xml):
        with tempfile.TemporaryDirectory() as d:
            pathlib.Path(d, "a.xml").write_text(xml, encoding="utf-8")
            return check_config_gate.check(d)

    def test_gated_command_passes(self):
        checked, problems = self.run_on(module(("configure", "tertoos-cli gate netadmin &amp;&amp; tertoos-cli candidate begin")))
        self.assertEqual((checked, problems), (1, []))

    def test_missing_gate_fails(self):
        checked, problems = self.run_on(module(("configure exclusive", "tertoos-cli candidate begin --exclusive")))
        self.assertEqual(checked, 1)
        self.assertEqual(len(problems), 1)
        self.assertIn("configure exclusive", problems[0])

    def test_gate_after_begin_does_not_count(self):
        _, problems = self.run_on(module(("configure", "tertoos-cli candidate begin; tertoos-cli gate netadmin &amp;&amp; true")))
        self.assertEqual(len(problems), 1)

    def test_other_gate_does_not_count(self):
        _, problems = self.run_on(module(("configure", "tertoos-cli gate netoperator &amp;&amp; tertoos-cli candidate begin")))
        self.assertEqual(len(problems), 1)

    def test_commands_without_begin_are_ignored(self):
        checked, problems = self.run_on(module(("show version", "tertoos-cli show version")))
        self.assertEqual((checked, problems), (0, []))

    def test_real_tree_is_gated(self):
        tree = pathlib.Path(__file__).resolve().parent.parent
        checked, problems = check_config_gate.check(tree)
        self.assertGreaterEqual(checked, 3)
        self.assertEqual(problems, [])


if __name__ == "__main__":
    unittest.main()
