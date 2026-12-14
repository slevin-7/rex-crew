"""0.7 (ideas from Orca's orchestration): a question file instead of a dialog, a progress note, STATUS meanings."""
import os, sys, unittest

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
