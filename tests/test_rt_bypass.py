"""Workers never run with permissions bypassed, and the example policy keeps secrets and skipped checks for a person.
Run: python3 -m unittest tests/test_rt_bypass.py"""
import json, os, sys, unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_rex_crew import rec
from test_rt_fanout import GitBase

EXAMPLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "policy.example.json")
BYPASS = (["--dangerously-skip-permissions"], ["--allow-dangerously-skip-permissions"],
          ["--permission-mode", "bypassPermissions"], ["--permission-mode=bypassPermissions"],
          ["--settings", '{"permissions":{"defaultMode":"bypassPermissions"}}'])


class TestBypass(GitBase):
    def test_start_refuses_before_anything_happens(self):
        d = self.workdir()
        self.script("w1", rec("working"))
        for args in BYPASS:
            code, out, err = self.cli("start", "w1", d, self.task, "--", *args)
            self.assertEqual(code, 6, f"{args}: {out}{err}")
            self.assertIn("acceptEdits", err)
            self.assertEqual(self.fake()["blocks"], {})

    def test_a_plan_with_it_is_refused_whole(self):
        repo, path = self.repo(), f"{self.tmp.name}/plan.json"
        for where in ("plan", "worker"):
            plan = {"repo": repo, "workers": [{"name": "a", "task": "x"}, {"name": "b", "task": "x"}]}
            (plan if where == "plan" else plan["workers"][1])["agent_args"] = ["--dangerously-skip-permissions"]
            with open(path, "w") as f:
                json.dump(plan, f)
            code, out, err = self.cli("fanout", path)
            self.assertEqual(code, 6, out + err)
            self.assertEqual(self.fake()["blocks"], {})

    def test_other_modes_and_settings_still_start(self):
        for i, args in enumerate((["--permission-mode", "acceptEdits"], ["--settings", '{"permissions":{"defaultMode":"plan"}}'], ["--settings", "[]"])):
            self.script(f"w{i}", rec("working"))
            code, out, err = self.cli("start", f"w{i}", self.workdir(f"d{i}"), self.task, "--", *args)
            self.assertEqual(code, 0, f"{args}: {out}{err}")


class TestExamplePolicy(GitBase):
    def test_secrets_and_skipped_checks_come_to_a_person(self):
        ap, nv = self.mod.load_policy(EXAMPLE)
        for c in ("cat ~/.codex/auth.json", "cat ~/.npmrc", "cat ~/.kube/config", "cat ~/.docker/config.json", "git show HEAD:.env",
                  "cat '.env'", "git commit --no-verify -m x", "git commit -n -m x", "git commit -anm x", "go test -exec sh ./...",
                  "go build -toolexec=x ./..."):
            self.assertFalse(self.mod.routine("Bash: " + c, ap, nv), c)

    def test_routine_commands_still_pass(self):
        ap, nv = self.mod.load_policy(EXAMPLE)
        for c in ("git commit -m 'fix: retry'", "git commit -am new", "git add -A", "git show HEAD:src/env.ts", "go test ./...",
                  "go test -run TestExec ./...", "cat docker/Dockerfile", "grep -n auth src/codex.py"):
            self.assertTrue(self.mod.routine("Bash: " + c, ap, nv), c)


if __name__ == "__main__":
    unittest.main()
