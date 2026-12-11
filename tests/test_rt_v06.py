"""0.6: send queues for a working worker, fix --extra, watch --log, dirty counts tracked files only."""
import os, re, subprocess, sys, unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(__file__))
from test_rex_crew import Base, rec  # noqa: E402
from test_rt_ideas import GIT  # noqa: E402
import test_rt_ideas as ti  # noqa: E402


class SendQueue(Base):
    def test_send_to_a_working_worker_is_queued_and_collect_types_it_at_its_next_prompt(self):
        d = self.workdir()
        self.script("w1", rec("working"), rec("working"), rec("working"), rec("done"))
        self.cli("start", "w1", d, self.task)
        code, out, err = self.cli("send", self.block_of("w1"), "keep", "the", "old", "API")
        self.assertEqual(code, 0, out + err)
        self.assertIn("queued", out)
        self.assertEqual([s for s in self.sent() if s["kind"] == "text" and s["value"] == "keep the old API"], [])
        self.report(d, "w1")
        code, out, err = self.cli("collect", "w1", "--timeout", "60")
        self.assertEqual(code, 0, out + err)
        typed = [s["value"] for s in self.sent()]
        i = typed.index("keep the old API")
        self.assertEqual(typed[i + 1], "enter")
        run = self.ledger_runs()[-1]
        self.assertEqual(self.mod.queue_read(run), [])
        self.assertEqual(run["state"], "done")

    def test_a_worker_waiting_on_a_dialog_still_refuses(self):
        d = self.workdir()
        self.script("w1", rec("blocked", "permission", "Bash: ls"))
        self.cli("start", "w1", d, self.task)
        code, out, err = self.cli("send", self.block_of("w1"), "hi")
        self.assertEqual(code, 6, out + err)
        self.assertEqual(self.mod.queue_read(self.ledger_runs()[-1]), [])


class FixExtra(Base):
    repo = ti.FocusReview.repo

    def test_extra_text_and_file_go_into_the_fixers_task(self):
        d = self.repo("w1")
        self.script("w1", rec("working"), rec("done"))
        self.cli("start", "w1", d, self.task)
        subprocess.run(["git", "-C", d, *GIT, "commit", "-q", "--allow-empty", "-m", "work"], check=True)
        self.report(d, "w1")
        self.cli("collect", "w1")
        self.script("w1-rv", rec("working"), rec("done"))
        self.cli("review", "w1")
        self.report(d, "w1-rv", "STATUS: done\nCHANGED: none\nVERDICT: fail\n")
        self.cli("collect")
        note = os.path.join(self.tmp.name, "decision.md")
        with open(note, "w") as f:
            f.write("Finding 2 is wanted behaviour: leave it.\n")
        self.script("w1-fix", rec("working"))
        code, out, err = self.cli("fix", "w1", "--extra", note)
        self.assertEqual(code, 0, out + err)
        with open(f"{d}/.rex-crew/task-w1-fix.md") as f:
            t = f.read()
        self.assertIn("<orchestrator>\nFinding 2 is wanted behaviour: leave it.\n</orchestrator>", t)


class WatchLog(Base):
    def test_only_new_matching_lines_are_told_and_a_new_file_from_its_start(self):
        a = os.path.join(self.tmp.name, "mr-flow-1.log")
        with open(a, "w") as f:
            f.write("pipeline failed long ago\n")
        rx, pos = re.compile("failed|merged"), {}
        glob = os.path.join(self.tmp.name, "mr-flow-*.log")
        self.assertEqual(self.mod.log_news([glob], rx, pos, True), [])  # history is not news
        with open(a, "a") as f:
            f.write("job 3 ok\npipeline failed: test x\npartial")
        with open(os.path.join(self.tmp.name, "mr-flow-2.log"), "w") as f:
            f.write("MR !12 merged\n")
        news = self.mod.log_news([glob], rx, pos, False)
        self.assertEqual(news, ["log mr-flow-1.log: pipeline failed: test x", "log mr-flow-2.log: MR !12 merged"])
        with open(a, "a") as f:
            f.write(" line failed\n")  # the half line, now whole
        self.assertEqual(self.mod.log_news([glob], rx, pos, False), ["log mr-flow-1.log: partial line failed"])
        self.assertEqual(self.mod.log_news([glob], rx, pos, False), [])

    def test_log_needs_match_and_keeps_watching_without_workers(self):
        code, out, err = self.cli("watch", "--to", "block:01a2578d", "--log", "/nonexistent/*.log")
        self.assertEqual(code, 6)
        self.assertIn("--match", err)
        log = os.path.join(self.tmp.name, "flow.log")
        open(log, "w").close()
        sent = []

        def later(_):
            with open(log, "a") as f:
                f.write("pipeline failed\n")
        with mock.patch.object(self.mod, "tell_block", lambda b, t: sent.append(t)), mock.patch.object(self.mod.time, "sleep", later):
            code, out, err = self.cli("watch", "--to", "block:01a2578d", "--log", log, "--match", "failed", "--interval", "1", "--timeout", "1")
        self.assertNotIn("nothing to watch", out)
        self.assertIn("- log flow.log: pipeline failed", sent[0])


class TrackedDirty(Base):
    repo = ti.FocusReview.repo

    def test_untracked_files_do_not_make_a_worker_unclean(self):
        d = self.repo("w1")
        self.script("w1", rec("working"), rec("done"))
        self.cli("start", "w1", d, self.task)
        with open(f"{d}/build.log", "w") as f:
            f.write("x\n")
        self.report(d, "w1")
        code, out, err = self.cli("collect", "w1")
        self.assertEqual(code, 0, out + err)
        self.assertNotIn("uncommitted", out)
        self.assertIn("untracked 1", out)  # still shown: a new file the worker forgot to commit is not lost from sight


class Unwatched(Base):
    """11.12.2026: a watch without -S saw 0 workers while the orchestrator's workers ran on another host."""
    def other_session_worker(self):
        self.script("w1", rec("working"))
        self.assertEqual(self.cli("-s", "agents", "start", "w1", self.workdir(), self.task)[0], 0)

    def test_start_says_when_no_watch_follows_its_session(self):
        self.script("w1", rec("working"))
        code, out, err = self.cli("-s", "agents", "start", "w1", self.workdir(), self.task)
        self.assertEqual(code, 0, out + err)
        self.assertIn("no watch follows this host and session", out)
        self.assertIn("-s agents watch", out)

    def test_watch_tells_about_open_workers_it_does_not_follow(self):
        self.other_session_worker()
        told = []
        with mock.patch.object(self.mod, "tell_block", lambda b, t: told.append(t)):
            code, out, err = self.cli("watch", "--to", "block:01a2578d", "--interval", "1", "--timeout", "3")
        news = [t for t in told if "NOT watched" in t]
        self.assertEqual(len(news), 1, told)  # once, not on every look
        self.assertIn("1 open worker(s) in `rex-crew -s agents` are NOT watched", news[0])

    def test_no_warning_when_a_watch_follows_that_session(self):
        self.other_session_worker()
        import fcntl
        lock = open(self.mod.watch_lock_path("", "agents"), "a")
        self.addCleanup(lock.close)
        fcntl.flock(lock, fcntl.LOCK_EX)
        self.assertEqual(self.mod.unwatched(self.mod.Rex(None, "s1")), [])
        lock.close()
        self.assertEqual(self.mod.unwatched(self.mod.Rex(None, "s1")), [("-s agents", 1)])


if __name__ == "__main__":
    unittest.main()
