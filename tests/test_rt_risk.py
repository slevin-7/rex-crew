"""Review by risk, and a note when a start costs more than its role. Run: python3 -m unittest tests/test_rt_risk.py"""
import json, os, subprocess, sys, unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_rex_crew import Base, rec  # noqa: E402


class Risk(Base):
    def setUp(self):
        super().setUp()  # never the patterns of the machine the tests run on
        p = mock.patch.object(self.mod, "RISK_FILE", f"{self.tmp.name}/no-risky-paths")
        p.start(); self.addCleanup(p.stop)

    def git(self, d, *args):
        subprocess.run(["git", "-C", d, "-c", "user.email=t@t", "-c", "user.name=t", *args], check=True, capture_output=True)

    def commit(self, d, *paths):
        for p in paths:
            os.makedirs(os.path.dirname(f"{d}/{p}"), exist_ok=True)
            with open(f"{d}/{p}", "a") as f:
                f.write("x\n")
        self.git(d, "add", "--", *paths)
        self.git(d, "commit", "-q", "-m", "change")

    def worker(self, *paths, verify="true"):
        """A finished, collected worker w1 whose commit touches `paths`."""
        d = self.workdir("main")
        self.git(d, "init", "-q")
        self.git(d, "commit", "-q", "--allow-empty", "-m", "base")
        self.script("w1", rec("done"))
        code, out, err = self.cli("start", "w1", d, self.task, *(["--verify", verify] if verify else []))
        self.assertEqual(code, 0, out + err)
        self.commit(d, *paths)
        self.report(d, "w1")
        self.cli("collect", "w1")
        return d

    def by_risk(self, *extra, state="working"):
        self.script("w1-rv", rec(state))
        code, out, err = self.cli("review", "w1", "--by-risk", *extra)
        self.assertEqual(code, 0, out + err)
        return out, err

    def reviewers(self):
        return [r for r in self.ledger_runs() if r.get("review_of")]

    def argv(self):
        return json.dumps(self.fake()["blocks"][self.reviewers()[-1]["block"]])

    # -- the three tiers ------------------------------------------------------------------------
    def test_docs_and_tests_with_a_green_verify_need_no_reviewer_and_may_be_integrated(self):
        d = self.worker("README.md", "tests/test_x.py")
        out, _ = self.by_risk()
        self.assertIn("no reviewer needed: docs/tests only", out)
        self.assertIn("| README.md", out)
        self.assertEqual(self.reviewers(), [])
        tip = subprocess.run(["git", "-C", d, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        self.assertTrue(self.mod.review_passed(self.mod.Rex(None, "s1"), "w1", tip))
        self.commit(d, "src/app.py")  # a later commit is not covered
        tip = subprocess.run(["git", "-C", d, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
        self.assertFalse(self.mod.review_passed(self.mod.Rex(None, "s1"), "w1", tip))

    def test_code_gets_the_normal_reviewer(self):
        self.worker("src/app.py")
        out, _ = self.by_risk()
        self.assertIn("normal review", out)
        self.assertEqual(len(self.reviewers()), 1)
        self.assertNotIn("opus", self.argv())

    def test_a_risky_path_gets_a_stronger_model_and_no_note_about_it(self):
        self.worker("src/auth/token.py")
        out, err = self.by_risk()
        self.assertIn("strong review", out)
        self.assertIn("| src/auth/token.py", out)
        self.assertIn("opus", self.argv())
        self.assertNotIn("you forced", err)

    def test_the_users_own_model_and_agent_stay(self):
        self.worker("db/migrations/002.sql")
        self.by_risk("--", "--model", "fable")
        self.assertNotIn("opus", self.argv())

    def test_a_codex_reviewer_gets_no_claude_model(self):
        self.worker("db/migrations/002.sql")
        self.by_risk("--agent", "codex")
        self.assertNotIn("opus", self.argv())

    def test_own_patterns_add_to_the_built_in_ones(self):
        p = f"{self.tmp.name}/risky-paths"
        with open(p, "w") as f:
            f.write("# money\n(^|/)billing/\n")
        with mock.patch.object(self.mod, "RISK_FILE", p):
            self.worker("billing/README.md")
            self.assertIn("strong review", self.by_risk()[0])

    def test_a_bad_pattern_refuses(self):
        p = f"{self.tmp.name}/risky-paths"
        with open(p, "w") as f:
            f.write("(\n")
        self.worker("README.md")
        with mock.patch.object(self.mod, "RISK_FILE", p):
            code, out, err = self.cli("review", "w1", "--by-risk")
        self.assertEqual(code, 6, out + err)
        self.assertEqual(self.reviewers(), [])

    def test_a_list_too_long_to_check_is_strong(self):
        self.worker("src/app.py")
        with mock.patch.object(self.mod, "DIFF_MAX", 3):
            self.assertIn("strong review, the changed-file list is unreadable or too long", self.by_risk()[0])
        self.assertIn("opus", self.argv())

    def test_fix_keeps_the_risk_tier_for_the_next_review(self):
        d = self.worker("src/auth.py")
        self.by_risk(state="done")
        self.report(d, "w1-rv", "STATUS: done\nCHANGED: BLOCKING x\nVERDICT: fail\n")
        self.cli("collect", "w1-rv", "--timeout", "3")
        self.script("w1-fix", rec("working"))
        code, out, err = self.cli("fix", "w1")
        self.assertEqual(code, 0, out + err)
        self.assertIn("review w1 --role reviewer --by-risk", out)

    # -- never skip when in doubt ----------------------------------------------------------------
    def assert_reviewed(self, *extra):
        self.assertNotIn("no reviewer needed", self.by_risk(*extra)[0])
        self.assertEqual(len(self.reviewers()), 1)

    def test_no_verify_is_no_skip(self):
        self.worker("README.md", verify=None)
        self.assert_reviewed()

    def test_a_failed_verify_is_no_skip(self):
        self.worker("README.md", verify="false")
        self.assert_reviewed()

    def test_an_uncommitted_file_is_no_skip(self):
        d = self.worker("README.md")
        open(f"{d}/new.py", "w").close()
        self.assert_reviewed()

    def test_a_commit_after_the_verify_is_no_skip(self):
        d = self.worker("README.md")
        self.commit(d, "NOTES.md")
        self.assert_reviewed()

    def test_an_own_base_is_no_skip(self):
        self.worker("README.md")
        self.assert_reviewed("--base", "HEAD~1")

    def test_instruction_files_and_deleted_tests_are_not_docs(self):
        for p in ("skills/x/SKILL.md", "CLAUDE.md", "roles/reviewer.md", "requirements.txt", "tests/run.sh", "tests/conftest.py"):
            self.assertFalse(self.mod.safe_change("M", p), p)
        self.assertFalse(self.mod.safe_change("D", "tests/test_x.py"))
        for p in ("docs/a.md", "src/x.test.ts", "pkg/x_test.go", "CHANGELOG.md"):
            self.assertTrue(self.mod.safe_change("M", p), p)

    # -- a start that costs more than its role -----------------------------------------------------
    def start(self, *extra):
        self.script("w1", rec("working"))
        code, out, err = self.cli("start", "w1", self.workdir("w1"), self.task, *extra)
        self.assertEqual(code, 0, out + err)
        return err

    def test_a_dearer_model_and_effort_are_named(self):
        err = self.start("--role", "builder", "--effort", "high", "--why", "hard bug", "--", "--model", "claude-opus-5-6")
        self.assertIn("role builder: sonnet/medium, you forced claude-opus-5-6/high", err)
        out = self.cli("runs")[1]
        self.assertIn("forced claude-opus-5-6/high (why: hard bug)", out)

    def test_a_dearer_subagent_model_and_effort_after_the_dashes(self):
        err = self.start("--role", "builder", "--subagent-model", "opus", "--", "--effort=max")
        self.assertIn("role builder: haiku subagents/medium, you forced opus subagents/max", err)

    def test_the_same_or_cheaper_says_nothing(self):
        err = self.start("--role", "builder", "--effort", "low", "--", "--model", "haiku")
        self.assertNotIn("you forced", err)
        self.assertNotIn("forced", self.cli("runs")[1])

    def test_another_agents_model_is_not_compared(self):
        err = self.start("--role", "builder", "--agent", "codex", "--", "--model", "gpt-9-opus")
        self.assertNotIn("you forced", err)


if __name__ == "__main__":
    unittest.main()
