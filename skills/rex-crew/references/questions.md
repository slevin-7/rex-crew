# When a worker needs you

`$here` is the `scripts/` directory of this skill, as in SKILL.md.

## Approve, deny, send

```sh
"$here/rex-crew" approve BLOCK --match 'make deploy'   # the one-time Yes on screen (never a lasting one; none offered: a person decides), only if the prompt still matches; always give --match, the worker may have moved on
"$here/rex-crew" deny BLOCK                                  # Escape; then `send` what to do instead
"$here/rex-crew" send BLOCK "Use the staging database."      # at its prompt: typed now; working: Claude reads it after its next tool call
# BLOCK may also be the worker's name (newest run of this session), for send, approve, answer, deny, screen, status and close
"$here/rex-crew" send 'rspiel-*' "Your assumption fits."     # a quoted name pattern: the same message to every open worker it matches
"$here/rex-crew" collect --policy policy.json               # then wait again: verify and report as before
```

`send`, `approve`, `answer`, `deny` and `close` act only on panes rex-crew started in this session (a pane the user names
explicitly takes `--force`). `send` to a worker that reports `working` queues the message (exit 0, `queued:`): a running
`collect` or `watch` types it when the worker reaches its prompt, all queued messages as one, and the worker goes on with
it as its next turn; with neither running it waits. A queued message that cannot be typed then stays queued and `collect`
says so (ATTENTION); one for a worker whose pane has been closed meanwhile is dropped and said once. A Claude Code worker gets a queued message sooner: rex-crew starts it with two hooks (merged into its
inline `--settings`; a `--settings` file on the host turns this off), and `send` also puts the message into
`.rex-crew/inbox-NAME/`. The worker reads it after its next tool call, or at the end of its turn, which it then goes on
with. What the hooks did not hand over is typed at the prompt as before, never twice. An interactive Codex worker gets the
same two hooks as `-c hooks.…` overrides with `--dangerously-bypass-hook-trust` (Codex skips hooks nobody reviewed), but only
when the host has no Codex hooks of its own (`$CODEX_HOME/hooks.json`, `[hooks…]` in its `config.toml`, or a `.codex/` in DIR):
the bypass would run those unreviewed too. `--codex-hooks trust` says they may run, and the inbox comes anyway. Otherwise,
and with `--codex-exec`, Codex workers only queue. `send` refuses, and says why:
- a worker whose agent has exited although its pane still reports `idle` (a shell would get the text): exit 5;
- a message that starts with `!` (a shell command), a digit (Claude Code's survey takes it as a rating) or a slash command that
  widens permissions (`/permissions`, `/add-dir`, ...): exit 6, reword it;
- a pane with a dialog on screen although it reports `idle`: exit 2, look with `screen`;
- and it presses Return only once the input box shows the text (otherwise exit 2: the text is typed, not submitted).

**Emergency stop:** while a file `stop` lies next to the ledger (`~/.local/state/rex-crew/stop` by default), nothing is
typed, approved or started (exit 2); `deny`, `close`, `collect` without keys and `watch` still work. Only a person removes it.

Approve only what the user's request covers; deleting, pushing, credentials, anything outside the task directory: ask the user first. `kind` is `permission`, `question`, `auth`, or `startup` (a dialog before the agent runs).

## A worker's own questions

```sh
"$here/rex-crew" answer BLOCK 2                    # pick option 2 of the question it asked
"$here/rex-crew" answer BLOCK "Use the staging DB"  # or type a free-text answer
"$here/rex-crew" answer BLOCK --text 2024         # free text that is only digits (without --text, digits pick that option)
```

Then `collect` again. `needs you (question): ...` shows the question and its options, followed by the exact `approve`/`deny`/`answer` lines to copy
(with `-S`/`-s` filled in). For a permission prompt the `approve` line carries `--match` for exactly that prompt, so it presses Yes only if the prompt is still the one shown;
a prompt with control characters or several lines gets no `--match`: read `screen BLOCK` first. Control characters in worker text are printed as `?`.

A worker that asks in plain text and ends its turn (Codex has no question dialog; Claude Code sometimes does the same) reports `done`, not `blocked`.
If it wrote no report and its last words end with a question, `collect` says so in an `ATTENTION:` line and prints the question on `|` lines
(`worker_question` in `--json`); `watch` says the worker "may wait for you". Answer with `send NAME "..."`, then `collect` again.
Every task now tells the worker to ask this way on purpose: it writes the question and its choices to `.rex-crew/ask-NAME.md` and ends its turn.
`collect` prints that file as the question (`ATTENTION: the worker asks a question ...`, no report reminder), `watch` says the worker
"asks you a question", and the `send` that answers it removes the file. While it works, a worker may keep one line of progress in
`.rex-crew/note-NAME`: `status` shows it as `note: ...` (`worker_note` in `--json`); it wakes nobody.
A worker that can go on under an assumption does not stop for a decision. Most it takes itself and names in OPEN; only a
choice the task leaves open that is costly to undo or changes what others rely on (stored data, an interface, security,
scope) it also writes, with its assumption and the other choices, to `.rex-crew/decide-NAME.md`, and keeps working.
`--decisions report` (plan key `decisions`) turns the file off: every such decision goes only into the report's OPEN. `watch` looks for such files once a minute (one host call for
all workers) and says "wants a decision but keeps working"; `status` shows `decision open: ...` (the whole text with `BLOCK`
or `--full`, `worker_decision` in `--json`). Your `send` reaches the worker mid-turn through its inbox, and removes the file
(any message counts as the answer). A decision still open when the turn ends comes back from `collect` under ATTENTION.
STATUS `done` means the worker finished, even when its checks found problems (they are in `OPEN`); `failed` means it could not do the work at all.
A turn that ends while Claude Code's footer shows the worker's own background job (`1 shell`, `1 monitor`) is not the end: Claude Code starts its next turn when the job ends,
so `collect` keeps waiting ("waits on its own background job") and `watch` stays quiet. A worker that stopped at the usage limit gets an `ATTENTION:` line with the reset time
(`watch`: "finished its turn at the usage limit"); after the reset, `send NAME continue`.
A message longer than 800 bytes or with a line break goes in as one bracketed paste, so the agent takes it whole.
