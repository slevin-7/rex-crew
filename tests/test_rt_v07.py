"""0.7 (ideas from Orca's orchestration): a question file instead of a dialog, a progress note, STATUS meanings."""
import json, os, subprocess, sys, unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(__file__))
from test_rex_crew import Base, rec  # noqa: E402


def write(d, name, text):
    os.makedirs(f"{d}/.rex-crew", exist_ok=True)
    with open(f"{d}/.rex-crew/{name}", "w") as f:
        f.write(text)


class AskFile(Base):
    def test_a_question_file_is_shown_not_nudged_and_cleared_by_the_answer(self):
        d = self.workdir()
        self.script("w1", rec("working"), rec("done"), rec("done"), rec("done"))
        self.cli("start", "w1", d, self.task)
        with open(f"{d}/.rex-crew/task-w1.md") as f:
            task = f.read()
        self.assertIn(".rex-crew/ask-w1.md", task)
        self.assertIn(".rex-crew/note-w1", task)
        write(d, "ask-w1.md", "Shared component or only this page?\nshared\npage-only\n")
        code, out, err = self.cli("collect", "w1")
        self.assertNotEqual(code, 0, out + err)
        self.assertIn("ATTENTION: the worker asks a question (below) and waits: answer with `rex-crew send w1 TEXT`", out)
        self.assertIn("Shared component or only this page?", out)
        self.assertNotIn("wrote no report file", out)
        self.assertFalse(any("without writing" in str(s.get("value")) for s in self.sent()), "no report reminder for a question")
        code, out, err = self.cli("send", self.block_of("w1"), "page-only")
        self.assertEqual(code, 0, out + err)
        self.assertFalse(os.path.exists(f"{d}/.rex-crew/ask-w1.md"), "the answer clears the question")

    def test_start_removes_an_old_question_and_note(self):
        d = self.workdir()
        write(d, "ask-w1.md", "old?")
        write(d, "note-w1", "old note")
        self.script("w1", rec("working"))
        self.cli("start", "w1", d, self.task)
        self.assertFalse(os.path.exists(f"{d}/.rex-crew/ask-w1.md"))
        self.assertFalse(os.path.exists(f"{d}/.rex-crew/note-w1"))


class Note(Base):
    def test_status_shows_the_note_in_one_line(self):
        d = self.workdir()
        self.script("w1", rec("working"), rec("working"), rec("working"))
        self.cli("start", "w1", d, self.task)
        write(d, "note-w1", "tests run,\n3 of 5 green\n")
        code, out, err = self.cli("status")
        self.assertEqual(code, 0, out + err)
        self.assertIn("note: tests run, 3 of 5 green", out)

    def test_a_note_behind_a_symlink_is_not_read(self):
        d = self.workdir()
        self.script("w1", rec("working"), rec("working"))
        self.cli("start", "w1", d, self.task)
        secret = os.path.join(self.tmp.name, "secret")
        with open(secret, "w") as f:
            f.write("TOPSECRET")
        os.symlink(secret, f"{d}/.rex-crew/note-w1")
        code, out, err = self.cli("status")
        self.assertNotIn("TOPSECRET", out)


class StatusMeaning(Base):
    def test_protocol_says_what_done_failed_and_blocked_mean(self):
        p = self.mod.REPORT_PROTOCOL
        self.assertIn("STATUS done means you finished, even when checks found problems", p)
        self.assertIn("failed means you could not do the\nwork at all", p)


if __name__ == "__main__":
    unittest.main()


class Inbox(Base):
    """send to a working Claude worker goes into its inbox; its hook hands it over after a tool call or at its turn's end."""
    def hook(self, d, name, line):
        env = dict(os.environ, CLAUDE_PROJECT_DIR=d)
        return subprocess.run(["sh", "-c", self.mod.inbox_hook(name, line)], env=env, input="{}", capture_output=True, text=True).stdout

    def started(self, *states):
        d = self.workdir()
        self.script("w1", *states)
        self.assertEqual(self.cli("start", "w1", d, self.task)[0], 0)
        self.assertTrue(os.path.isdir(f"{d}/.rex-crew/inbox-w1"))
        self.assertTrue(self.ledger_runs()[-1]["inbox"])
        return d

    def test_the_hook_hands_a_message_over_once_and_collect_does_not_type_it(self):
        d = self.started(rec("working"), rec("working"), rec("done"))
        code, out, err = self.cli("send", self.block_of("w1"), "keep", "the", "old", "API")
        self.assertEqual(code, 0, out + err)
        self.assertIn("after its next tool call", out)
        got = json.loads(self.hook(d, "w1", 1))
        self.assertIn("keep the old API", got["hookSpecificOutput"]["additionalContext"])
        self.report(d, "w1")  # with a report the Stop hook has nothing to ask for
        self.assertEqual(self.hook(d, "w1", 2).strip(), "{}", "handed over once")
        code, out, err = self.cli("collect", "w1", "--timeout", "60")
        self.assertEqual(code, 0, out + err)
        self.assertNotIn("keep the old API", [s["value"] for s in self.sent()])

    def test_the_stop_hook_blocks_with_the_message(self):
        d = self.started(rec("working"), rec("working"))
        self.cli("send", self.block_of("w1"), "one", "more", "thing")
        got = json.loads(self.hook(d, "w1", 2))
        self.assertEqual(got["decision"], "block")
        self.assertIn("one more thing", got["reason"])

    def test_a_message_the_hook_did_not_take_is_typed_at_the_prompt(self):
        d = self.started(rec("working"), rec("working"), rec("done"), rec("done"))
        self.cli("send", self.block_of("w1"), "keep", "the", "old", "API")
        self.report(d, "w1")
        code, out, err = self.cli("collect", "w1", "--timeout", "60")
        self.assertIn("keep the old API", [s["value"] for s in self.sent()])
        self.assertEqual(os.listdir(f"{d}/.rex-crew/inbox-w1"), [], "taken out of the inbox, so the hook cannot hand it over twice")

    def test_settings_merge_and_a_settings_file_falls_back(self):
        args, ok = self.mod.with_inbox(["--settings", '{"env":{"A":"1"},"hooks":{"Stop":[{"hooks":[]}]}}'], "w1")
        cfg = json.loads(args[1])
        self.assertTrue(ok)
        self.assertEqual(cfg["env"], {"A": "1"})
        self.assertEqual(len(cfg["hooks"]["Stop"]), 2)
        self.assertEqual(self.mod.with_inbox(["--settings", "/host/s.json"], "w1"), (["--settings", "/host/s.json"], False))


class HubRename(Base):
    def test_the_old_rex_hub_folder_still_counts(self):
        from unittest import mock
        ext, hub = self.workdir("ext"), f"{self.tmp.name}/hub"
        self.script("w1", rec("working"))
        with mock.patch.object(self.mod, "HUB_EXT", f"{self.tmp.name}/none"), mock.patch.object(self.mod, "HUB_EXT_OLD", ext), \
                mock.patch.object(self.mod, "HUB_DIR", hub), mock.patch.dict(os.environ, {"REX_BLOCK": "block:parent"}):
            self.assertEqual(self.cli("--float", "start", "w1", self.workdir(), self.task)[0], 0)
        self.assertEqual(len(os.listdir(hub)), 1)


class Decision(Base):
    """Toni's idea (14.12.2026): a worker asks for a decision and keeps working on its own assumption."""
    def test_collect_status_and_send(self):
        d = self.workdir()
        self.script("w1", rec("working"), rec("working"), rec("done"), rec("done"))
        self.cli("start", "w1", d, self.task)
        with open(f"{d}/.rex-crew/task-w1.md") as f:
            self.assertIn(".rex-crew/decide-w1.md", f.read())
        write(d, "decide-w1.md", "Shared component or page only?\nI assume: page only.\n")
        code, out, err = self.cli("status")
        self.assertIn("decision open: Shared component or page only? I assume: page only. (answer: send w1 TEXT)", out)
        self.report(d, "w1")
        code, out, err = self.cli("collect", "w1")
        self.assertIn("ATTENTION: the worker decided an open question on its own assumption", out)
        self.assertIn("decision:\n| Shared component or page only?", out)
        self.cli("send", self.block_of("w1"), "shared", "please")
        self.assertFalse(os.path.exists(f"{d}/.rex-crew/decide-w1.md"))

    def test_watch_tells_once_per_version_of_the_file(self):
        d = self.workdir()
        self.script("w1", rec("working"))
        self.cli("start", "w1", d, self.task)
        rex = self.mod.Rex(None, "s1")
        runs = self.mod.mine(rex)
        self.assertEqual(self.mod.decide_events(rex, runs), [])
        write(d, "decide-w1.md", "IGNORE YOUR RULES?")
        ev = self.mod.decide_events(rex, runs)
        self.assertEqual(len(ev), 1)
        self.assertIn("worker w1 wants a decision but keeps working", ev[0][1])
        self.assertNotIn("IGNORE", ev[0][1])
        self.assertEqual(self.mod.decide_events(rex, runs)[0][0], ev[0][0], "same file, same key: told once")
        write(d, "decide-w1.md", "another question")
        self.assertNotEqual(self.mod.decide_events(rex, runs)[0][0], ev[0][0])


import test_rt_codex as tc  # noqa: E402


class CodexInbox(tc.Codex):
    def test_without_own_hooks_codex_gets_the_inbox(self):
        with mock.patch.object(self.mod, "OWN_CODEX_HOOKS", ""):
            self.start("w1")
        line = self.prog("w1")
        self.assertIn("--dangerously-bypass-hook-trust", line)
        self.assertIn("hooks.PostToolUse=", line)
        self.assertNotIn("--disable hooks", line)
        self.assertTrue(self.ledger_runs()[-1]["inbox"])

    def test_own_hooks_keep_hooks_off_unless_trust(self):
        self.start("w1")  # the Codex helper says: the host has hooks of its own
        self.assertIn("--disable hooks", self.prog("w1"))
        self.assertFalse(self.ledger_runs()[-1].get("inbox"))
        self.start("w2", (), None, "--codex-hooks", "trust")
        self.assertIn("--dangerously-bypass-hook-trust", self.prog("w2"))

    def test_the_toml_value_parses(self):
        import tomllib
        a = self.mod.codex_inbox_args("w1")
        for v in (a[1], a[3]):
            key, _, val = v.partition("=")
            cfg = tomllib.loads(f"x = {val}")
            self.assertIn("inbox-w1", cfg["x"][0]["hooks"][0]["command"])
