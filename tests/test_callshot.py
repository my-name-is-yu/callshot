"""記録係が順序と上限を守らせることの試験。標準ライブラリだけで動く。"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

SCRIPT = os.path.join(os.path.dirname(__file__), "..", "skills", "callshot", "scripts", "callshot.py")
CALL = ["call", "--branch", "root", "--type", "ladder", "--hypothesis", "h", "--if-true", "a",
        "--if-false", "b", "--check", "c", "--stop", "s", "--next-true", "x", "--next-false", "y"]


class CallshotTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = os.path.join(self.tmp.name, "callshot")
        self.run_ok("init", "--question", "q", "--done", "d", "--fallback", "f")

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *args):
        return subprocess.run([sys.executable, SCRIPT, "--dir", self.dir, *args],
                              capture_output=True, text=True)

    def run_ok(self, *args):
        result = self.run_cli(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def run_refused(self, *args):
        result = self.run_cli(*args)
        self.assertNotEqual(result.returncode, 0, result.stdout)
        return result.stderr

    def events(self):
        with open(os.path.join(self.dir, "events.jsonl"), encoding="utf-8") as handle:
            return [json.loads(line) for line in handle]

    def test_result_needs_prediction(self):
        self.run_refused("shot", "1", "--result", "r", "--tag", "confirmed", "--level", "none")

    def test_result_is_written_once(self):
        self.run_ok(*CALL)
        self.run_ok("shot", "1", "--result", "r", "--tag", "confirmed", "--level", "none")
        self.run_refused("shot", "1", "--result", "r2", "--tag", "refuted", "--level", "none")

    def test_prediction_precedes_result_in_log(self):
        self.run_ok(*CALL)
        self.run_ok("shot", "1", "--result", "r", "--tag", "open", "--level", "none")
        kinds = [event["kind"] for event in self.events()]
        self.assertLess(kinds.index("call"), kinds.index("shot"))

    def test_claim_needs_level(self):
        self.run_ok(*CALL)
        self.run_refused("shot", "1", "--result", "r", "--tag", "confirmed", "--level", "none",
                         "--claim", "z")

    def test_cutoff_needs_scope_and_makes_no_claim(self):
        self.run_ok(*CALL)
        self.run_refused("shot", "1", "--result", "r", "--tag", "cutoff", "--level", "none")
        self.run_refused("shot", "1", "--result", "r", "--tag", "cutoff", "--level", "C",
                         "--claim", "z", "--surprise", "half")
        self.run_ok("shot", "1", "--result", "r", "--tag", "cutoff", "--level", "none",
                    "--surprise", "half")

    def test_withdrawn_move_takes_no_result(self):
        self.run_ok(*CALL)
        self.run_ok("withdraw", "1", "--why", "w")
        self.run_refused("shot", "1", "--result", "r", "--tag", "open", "--level", "none")

    def test_branch_limit(self):
        for name in ("a", "b", "c"):
            self.run_ok("branch", "add", name, "--question", "q")
        self.run_refused("branch", "add", "d", "--question", "q")
        self.run_ok("branch", "add", "d", "--question", "q", "--over-limit", "reason")
        self.run_ok("branch", "set", "a", "--state", "parked", "--why", "w")

    def test_closed_branch_takes_no_move(self):
        self.run_ok("branch", "add", "a", "--question", "q")
        self.run_ok("branch", "set", "a", "--state", "theorem", "--why", "w")
        call = list(CALL)
        call[call.index("root")] = "a"
        self.run_refused(*call)

    def test_render_and_status(self):
        self.run_ok(*CALL, "--p", "70")
        self.run_ok("shot", "1", "--result", "r", "--tag", "confirmed", "--level", "C",
                    "--claim", "the claim", "--evidence", "file.py", "--spawn", "next question")
        self.run_ok("quick", "--branch", "root", "--expect", "e", "--result", "r", "--miss")
        self.assertIn("Brier", self.run_ok("status"))
        self.run_ok("render")
        with open(os.path.join(self.dir, "CLAIMS.md"), encoding="utf-8") as handle:
            self.assertIn("| C | the claim | #1 | `file.py` |", handle.read())
        with open(os.path.join(self.dir, "TREE.md"), encoding="utf-8") as handle:
            self.assertIn("next question", handle.read())


if __name__ == "__main__":
    unittest.main()
