"""Second day of real use (paperclip, 15.12.2026): quieter decisions, --replace-done, a message for a closed pane is
dropped, send to a name pattern; and the orchestrator's own pane stays guarded. Run: python3 -m unittest tests/test_rt_v11.py"""
import importlib.machinery, importlib.util, json, os, sys, unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_rex_crew import SCRIPT, Base, rec  # noqa: E402


class V11(Base):
    def start(self, name, d, *extra):
        code, out, err = self.cli("start", name, d, self.task, *extra)
        return code, out + err

    def task_of(self, d, name):
        with open(f"{d}/.rex-crew/task-{name}.md") as f:
            return f.read()

    def close_pane(self, name):
        st = self.fake()
        st["blocks"][self.block_of(name)]["closed"] = True
        with open(self.fake_state, "w") as f:
            json.dump(st, f)

    # -- the orchestrator's own pane ------------------------------------------------------------------
    def test_own_pane_is_still_guarded(self):
        # 0.10.0 named the script's path SELF too, and so dropped this guard
        with mock.patch.dict(os.environ, {"REX_BLOCK": "b7"}):
            loader = importlib.machinery.SourceFileLoader("rex_crew_guard", SCRIPT)
            mod = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
            loader.exec_module(mod)
        self.assertEqual(mod.SELF, "b7")
        self.assertNotEqual(mod.SCRIPT_FILE, "b7")
        with self.assertRaises(SystemExit):
            mod.guard("b7")

    # -- decisions ------------------------------------------------------------------------------------
    def test_decisions_tell_asks_only_for_weighty_choices(self):
        d = self.workdir("a")
        self.script("w1", rec("working"))
        self.assertEqual(self.start("w1", d)[0], 0)
        t = self.task_of(d, "w1")
        self.assertIn(".rex-crew/decide-w1.md", t)
        self.assertIn("costly to undo", t)
        self.assertNotIn("{decide", t)

    def test_decisions_report_writes_no_file(self):
        d = self.workdir("b")
        self.script("w2", rec("working"))
        self.assertEqual(self.start("w2", d, "--decisions", "report")[0], 0)
        t = self.task_of(d, "w2")
        self.assertNotIn("decide-w2", t)
        self.assertIn("name each\nsuch decision with its reason in OPEN", t)
        self.assertEqual([r for r in self.ledger_runs() if r["name"] == "w2"][-1]["decisions"], "report")

    def test_plan_key_decisions_is_checked(self):
        p = f"{self.tmp.name}/plan.json"
        for value, ok in (("report", True), ("loud", False)):
            with open(p, "w") as f:
                json.dump({"repo": "/r", "decisions": value, "workers": [{"name": "a", "task": "x"}]}, f)
            if ok:
                self.assertEqual(self.mod.load_plan(p)["decisions"], "report")
            else:
                with self.assertRaises(SystemExit):
                    self.mod.load_plan(p)

    # -- --replace-done -------------------------------------------------------------------------------
    def test_replace_done_closes_a_finished_worker(self):
        d = self.workdir("c")
        self.script("bau", rec("done"))
        self.assertEqual(self.start("bau", d)[0], 0)
        self.script("pruef", rec("working"))
        code, out = self.start("pruef", d)
        self.assertEqual(code, 6, out)
        self.assertIn("--replace-done", out)
        code, out = self.start("pruef", d, "--replace-done")
        self.assertEqual(code, 0, out)
        self.assertIn("closed bau", out)
        self.assertEqual([r for r in self.ledger_runs() if r["name"] == "bau"][-1]["state"], "closed")

    def test_replace_done_never_closes_a_working_worker(self):
        d = self.workdir("e")
        self.script("bau", rec("working"))
        self.assertEqual(self.start("bau", d)[0], 0)
        self.script("pruef", rec("working"))
        code, out = self.start("pruef", d, "--replace-done")
        self.assertEqual(code, 6, out)
        self.assertNotIn("closed bau", out)

    # -- a queued message for a closed pane -----------------------------------------------------------
    def test_a_message_for_a_closed_pane_is_dropped(self):
        d = self.workdir("f")
        self.script("w3", rec("working"))
        self.assertEqual(self.start("w3", d)[0], 0)
        self.assertEqual(self.cli("send", "w3", "hello")[0], 0)
        run = [r for r in self.ledger_runs() if r["name"] == "w3"][-1]
        self.assertTrue(self.mod.queue_read(run))
        self.close_pane("w3")
        ok, why = self.mod.deliver_queued(self.mod.Rex(None, "s1"), run)
        self.assertFalse(ok)
        self.assertIn("dropped", why)
        self.assertEqual(self.mod.queue_read(run), [])

    # -- send to a pattern ----------------------------------------------------------------------------
    def test_send_to_a_name_pattern(self):
        for n in ("rspiel-01", "rspiel-02", "other"):
            self.script(n, rec("done"))
            self.assertEqual(self.start(n, self.workdir(n))[0], 0)
        code, out, err = self.cli("send", "rspiel-*", "fits")
        self.assertEqual(code, 0, out + err)
        self.assertIn("sent to 2 of 2", out)
        blocks = {s["block"] for s in self.sent("fits")}
        self.assertEqual(blocks, {self.block_of("rspiel-01"), self.block_of("rspiel-02")})

    def test_send_pattern_without_match(self):
        code, out, err = self.cli("send", "nobody-*", "x")
        self.assertEqual(code, 6, out + err)
        self.assertIn("no open worker", err)


if __name__ == "__main__":
    unittest.main()
