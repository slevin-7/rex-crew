"""Feedback from a day of real use (paperclip, 14.12.2026): watch survives an update, tells a host that stopped
answering and a worker whose program ended, status hides rex-crew's own tab, Codex workers are told not to commit.
Run: python3 -m unittest tests/test_rt_v10.py"""
import json, os, sys, unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_rex_crew import rec  # noqa: E402
import test_rt_codex, test_rt_watch  # noqa: E402  (modules, not names: their own tests run in their files)


class WatchFeedback(test_rt_watch.Watch):
    def start(self, *records):
        self.script("w1", *records)
        self.assertEqual(self.cli("start", "w1", self.workdir(), self.task)[0], 0)

    def test_a_worker_that_stops_reporting_is_told(self):
        self.start(rec("working"), None)  # reported, then nothing: its program ended and left the shell
        self.watch("--timeout", "300")
        texts = self.inbox.news()
        self.assertEqual(len(texts), 1, texts)
        self.assertIn("worker w1 no longer reports a status", texts[0])

    def test_a_short_silence_is_not_news(self):
        self.start(rec("working"), None, None, rec("working"))
        self.watch("--timeout", "300")
        self.assertEqual(self.inbox.news(), [])

    def test_a_host_that_stops_answering_is_told_and_its_return_too(self):
        self.start(rec("working"))
        t0, real = self.clock[0], self.mod.Rex.panes
        with mock.patch.object(self.mod.Rex, "panes", lambda rex: None if self.clock[0] < t0 + 400 else real(rex)):
            self.watch("--timeout", "500")
        texts = self.inbox.news()
        self.assertEqual(len(texts), 2, texts)
        self.assertIn("host this machine has not answered for 5m00s", texts[0])
        self.assertIn("host this machine answers again", texts[1])

    def test_a_timeout_on_the_host_does_not_stop_watch(self):
        self.start(rec("working"))
        with mock.patch.object(self.mod.Rex, "panes", side_effect=SystemExit(1)):
            code, out, err = self.watch("--timeout", "60")
        self.assertEqual(code, 3, out + err)  # it ran until its timeout

    def test_restarts_itself_when_rex_crew_changes_and_keeps_what_it_told(self):
        self.start(rec("working"), rec("done"))
        sigs = iter([("old",), ("old",), ("new",)])
        execd = []
        with mock.patch.object(self.mod, "self_sig", lambda: next(sigs, ("new",))), \
             mock.patch.object(self.mod.os, "execv", lambda exe, argv: execd.append(argv) or (_ for _ in ()).throw(SystemExit(0))):
            self.watch("--timeout", "300")
        self.assertEqual(len(execd), 1, execd)
        self.assertEqual(execd[0][1], self.mod.SCRIPT_FILE)
        # (a real execv never returns, so cmd_watch's goodbye does not run; the stand-in here has to leave by SystemExit)
        carry = os.environ.pop("REX_CREW_WATCH_CARRY")
        with open(carry) as f:
            told = json.load(f)["told"]
        self.assertTrue(any(k.startswith("done:") for k in told), told)
        # the new watch picks it up: the finished worker is not told a second time
        os.environ["REX_CREW_WATCH_CARRY"] = carry
        n = len(self.inbox.news())
        self.watch("--timeout", "30")
        self.assertEqual(len(self.inbox.news()), n)
        self.assertFalse(os.path.exists(carry))

    def test_a_broken_new_file_keeps_the_old_watch(self):
        self.start(rec("working"))
        with mock.patch.object(self.mod, "self_sig", side_effect=[("a",), ("b",), ("b",), ("b",), ("b",)]), \
             mock.patch.object(self.mod, "compile", side_effect=SyntaxError("half written"), create=True), \
             mock.patch.object(self.mod.os, "execv") as ex:
            code, out, err = self.watch("--timeout", "30")
        ex.assert_not_called()
        self.assertIn("cannot run", out)
        self.assertEqual(code, 3, out + err)


class StatusHidesOwnTab(test_rt_watch.Watch):
    def test_crew_sh_is_not_a_worker(self):
        st = self.fake()
        st["blocks"]["b99"] = {"label": "crew-sh", "output": "", "closed": False, "session": "s1", "script": ["GONE"]}
        with open(self.fake_state, "w") as f:
            json.dump(st, f)
        code, out, err = self.cli("status", "--json")
        self.assertEqual(code, 0, out + err)
        self.assertNotIn("crew-sh", out)


class CodexNoCommit(test_rt_codex.Codex):
    def task_of(self, d, name):
        with open(f"{d}/.rex-crew/task-{name}.md") as f:
            return f.read()

    def test_a_sandboxed_codex_worker_is_told_not_to_commit(self):
        d = self.start("c1", [rec("working")])
        self.assertIn("Do not commit", self.task_of(d, "c1"))
        self.assertTrue([r for r in self.ledger_runs() if r["name"] == "c1"][-1]["no_commit"])

    def test_full_access_may_commit(self):
        d = self.start("c2", [rec("working")], None, "--", "-s", "danger-full-access")
        self.assertNotIn("Do not commit", self.task_of(d, "c2"))


if __name__ == "__main__":
    unittest.main()
