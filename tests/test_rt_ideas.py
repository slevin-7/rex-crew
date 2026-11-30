"""Floating panes and the sidecar's HUB box, the context fill, focused reviews with a fixer, and fanout in waves.
Run: python3 -m unittest tests/test_rt_ideas.py"""
import json, os, subprocess, sys, time, unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_rex_crew import Base, rec  # noqa: E402
from test_rt_fanout import GitBase, git  # noqa: E402

GIT = ["-c", "user.email=t@t", "-c", "user.name=t"]


class Float(Base):
    def test_float_starts_a_minimized_floating_pane(self):
        self.script("w1", rec("working"))
        code, out, err = self.cli("--float", "start", "w1", self.workdir(), self.task)
        self.assertEqual(code, 0, out + err)
        blk = self.fake()["blocks"][self.block_of("w1")]
        self.assertTrue(blk.get("float"))
        self.assertEqual(blk["prog"][:2], ["sh", "-c"])
        self.assertNotIn("hub", self.ledger_runs()[-1])  # no REX_BLOCK, no rex-hub: no sidecar file

    def test_without_float_a_new_tab_as_before(self):
        self.script("w1", rec("working"))
        self.assertEqual(self.cli("start", "w1", self.workdir(), self.task)[0], 0)
        self.assertFalse(self.fake()["blocks"][self.block_of("w1")].get("float"))

    def test_a_floating_worker_shows_in_the_hub_box_until_it_ends(self):
        ext, hub = self.workdir("ext"), f"{self.tmp.name}/hub"
        d = self.workdir()
        self.script("w1", rec("working"), rec("done"))
        with mock.patch.object(self.mod, "HUB_EXT", ext), mock.patch.object(self.mod, "HUB_DIR", hub), \
                mock.patch.dict(os.environ, {"REX_BLOCK": "block:parent"}):
            self.assertEqual(self.cli("--float", "start", "w1", d, self.task)[0], 0)
            files = os.listdir(hub)
            self.assertEqual(len(files), 1)
            with open(f"{hub}/{files[0]}") as f:
                h = json.load(f)
            self.assertEqual((h["parent_block_id"], h["status"], h["layer_state"], h["child_block_id"]),
                             ("block:parent", "running", "minimized", self.block_of("w1")))
            self.assertTrue(h["layer_id"])
            self.report(d, "w1")
            self.assertEqual(self.cli("collect", "w1")[0], 0)
            with open(f"{hub}/{files[0]}") as f:
                h = json.load(f)
            self.assertEqual(h["status"], "done")
            self.assertIn("finished", h)


class Context(Base):
    def transcript(self, home, d, used, window=None):
        proj = f"{home}/projects/" + "".join(c if c.isalnum() else "-" for c in d)
        os.makedirs(proj, exist_ok=True)
        ts = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())
        u = {"input_tokens": 10, "cache_creation_input_tokens": 1000, "cache_read_input_tokens": used - 1010, "output_tokens": 5}
        old = {"input_tokens": 999999, "output_tokens": 1}
        with open(f"{proj}/sess.jsonl", "w") as f:  # an older, bigger turn first: the context is the latest turn's
            f.write(json.dumps({"timestamp": ts.replace("Z", "") + "Z", "message": {"id": "m0", "model": "sonnet", "usage": old}}).replace(ts, time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(time.time() - 30))) + "\n")
            f.write(json.dumps({"timestamp": ts, "message": {"id": "m1", "model": "sonnet", "usage": u}}) + "\n")
        if window:
            os.makedirs(f"{home}/state/statusline", exist_ok=True)
            with open(f"{home}/state/statusline/sess.json", "w") as f:
                json.dump({"context_window": {"context_window_size": window}}, f)

    def test_the_context_of_the_latest_turn_with_and_without_its_window(self):
        home, d = f"{self.tmp.name}/claude", "/x/proj"
        for window, want in ((None, "@@CTX 150000 0"), (200000, "@@CTX 150000 200000")):
            self.transcript(home, d, 150000, window)
            out = subprocess.run([sys.executable, "-", d, str(time.time() - 120)], input=self.mod.TOKENS_PY, capture_output=True, text=True,
                                 env={**os.environ, "CLAUDE_CONFIG_DIR": home}).stdout
            self.assertIn(want, out)
        self.assertEqual(self.mod.context_text([150000, 200000]), "context 150k of 200k (75%)")
        self.assertEqual(self.mod.context_text([150000, 0]), "context 150k")
        self.assertIn("context 150k", self.mod.tokens_line({"main sonnet": [1, 2, 3, 4]}, [150000, 0]))

    def test_a_nearly_full_context_needs_attention(self):
        home, d = f"{self.tmp.name}/claude", self.workdir()
        self.transcript(home, os.path.realpath(d), 180000, 200000)
        self.script("w1", rec("working"), rec("done"))
        with mock.patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": home}):
            self.cli("start", "w1", d, self.task)
            self.report(d, "w1")
            code, out, err = self.cli("collect", "w1")
        self.assertIn("context 180k of 200k (90%)", out)
        self.assertIn("its context is 90% full", out)
        self.assertEqual(code, 1, out + err)


class FocusReview(Base):
    def repo(self, name):
        d = self.workdir(name)
        subprocess.run(["git", "-C", d, "init", "-q"], check=True)
        subprocess.run(["git", "-C", d, *GIT, "commit", "-q", "--allow-empty", "-m", "base"], check=True)
        return d

    def finished(self, d):
        self.script("w1", rec("working"), rec("done"))
        self.cli("start", "w1", d, self.task)
        subprocess.run(["git", "-C", d, *GIT, "commit", "-q", "--allow-empty", "-m", "work"], check=True)
        self.report(d, "w1")
        self.assertEqual(self.cli("collect", "w1")[0], 0)
        return subprocess.run(["git", "-C", d, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()

    def test_the_shipped_focus_roles_and_the_fixer(self):
        out = self.cli("roles")[1]
        for r in ("quality", "testing", "simplification", "documentation", "smells", "critical", "fixer"):
            self.assertIn(r, out)
            self.assertEqual(self.mod.load_role(r)["meta"].get("read_only", "false"), "false" if r == "fixer" else "true")

    def test_several_roles_one_reviewer_each_all_must_pass_then_fix(self):
        d = self.repo("w1")
        tip = self.finished(d)
        for n in ("w1-quality", "w1-testing"):
            self.script(n, rec("working"), rec("done"))
        code, out, err = self.cli("review", "w1", "--role", "quality,testing")
        self.assertEqual(code, 0, out + err)
        self.assertIn("started w1-quality (quality)", out)
        self.assertIn("started w1-testing (testing)", out)
        with open(f"{d}/.rex-crew/task-w1-testing.md") as f:
            self.assertIn("## Your role: testing", f.read())
        code, out, err = self.cli("fix", "w1")  # reviews still running
        self.assertEqual(code, 6, out + err)
        self.assertIn("still running", err)
        self.report(d, "w1-quality", "STATUS: done\nCHANGED: none\nVERDICT: pass\n")
        self.report(d, "w1-testing", "STATUS: done\nCHANGED: BLOCKING a.py:3 untested\nVERDICT: fail\n")
        self.cli("collect")
        rex = self.mod.Rex(None, "s1")
        self.assertFalse(self.mod.review_passed(rex, "w1", tip))  # one role failed: no pass, although the other passed
        self.script("w1-fix", rec("working"))
        code, out, err = self.cli("fix", "w1")
        self.assertEqual(code, 0, out + err)
        self.assertIn("then rex-crew review w1 --role testing", out)
        with open(f"{d}/.rex-crew/task-w1-fix.md") as f:
            t = f.read()
        self.assertIn(".rex-crew/report-w1-testing.md", t)
        self.assertNotIn("report-w1-quality", t)
        self.assertIn("## Your role: fixer", t)

    def test_review_role_list_errors(self):
        d = self.repo("w1")
        self.finished(d)
        self.assertEqual(self.cli("review", "w1", "--role", "quality,quality")[0], 6)
        self.assertEqual(self.cli("review", "w1", "--role", "quality,testing", "--as", "x")[0], 6)
        self.assertEqual(self.cli("review", "w1", "--role", "quality,nosuchrole")[0], 6)
        self.assertEqual([r["name"] for r in self.ledger_runs()], ["w1"])  # nothing started for a bad list

    def test_readers_share_a_directory_but_never_with_a_writer(self):
        d = self.workdir("w")
        for n in ("r1", "r2", "wr"):
            self.script(n, rec("working"))
        self.assertEqual(self.cli("start", "r1", d, self.task, "--role", "quality")[0], 0)
        self.assertEqual(self.cli("start", "r2", d, self.task, "--role", "testing")[0], 0)
        code, out, err = self.cli("start", "wr", d, self.task)
        self.assertEqual(code, 6, out + err)
        self.assertIn("one worker per directory", err)

    def test_fix_without_a_failed_review_is_refused(self):
        d = self.repo("w1")
        self.finished(d)
        code, out, err = self.cli("fix", "w1")
        self.assertEqual(code, 6, out + err)
        self.assertIn("nothing to fix", err)


class Waves(GitBase):
    def plan(self, workers):
        repo = self.repo()
        p = {"repo": repo, "base": git(repo, "branch", "--show-current"), "workers": workers}
        path = f"{self.tmp.name}/plan.json"
        with open(path, "w") as f:
            json.dump(p, f)
        return repo, path

    def test_waves_start_what_is_ready_and_continue_after_integrate(self):
        repo, path = self.plan([{"name": "a", "task": "t", "files": ["src/x.py"]},
                                {"name": "b", "task": "t", "after": ["a"]},
                                {"name": "c", "task": "t", "files": ["src"]},     # shares src/ with a
                                {"name": "d", "task": "t", "files": ["docs/y.md"]}])
        for n in "abcd":
            self.script(n, rec("working"))
        code, out, err = self.cli("fanout", path)
        self.assertEqual(code, 0, out + err)
        self.assertIn("started a ", out)
        self.assertIn("started d ", out)
        self.assertNotIn("started b", out)
        self.assertIn("waiting: b (after a)", out)
        self.assertIn("waiting: c (after a)", out)
        code, out, err = self.cli("fanout", path)  # a and d are not merged yet: nothing new
        self.assertEqual(code, 0, out + err)
        self.assertIn("nothing to start now", out)
        self.assertIn("started, not merged yet: a, d", out)
        wt = f"{os.path.dirname(repo)}/.rex-crew-worktrees/{os.path.basename(repo)}/a"
        self.put(wt, "src/x.py", "x\n")
        git(wt, *GIT, "add", "-A"); git(wt, *GIT, "commit", "-q", "-m", "a")
        for r in self.ledger_runs():
            self.cli("close", r["block"])
        git(repo, *GIT, "merge", "-q", "--no-ff", "--no-edit", "crew/a")
        code, out, err = self.cli("fanout", path)
        self.assertEqual(code, 0, out + err)
        self.assertIn("started b ", out)
        self.assertIn("started c ", out)
        self.assertTrue(os.path.exists(f"{os.path.dirname(wt)}/b/src/x.py"))  # the next wave starts from the merged work

    def test_after_must_name_an_earlier_worker(self):
        _, path = self.plan([{"name": "a", "task": "t", "after": ["b"]}, {"name": "b", "task": "t"}])
        code, out, err = self.cli("fanout", path)
        self.assertEqual(code, 6, out + err)
        self.assertIn("not a worker listed before it", err)
        _, path = self.plan([{"name": "a", "task": "t", "files": ["../x"]}])
        self.assertEqual(self.cli("fanout", path)[0], 6)

    def test_plan_done_when_everything_is_merged(self):
        repo, path = self.plan([{"name": "a", "task": "t", "files": ["x"]}])
        self.branch(repo, "a", {"x": "1\n"})
        git(repo, *GIT, "merge", "-q", "--no-ff", "--no-edit", "crew/a")
        code, out, err = self.cli("fanout", path)
        self.assertEqual(code, 0, out + err)
        self.assertIn("plan done", out)


if __name__ == "__main__":
    unittest.main()
