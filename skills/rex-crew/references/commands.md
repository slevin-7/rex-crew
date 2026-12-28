# Other commands

`$here` is the `scripts/` directory of this skill, as in SKILL.md.

| Command | |
|---|---|
| `status [BLOCK] [--full] [--all]` | Every reporting pane: state, label, block, open question (cut at 100 characters, and the cut is said; `BLOCK` or `--full` print the whole prompt on `|` lines), plus `waiting 35m00s` for a blocked worker, `screen unchanged ...` for a working one whose screen has not moved, and the worker's progress `note: ...`. |
| `sh COMMAND` | Run one shell command on the host and print its output: git, a build, a look at a file. |
| `runs [--all]` | The ledger: workers started in this session (all sessions when none is set), with state, block, session and age. Stored in `REX_CREW_STATE` (default `~/.local/state/rex-crew/runs.json`); a corrupt file is kept as `runs.json.corrupt-<time>`. |
| `screen BLOCK [LINES]` | The visible end of a pane (no scrollback: long answers belong in the report file). |
| `close BLOCK` | Close a worker's pane. `run` closes it itself unless `--keep`. |
| `--no-commit` (on `start`/`run`) | You commit yourself: the worker is told not to, and its uncommitted changes do not make it `unclean`. |
| `watch [--to BLOCK] [--interval SECS] [--timeout SECS] [--until-idle] [--continue-after-limit] [--log GLOB --match REGEX]` | In the background: a message into your Claude Code conversation whenever a worker finishes or waits, and one when watch itself stops (`watch.md`). |
| `roles [ROLE]` | The roles a worker can take, or one role's file. |
| `review NAME [--by-risk] [--role R[,R2...]] [--agent A] [--base REF] [--as NAME]` | A fresh read-only reviewer on a finished worker's branch, or one per role (`review.md`). |
| `fix NAME [--role R] [--agent A] [--verify CMD] [--as NAME] [--extra TEXT\|FILE]` | A fixer in the worker's checkout on the failed reviews of its current tip; refused while a review still runs or when none failed. |
| `--float` (global, or `REX_CREW_FLOAT=1`) | Workers open as minimized floating panes in the session's active tab instead of new tabs; local ones also show in rex-sidecar's HUB box when rex-flow (formerly rex-hub) is installed. |
| `session LABEL` | The id of the session with that label on the host, created if missing. |
| `doctor` | Is the host ready: claude (and codex) on its PATH, Rex's Claude Code hook installed, Rex's resume rule for claude in force. Then, per live worker, whether it comes back after a Rex server restart (and why not). Exit 1 if anything is not. Run it once per new host. |

After a Rex server restart, a Claude Code worker comes back in its pane, in the same conversation, with the flags Rex's rule keeps (Rex's own hook reports it; nothing in rex-crew does). The task prompt is not sent again. Codex workers come back as a plain shell. If a worker's pane comes back under a new id, `collect` follows the one pane labelled with the worker's NAME that no ledger entry knows (and says so); with two such panes it reports `gone` rather than guess. Not checked on a real restart yet; `status --all` and `strays` show what is there.

Bug reports: `rex-crew --version`, and `touch ~/.local/state/rex-crew/debug.log` (next to `REX_CREW_STATE`) logs every rex call until the file is removed.
