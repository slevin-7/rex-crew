"""0.5.0: effort, plan first, prompt cache lifetime, a failed verify sent back, LEARNED, the worker cap, reports for
the workers that come after, and run --review. Run: python3 -m unittest tests/test_rt_v05.py"""
import json, os, sys, unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_rt_codex as rc  # noqa: E402  (module import: its test classes must not run twice)
from test_rex_crew import Base, rec  # noqa: E402
from test_rt_ideas import GIT  # noqa: E402
from test_rt_fanout import GitBase, git  # noqa: E402
import test_rt_ideas as ti  # noqa: E402


class Waves(GitBase):  # the plan helper only: subclassing ti.Waves would run its tests twice
    plan = ti.Waves.plan


class StartLine(rc.Codex):
    def go(self, *extra):
        self.script("w1")
        return self.cli("start", "w1", self.workdir("w1"), self.task, *extra)

    def task_text(self):
        with open(f"{self.workdir('w1')}/.rex-crew/task-w1.md") as f:
            return f.read()

    def test_effort_reaches_claude_and_codex(self):
        self.assertEqual(self.go("--effort", "high")[0], 0)
        self.assertIn("--effort high", self.prog("w1"))
        self.setUp()
        self.assertEqual(self.go("--agent", "codex", "--effort", "max")[0], 0)
        self.assertIn("model_reasoning_effort=\"xhigh\"", self.prog("w1"))  # Codex knows no max

    def test_the_role_gives_its_effort_and_the_command_line_wins(self):
        self.assertEqual(self.go("--role", "explorer")[0], 0)
        self.assertIn("--effort low", self.prog("w1"))
        self.setUp()
        self.assertEqual(self.go("--role", "explorer", "--effort", "medium")[0], 0)
        self.assertIn("--effort medium", self.prog("w1"))
        self.assertNotIn("--effort low", self.prog("w1"))

    def test_without_effort_nothing_is_added(self):
        self.go()
        self.assertNotIn("effort", self.prog("w1"))

    def test_plan_first(self):
        self.assertEqual(self.go("--plan-first")[0], 0)
        self.assertIn("--permission-mode plan", self.prog("w1"))
        self.assertIn("## Plan first", self.task_text())
        self.setUp()
        code, _, err = self.go("--agent", "codex", "--codex-exec", "--plan-first")
        self.assertEqual(code, 6, err)

    def test_cache_ttl_covers_the_worker_and_its_subagents(self):
        self.assertEqual(self.go("--cache-ttl", "1h")[0], 0)
        line = self.prog("w1")
        self.assertIn('"CLAUDE_CODE_PROMPT_CACHE_TTL":"1h"', line)
        self.assertIn('"CLAUDE_CODE_SUBAGENT_PROMPT_CACHE_TTL":"1h"', line)
        self.setUp()
        code, _, err = self.go("--agent", "codex", "--cache-ttl", "1h")
        self.assertEqual(code, 6, err)

    def test_the_report_protocol_asks_for_lessons(self):
        self.go()
        self.assertIn("LEARNED:", self.task_text())


PLAN_SCREEN = ("Plan\n1. create hello.txt\n2. check it\n3. write the report\n"
               "Would you like to proceed?\n❯ 1. Yes, and use auto mode\n  2. Yes, manually approve edits\n  3. Tell Claude what to change\n")


class Plan(rc.Codex):
    def blocked_on_plan(self):
        self.script("w1", *[rec("blocked", "permission", "plan")] * 6)
        self.cli("start", "w1", self.workdir("w1"), self.task, "--plan-first")
        self.set_output("w1", PLAN_SCREEN)
        return self.block_of("w1")

    def test_the_plan_comes_back_with_the_dialogs_options_not_the_plans_steps(self):
        b = self.blocked_on_plan()
        pol = os.path.join(self.tmp.name, "p.json")
        with open(pol, "w") as f:
            json.dump({"approve": [".*"]}, f)  # even a policy that approves everything leaves the plan to you
        code, out, err = self.cli("collect", "--policy", pol, "--timeout", "0")
        self.assertEqual(code, 2, out + err)
        self.assertIn("needs you (plan)", out)
        self.assertRegex(out, rf"answer {b} 2 +\(Yes, manually approve edits\)")
        self.assertNotIn("create hello.txt)", out.split("needs you")[1].split("choose 1")[1])
        self.assertEqual(self.keys(), [])

    def test_answer_picks_a_plan_option(self):
        b = self.blocked_on_plan()
        code, out, err = self.cli("answer", b, "2")
        self.assertEqual(code, 0, out + err)
        self.assertEqual(self.keys()[0], ("text", "2"))
        code, out, err = self.cli("answer", b, "7")
        self.assertEqual(code, 6, out + err)

    def test_options_are_the_last_list_on_screen(self):
        self.assertEqual(self.mod.options_on(PLAN_SCREEN)[1], ("2", "Yes, manually approve edits"))


class VerifyAgain(Base):
    def test_a_failed_verify_goes_back_to_the_worker_once_then_counts(self):
        d = self.workdir()
        self.script("w1", rec("working"), rec("done"))
        self.assertEqual(self.cli("start", "w1", d, self.task, "--verify", "echo broken; exit 3", "--verify-rounds", "1")[0], 0)
        self.report(d, "w1")
        code, out, err = self.cli("collect", "--timeout", "60")
        sent = [s["value"] for s in self.sent()]
        self.assertTrue(any(v.startswith("\x1b[200~The check `echo broken; exit 3` failed with exit 3 (round 1 of 1)") and "broken" in v
                            for v in sent), sent)
        self.assertIn("verify failed (exit 3); its output went back to the worker", err)
        self.assertEqual(code, 1, out + err)  # the second failure is not sent again: unclean
        self.assertIn("verify failed (exit 3)", out)
        self.assertEqual(self.ledger_runs()[-1]["verify_round"], 1)

    def test_rounds_zero_sends_nothing(self):
        d = self.workdir()
        self.script("w1", rec("working"), rec("done"))
        self.cli("start", "w1", d, self.task, "--verify", "exit 3", "--verify-rounds", "0")
        self.report(d, "w1")
        code, out, err = self.cli("collect", "--timeout", "60")
        self.assertEqual(code, 1, out + err)
        self.assertEqual(self.sent(), [])


class Learned(Base):
    def test_brief_shows_a_lesson_only_when_there_is_one(self):
        br = self.mod.brief_report
        self.assertIn("LEARNED: run the db tests in both time zones",
                      br("STATUS: done\nCHANGED: x\nOPEN: none\nLEARNED: run the db tests in both time zones\n"))
        self.assertNotIn("LEARNED", br("STATUS: done\nCHANGED: x\nOPEN: none\nLEARNED: none\n"))
        self.assertNotIn("LEARNED", br("STATUS: done\nCHANGED: x\nOPEN: none\n"))


class Fanout(Waves):
    def test_too_many_workers_at_once_are_refused(self):
        _, path = self.plan([{"name": n, "task": "t"} for n in "abc"])
        code, out, err = self.cli("fanout", path, "--max-workers", "2")
        self.assertEqual(code, 6, out + err)
        self.assertIn("more than --max-workers 2", err)
        self.assertFalse(os.path.exists(self.ledger))

    def test_a_worker_after_another_gets_its_report(self):
        repo, path = self.plan([{"name": "a", "task": "t"}, {"name": "b", "task": "t", "after": ["a"]}])
        self.script("a", rec("working")); self.script("b", rec("working"))
        self.assertEqual(self.cli("fanout", path)[0], 0)
        wt = f"{os.path.dirname(repo)}/.rex-crew-worktrees/{os.path.basename(repo)}"
        self.put(f"{wt}/a", "x.txt", "x\n")
        git(f"{wt}/a", *GIT, "add", "-A"); git(f"{wt}/a", *GIT, "commit", "-q", "-m", "a")
        runs = self.ledger_runs()
        for r in runs:
            self.cli("close", r["block"])
        runs = self.ledger_runs()
        runs[-1]["report_head"] = "STATUS: done\nCHANGED: the API returns ids as strings\n"
        with open(self.ledger, "w") as f:
            json.dump(runs, f)
        git(repo, *GIT, "merge", "-q", "--no-ff", "--no-edit", "crew/a")
        code, out, err = self.cli("fanout", path)
        self.assertEqual(code, 0, out + err)
        with open(f"{wt}/b/.rex-crew/task-b.md") as f:
            task = f.read()
        self.assertIn("## Report of a", task)
        self.assertIn("the API returns ids as strings", task)


class ReviewChain(Base):
    def test_unknown_review_role_starts_nothing(self):
        self.script("w1", rec("working"))
        code, out, err = self.cli("run", "w1", self.workdir(), self.task, "--review", "nosuchrole")
        self.assertEqual(code, 6, out + err)
        self.assertFalse(os.path.exists(self.ledger))


class ReviewChainRuns(Waves):
    def test_a_clean_build_gets_a_fresh_reviewer_and_a_pass_ends_the_chain(self):
        repo = self.repo()
        self.script("w1", rec("working"), rec("done"))
        self.script("w1-rv", rec("working"), rec("done"))
        real_start = self.mod.start
        def start(rex, a, args):  # each worker writes its report as soon as it is started
            run = real_start(rex, a, args)
            self.report(a.dir, a.name, "STATUS: done\nCHANGED: x\nVERDICT: pass\n" if a.name.endswith("-rv") else "STATUS: done\nCHANGED: x\n")
            return run
        with __import__("unittest").mock.patch.object(self.mod, "start", start):
            code, out, err = self.cli("run", "w1", repo, self.task, "--review", "reviewer", "--timeout", "60")
        self.assertEqual(code, 0, out + err)
        self.assertIn("review round 1 of 3", out)
        self.assertIn("review passed in round 1", out)
        names = [r["name"] for r in self.ledger_runs()]
        self.assertEqual(names, ["w1", "w1-rv"])


if __name__ == "__main__":
    unittest.main()


import subprocess  # noqa: E402


class Inherit(Base):
    repo = ti.FocusReview.repo

    def finished(self, d, *extra):
        self.script("w1", rec("working"), rec("done"))
        self.assertEqual(self.cli("start", "w1", d, self.task, *extra)[0], 0)
        subprocess.run(["git", "-C", d, *GIT, "commit", "-q", "--allow-empty", "-m", "work"], check=True)
        self.report(d, "w1")
        self.assertEqual(self.cli("collect", "w1")[0], 0)

    def test_reviewer_and_fixer_inherit_the_preamble_and_take_effort(self):
        d = self.repo("w1")
        pre = os.path.join(self.tmp.name, "rules.md")
        with open(pre, "w") as f:
            f.write("DB port is 54329; tests run in both time zones\n")
        self.finished(d, "--preamble", pre, "--advisor", "opus")
        self.script("w1-rv", rec("working"), rec("done"))
        code, out, err = self.cli("review", "w1", "--effort", "high")
        self.assertEqual(code, 0, out + err)
        with open(f"{d}/.rex-crew/task-w1-rv.md") as f:
            self.assertIn("DB port is 54329", f.read())
        self.assertIn("--effort high", self.fake()["blocks"][self.block_of("w1-rv")]["prog"][-1])
        self.report(d, "w1-rv", "STATUS: done\nCHANGED: none\nVERDICT: fail\n")
        self.cli("collect")
        self.script("w1-fix", rec("working"))
        code, out, err = self.cli("fix", "w1", "--effort", "medium")
        self.assertEqual(code, 0, out + err)
        with open(f"{d}/.rex-crew/task-w1-fix.md") as f:
            t = f.read()
        self.assertIn("DB port is 54329", t)
        self.assertIn("You have an advisor", t)
        line = self.fake()["blocks"][self.block_of("w1-fix")]["prog"][-1]
        self.assertIn("--advisor opus", line)
        self.assertIn("--effort medium", line)


class WatchExec(Base):
    def test_a_codex_exec_worker_is_never_silent_and_is_told_done_by_its_exit_file(self):
        d = self.workdir()
        self.script("w1")
        with __import__("unittest").mock.patch.object(self.mod, "have_agent", lambda agent: ""):
            self.cli("start", "w1", d, self.task, "--agent", "codex", "--codex-exec")
        runs = self.ledger_runs()
        rex = self.mod.Rex(None, "s1")
        now = runs[-1]["t0"] + 600
        self.assertEqual(self.mod.watch_events(rex, runs, {}, now), [])  # working: no "startup dialog?" alarm
        os.makedirs(f"{d}/.rex-crew", exist_ok=True)
        with open(f"{d}/.rex-crew/exit-w1", "w") as f:
            f.write("0\n")
        lines = [l for _, l in self.mod.watch_events(rex, runs, {}, now)]
        self.assertEqual(lines, ["worker w1 finished its turn: `rex-crew collect w1`"])


ADD_DIR = ("────────\n Adding a new directory:\n {d}\n This session hasn't worked here before. Is this a directory you created or one\n"
           " you trust?\n ❯ No, start without it\n   Yes, add it\n Enter to confirm · Esc to exit\n")


class FakeScreen:
    def __init__(self, scr):
        self.scr, self.keys = scr, []

    def screen(self, block, n=0):
        return self.scr

    def key(self, block, k):
        self.keys.append(k)

    def status(self, block):
        return {}


class AddDir(Base):
    def run_of(self, *args, trust=True):
        return {"name": "w1", "block": "b1", "dir": "/w/x", "trust": trust, "agent_args": list(args), "t0": 0}

    def test_add_dirs_are_read_from_the_agent_arguments(self):
        r = self.run_of("--model", "x", "--add-dir", "/a", "rel", "--add-dir=/b", "--verbose", "/c")
        self.assertEqual(self.mod.add_dirs(r), ["/a", "/w/x/rel", "/b"])

    def test_trust_confirms_the_dialog_of_a_directory_the_call_added(self):
        rex = FakeScreen(ADD_DIR.format(d="/Users/albert/code"))
        r = self.run_of("--permission-mode", "auto", "--add-dir", "/Users/albert/code")
        with mock.patch.object(self.mod.time, "sleep"):
            self.assertTrue(self.mod.trust(rex, r))
        self.assertEqual(rex.keys, ["down", "enter"])
        self.assertIn("added directory: /Users/albert/code", r["approved"])

    def test_a_directory_the_call_did_not_add_or_no_trust_goes_to_a_person(self):
        for scr, r in ((ADD_DIR.format(d="/Users/albert/code2"), self.run_of("--add-dir", "/Users/albert/code")),
                       (ADD_DIR.format(d="/Users/albert/code"), self.run_of("--add-dir", "/Users/albert/code", trust=False)),
                       (ADD_DIR.format(d="/Users/albert/code"), self.run_of())):
            rex = FakeScreen(scr)
            self.assertFalse(self.mod.trust(rex, r))
            self.assertEqual(rex.keys, [])

    def test_watch_reports_a_startup_dialog_at_once(self):
        rex = FakeScreen(ADD_DIR.format(d="/Users/albert/code"))
        runs = [{"name": "w1", "block": "b1", "dir": "/w/x", "t0": 1000}]
        lines = [l for _, l in self.mod.watch_events(rex, runs, {}, 1030)]
        self.assertEqual(lines, ["worker w1 waits in a startup dialog: `rex-crew status b1`"])
        self.assertEqual(self.mod.watch_events(FakeScreen("$ "), runs, {}, 1030), [])


class WatchTo(Base):
    def state(self):
        rex = self.mod.Rex(None, "s1")
        with open(self.mod.watch_state_path(rex)) as f:
            return json.load(f)

    def test_without_socket_it_says_to_use_to_and_records_why_it_stopped(self):
        env = {k: v for k, v in os.environ.items() if k != "CLAUDE_CODE_MESSAGING_SOCKET"}
        with mock.patch.dict(os.environ, env, clear=True):
            code, out, err = self.cli("watch")
        self.assertNotEqual(code, 0)
        self.assertIn("--to BLOCK", err)
        st = self.state()
        self.assertTrue(st["ended"])
        self.assertIn("messaging socket", st["reason"])

    def test_to_types_the_news_into_the_orchestrators_pane(self):
        d = self.workdir()
        self.script("w1", rec("working"), rec("done"))
        self.cli("start", "w1", d, self.task)
        sent = []
        with mock.patch.object(self.mod, "tell_block", lambda b, t: sent.append((b, t))), \
             mock.patch.object(self.mod.time, "sleep"):
            code, out, err = self.cli("watch", "--to", "block:01a2578d-283c-7da0-9034-843df299e039", "--interval", "1", "--timeout", "3")
        self.assertTrue(sent, out + err)
        self.assertEqual(sent[0][0], "block:01a2578d-283c-7da0-9034-843df299e039")
        self.assertIn("worker w1", sent[0][1])
        st = self.state()
        self.assertEqual(st["target"], "block:01a2578d-283c-7da0-9034-843df299e039")
        self.assertTrue(st["beat"] and st["ended"])

    def test_a_second_watch_leaves_the_running_ones_state_alone(self):
        rex = self.mod.Rex(None, "s1")
        a = mock.Mock(interval=15)
        self.mod.watch_state(rex, a, pid=os.getppid(), started=1, beat=1, ended=None, reason="")
        self.mod.watch_state(rex, a, ended=2, code=2, reason="a watch for this session is already running")
        self.assertEqual((self.state()["pid"], self.state()["ended"]), (os.getppid(), None))

    def test_to_must_be_a_block_id(self):
        code, out, err = self.cli("watch", "--to", "; rm -rf /")
        self.assertNotEqual(code, 0)
        self.assertIn("block id", err)
