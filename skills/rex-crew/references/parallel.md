# Several workers, and resuming

`$here` is the `scripts/` directory of this skill, as in SKILL.md.

## Several workers at once

One worker per directory. Give each its own checkout, start them all, then collect:

```sh
A=$("$here/rex-crew" checkout api  /abs/repo --copy .env.example)   # git worktree on branch crew/api; prints its path
B=$("$here/rex-crew" checkout docs /abs/repo)
"$here/rex-crew" start api  "$A" api.md  --verify 'npm test' --trust -- --permission-mode acceptEdits
"$here/rex-crew" start docs "$B" docs.md --trust -- --permission-mode acceptEdits
"$here/rex-crew" collect --policy policy.json      # prints each report as its worker ends
"$here/rex-crew" collect --policy policy.json --brief   # essentials only (also `run --brief`)
```

A worker that needs you is printed with its block id in the header, for every such worker at once; use that id for the commands below:

```text
== docs   state: blocked   12s   block: b7
needs you (permission): Bash: make deploy
```

A worker that waits for you is not busy: `collect` (also `--brief`) prints `waiting: 35m00s on this prompt` under `needs you`, and a `LONG WAIT` line once the prompt has been open longer than `--waiting-after SECS` (default 120); `runs` shows `waiting ...` for a blocked worker. A `working` worker whose screen did not change for `--stalled-after SECS` (default 600) is named in `still working: NAME (screen unchanged ...)`: look at it with `screen`. Both options also exist on `run`.

`collect` exits 0 when every worker is done, and 2 when any needs you (2 wins over every other code, also over an error); it names the workers still running and then exits at least 3, even when another result was unclean. A report is printed once: a later `collect` says `no open workers`, and `runs` shows what finished.

Before handing back it presses routine keys for the other workers for up to about 12 s more, but nobody presses keys after it exits:
answer, then run `collect` again at once. If a host call fails for one worker, only that worker is reported (exit 4); `collect NAME` again. A host that does not answer within `REX_CREW_TIMEOUT` seconds (default 120) is an error that names it, not a hang. Text for `send` and `sh` may start with a dash. Two `collect` processes report a worker only once.
`strays` lists panes of the session that no ledger entry knows, which a `start` killed between opening the pane and writing the ledger leaves behind. Panes that a start of the last 10 minutes claimed by NAME are adopted (`--adopt`: they become open workers, `collect` them as usual) or closed (`--close`); any other pane is only listed, never touched. A `--verify` command prints nothing but its own output.
An unclean result is printed as `state: unclean`. A worker counts as finished after two `idle` looks in a row. Run `collect` in the background when you have other work.

`--brief` prints per worker the header, every `ATTENTION:` line, the git and verify lines and only the report's CHANGED and OPEN sections (capped; a missing
section is said so, never left out silently), then a tally such as `3 done, 1 unclean, 1 needs you`. Exit codes are unchanged.
**Cheap subagents, and an advisor** (on `start`, `run`, and as plan keys `"subagent_model"`, `"advisor"` in `fanout`):
`--subagent-model haiku` lets the worker open subagents, but every one runs on that model (forced: the worker cannot pick a bigger one)
and none opens subagents of its own. `--advisor opus` lets the worker ask a stronger model for advice mid-task (Claude Code's advisor),
so the worker itself can run on a cheaper model, e.g. `-- --model sonnet`. Together: `--subagent-model haiku --advisor opus -- --model sonnet`.
The advisor must be at least as capable as the worker's model; Claude Code refuses to start otherwise.
For claude, `--subagent-model` goes in as `--settings` (it beats an `env` block in the host's `~/.claude/settings.json`); your own inline `--settings` JSON is merged with it, a `--settings` file is refused (exit 6).
Codex: `--subagent-model` sets Codex's default subagent model at low reasoning effort (`agents.default_subagent_model`); a spawn that names
its own model still wins, and Codex has no depth limit and no advisor (`--advisor` exits 6).

`--preamble FILE` on `start`, `run` and `fanout` (plan key `"preamble"`, relative to the plan; the option wins) appends your standing instructions to every task
before the report protocol; a missing or empty file exits 6 before anything starts. The protocol already tells workers that plain reads (`git status`,
`grep -n`, `sed -n`) pass and `sh -c`, `<( )`, `$( )`, env prefixes and other redirects wait for a human: your policy still decides what passes.
`checkout` accepts a relative repo path (resolved on the host); `--copy` brings untracked files a fresh worktree lacks. Parallel workers do not know about each other's changes: merge them with `integrate` (`fanout.md`) and verify the merged result.

## Resuming in a new conversation

You do not know the session, so start with `runs` (it needs none). Columns: `state  name  started  host  dir  block  session  age` ("local" is this machine).
Then set the address from the row and continue: `export REX_CREW_HOST=HOST REX_CREW_SESSION=SESSION` (or pass `-S HOST -s SESSION` to every command).
With a session set, `runs` and `collect` show only that session; if it is empty but live workers exist elsewhere they print the `-S/-s` flags to reach them.
Then: `status` (what each pane shows now), `collect --policy policy.json` (reports each finished worker once, prints each waiting one with copyable
`approve`/`answer` lines), `screen BLOCK` and `send BLOCK "write the report"` for an `unclean` one, then `collect NAME`.
`gone` is final for the pane: read its `git` and report, then integrate or restart. To restart it with what it left,
`rex-crew salvage NAME` starts a replacement (same NAME, checkout and branch) briefed with the task, commits, diff, last report and transcript tail, all quoted as data; the old run becomes `replaced`; a stuck worker with an open pane needs `--close`; after 3 salvages of one task it refuses. When all are `done`/`gone`, `integrate`, remove the checkouts
and check that `status` lists nothing and `runs` shows no live worker. `tests/walkthrough_resume.sh` and `tests/walkthrough_lessons.sh` play this against the fake host.
