# rex-crew

![rex-crew: a planner pane sends tasks to worker panes in Rex and gets their reports back](docs/banner.svg)

Plan on one machine, build on another. `rex-crew` lets a coding agent (or you) hand tasks to Claude Code or Codex
workers running in [Rex](https://www.superlogical.com/rex) panes, on this machine or on any Rex host, and get
back a short, checkable result instead of a screen to read.

```sh
rex-crew -S buildbox -s "$SESSION" run fix-retry /Users/me/code/app task.md \
  --role builder --policy policy.json --verify 'npm test'
```

```text
== fix-retry   state: done   184s
auto-approved (3): Bash: git status | Bash: npm test | Bash: git commit -m ...
git: 4be2c1a retry: back off on 429 · branch main · dirty 0 · untracked 0
tokens: 41k fresh · claude-sonnet-5-5 39k in + 610k cached, 2k out · subagents claude-haiku-5-5 6k in + 40k cached, 1k out
verify: exit 0
report:
| STATUS: done
| CHANGED: src/retry.ts: waits and retries on 429 instead of failing
| VERIFIED: npm test -> 212 passed; did NOT run the e2e suite
...
```

## What it does

**Delegate and get a report back.** One call puts a task file on the host, starts the worker, waits on the
worker's own Rex status, and returns its report (`STATUS`, `CHANGED`, `VERIFIED`, `COMMIT`, `OPEN`, `NEXT`, `LEARNED`), the
last commit, whether the tree is dirty, and the exit status of your `--verify` command. "Done" is never taken on
trust: a missing report, a failed verify or uncommitted files make the result `unclean` (with `--no-commit` the planner commits, and uncommitted files are expected).
A worker that needs a decision writes its question to a file and ends its turn instead of guessing; `collect` and `watch`
pass it on, and your `send` answers it. A decision it can make on an assumption does not stop it: it writes the question
down and keeps working, `watch` tells you, and your answer reaches it mid-turn. A one-line progress note it may keep shows
in `status` without waking anyone.

**Roles.** `--role reviewer` gives a worker standing instructions plus its agent, model and budget, so the task file
only says what is specific to this task. Twelve roles ship (`builder`, `explorer`, `reviewer`, `security`, `tester`,
six focused reviewers and a `fixer`), and your own go in `~/.config/rex-crew/roles/`. See [Roles](#roles).

**A review gate before merging.** `rex-crew review NAME` starts a fresh, read-only reviewer on a finished worker's
branch, in a new pane every time. `--role quality,testing,critical` starts one focused reviewer per role side by side,
and `rex-crew fix NAME` starts a fixer on the findings of the reviews that failed. `integrate --require-review` merges
only branches whose current tip passed every role that reviewed it. `review NAME --by-risk` picks by the changed paths:
no reviewer for docs and tests whose verify passed, a stronger model for auth, secrets, migrations or deletion, the normal
reviewer for the rest.

**Token control.** Every report says what the worker used, per model: main turns, subagents and advisor calls.
`--subagent-model haiku` lets workers open subagents that cost little. `--advisor opus` lets a cheaper worker
model ask a stronger one. `--budget 30m` or `--budget 500k` tells a worker to wrap up, and closes it if it does not.
The report also says how full the worker's context is, and warns from 85 % on.

**No bypassed permissions.** Workers run in `acceptEdits` or stricter; `start` refuses `--dangerously-skip-permissions` and `bypassPermissions` for Claude Code (exit 6). A prompt is answered only when a policy file
you wrote covers it. It is re-read right before the key press and gets a one-time Yes. Everything else comes
back to the orchestrator as text, with the command that answers it.

**Many workers at once.** `fanout` gives each task of a plan its own git worktree and worker, all or nothing.
`integrate` merges the branches back one at a time, with a verify after each merge. A plan whose workers name
`"after"` or `"files"` runs in waves: each call starts only the workers whose predecessors are merged.

**Out of the way.** `--float` opens workers as minimized floating panes in your tab instead of new tabs. With
[rex-sidecar](https://github.com/evgeny-golubev/rex-extensions) and rex-flow (formerly rex-hub) loaded, local floating workers show in
the sidecar's HUB box.

**Told, not polled.** `rex-crew watch`, run in the background from the orchestrator's Claude Code shell, writes
one message into that conversation when a worker finishes, waits or fails. With `--continue-after-limit`, a worker
that stopped at the usage limit is told to continue once the limit has reset. It also says when a host stops
answering and when a worker's program ends (a crash, a turn that started and never ended, is told apart from a normal end),
when two workers of one repository change the same file, and it restarts itself after a `git pull` of rex-crew. A worker
whose turn ends without a report is asked once by its Stop hook and then marked `incomplete`; `collect` then shows the end
of its last message.

**Other machines.** `-S HOST` is any label from `rex hosts`. Nothing has to be installed on the host besides the
agent: tasks, reports and checks travel through Rex.

## Requirements

- Rex with the `rex` CLI, and a Rex host for remote work (`rex hosts`)
- Claude Code, and/or the Codex CLI for `--agent codex`, on the machine that runs workers, in a version that reports its status to Rex, and logged in there
- Python 3.9 or later on the orchestrating machine; `sh`, `base64` and `git` on the host, `python3` there for token counts

Tested with Claude Code 2.1.332 and codex-cli 0.172.0 on macOS hosts, and with a Linux host, orchestrating from a Mac.
Rex is in beta: commands may change.

### Guards

- **Guards on every key.** `send` types only into a worker pane it started itself (`--force` for one the user names), only while
  the agent is still the program in front (not a shell left behind with a stale `idle`), never a message the agent would
  take as something else (`!…`, a leading digit, `/permissions`), never into a dialog, never on top of text someone is
  typing in the pane, and presses Return only once the input box shows the text. A file `stop` next to the ledger stops
  all typing, approving and starting.
- **Resting workers.** Claude Code reports `working` while background shells or monitors of its own run, even after its
  turn ended at an empty prompt. rex-crew tells the two apart: such a worker can be sent a message, and `collect` says it
  waits on its own job.
- **Watch's socket.** The messaging socket's line format is not documented by Claude Code (taken from 2.1.331): check it after an update.

## Install

As a Claude Code plugin (Claude Code 2.1.275 or later), for the skill only; it runs the CLI from inside the plugin:

```
/plugin install rex-crew --marketplace slevin-7/rex-crew
```

Or from a clone, which also puts `rex-crew` on your PATH:

```sh
git clone https://github.com/slevin-7/rex-crew ~/src/rex-crew
~/src/rex-crew/install.sh          # links the CLI into ~/.local/bin and the skill into ~/.claude/skills
```

Nothing is copied; `install.sh --uninstall` removes the two links. Agents then find the skill as `rex-crew`.
On each new host, run `rex-crew -S HOST -s SESSION doctor` once: it checks the agents, Rex's Claude Code hook and
Rex's resume rule, and says which live workers come back after a Rex server restart.
For a bug report, include `rex-crew --version` and the lines of `~/.local/state/rex-crew/debug.log`: it logs every rex
call while the file exists (`touch` it to start, remove it to stop).

## A typical run

```sh
export REX_CREW_HOST=buildbox
export REX_CREW_SESSION=$(rex-crew session my-task)     # creates the session on the host if missing

rex-crew run where /abs/repo question.md --role explorer --brief    # haiku, read-only: a cheap answer with path:line evidence
rex-crew fanout plan.json                                         # one worktree and one builder per task
rex-crew collect --policy policy.json --brief                     # each report as it ends; exit 2 when one needs you
rex-crew review api                                               # a fresh reviewer on crew/api, VERDICT pass or fail
rex-crew collect api-rv
rex-crew integrate /abs/repo api docs --require-review --verify 'npm test'
```

## Roles

```sh
rex-crew roles               # name, agent, model, budget, what it is for
rex-crew roles reviewer      # the whole role file
```

| Role | Agent and model | For |
|---|---|---|
| `builder` | claude, sonnet, haiku subagents | building one change end to end, with a test, committed |
| `explorer` | claude, haiku, read-only, 15m | answering a question about a codebase, each fact with `path:line` |
| `reviewer` | claude, sonnet, read-only, 30m | a fresh review of a branch, ending in `VERDICT: pass` or `fail` |
| `security` | claude, sonnet, read-only, 30m | a security review with the same verdict line |
| `tester` | claude, sonnet, haiku subagents | tests that fail without the change, and a green suite |
| `quality` | claude, sonnet, read-only, 30m | review for bugs and security holes only |
| `testing` | claude, sonnet, read-only, 30m | review of the tests only: coverage and fake tests |
| `simplification` | claude, sonnet, read-only, 30m | review for needless complexity, with the simpler version |
| `documentation` | claude, sonnet, read-only, 30m | review of the docs the change needs |
| `smells` | claude, sonnet, read-only, 30m | review for consistency with the project and code smells |
| `critical` | claude, sonnet, read-only, 30m | review for breaking problems only, no style |
| `fixer` | claude, sonnet | checks review findings against the code, fixes the real ones, commits |

The focused reviewers end in the same `VERDICT` line as `reviewer`; their checklists follow the focus lists of
[rex-flow](https://github.com/evgeny-golubev/rex-extensions/tree/main/plugins/rex-flow).

A role file is a few settings between `---` lines, then the instructions:

```markdown
---
description: reviews migrations only
agent: claude            # or codex
model: opus
subagent_model: haiku
advisor: opus
budget: 20m              # or a token count: 500k, 2M
read_only: true          # a commit or uncommitted file afterwards is flagged
---
You review database migrations ...
```

The instructions go before the task, and the command line always beats the role (`--role reviewer --agent codex`
is a Codex reviewer; the role's models are for its own agent, so that one runs on Codex's default model). Put yours in `~/.config/rex-crew/roles/NAME.md`; one with a shipped role's name replaces it.
In a `fanout` plan, `"role"` and `"budget"` work at the top level and per worker.

A start that costs more than its role (model, subagent model, advisor, effort) says so
(`role builder: sonnet/medium, you forced opus/high`), and `runs` shows it, with your `--why TEXT` if you gave one.

`read_only` is checked, not enforced: the worker could still write, but the result says so. `review` always uses a
read-only role and records the reviewed commit, so a review of an older tip does not let a newer one through.

## Spending fewer tokens

The orchestrator's context is the expensive part: everything it reads stays there. What helps, in the order it pays off:

1. **Let roles carry the boilerplate.** A task file then needs three lines: what, where, how to check.
2. **Ask an explorer instead of reading code yourself.** A haiku worker that answers in 20 lines with `path:line`
   evidence is far cheaper than the orchestrator opening ten files.
3. **Read `--brief`.** Only CHANGED and OPEN of each report, capped, and a one-line tally. Read the full report when one is unclean.
4. **Measure.** The `tokens:` line shows where the spend is: a worker on opus that only moved files, subagents that
   should have been haiku, a reviewer that read the whole repository.
5. **Cap runaway workers.** `--budget` stops a worker that loops before it costs an hour.
6. **Review with the other agent.** `review NAME --agent codex --as NAME-cx` for a second opinion with no shared blind spots.
7. **Set the effort per role.** `effort: low` for an explorer, `high` for reviews (`--effort` on the command line wins).
8. **Fewer workers.** One for a fact, 2 to 4 for a comparison, more than 10 only for large work; `fanout --max-workers` caps it.
9. **Keep the cache warm on long workers.** `--cache-ttl 1h` for a worker that pauses for minutes (cache writes cost more).

## Gates: plan, verify, review

- `--plan-first`: the worker shows its plan and waits; `collect` returns `needs you (plan)` with one `answer BLOCK N`
  line per option. No policy approves a plan.
- `--verify CMD`: a failed check goes back to the worker with its output, at most `--verify-rounds` times (default 2).
- `run ... --review reviewer`: after a clean build, fresh reviewers; a fail gets the fixer and another review, at most 3 rounds.
- `LEARNED:` in every report: lessons the worker proposes for its role; you decide what goes into the role file.
- In a plan, `"after": ["a"]` hands a's report to the next worker as well as a's merged code.

## All commands

```sh
export REX_CREW_HOST=buildbox
export REX_CREW_SESSION=$(rex-crew session my-task)     # creates the session on the host if missing

rex-crew run NAME /abs/dir task.md [--role R] [--budget B] [--policy F] [--verify CMD] [--verify-timeout SEC] [--trust] [--keep] [--no-commit] [--why TEXT] [--effort low..max] [--plan-first] [--verify-rounds N] [--cache-ttl 5m|1h] [--review ROLES] [--preamble F] [--brief] [--agent claude|codex] [--codex-exec] [--codex-hooks skip|trust] [--subagent-model M] [--advisor M] [-- AGENT_ARGS]

# several at once: one checkout each, start all, collect
A=$(rex-crew checkout api /abs/repo --copy .env.example)   # git worktree on branch crew/api
rex-crew start api "$A" api.md --verify 'npm test' --trust -- --permission-mode acceptEdits
rex-crew collect --policy policy.json   # reports each worker as it ends; exits 2 when one needs you (add `--json` for one JSON object per worker)
rex-crew collect --brief                # per worker: header, ATTENTION, git, verify, only CHANGED and OPEN; ends with "3 done, 1 unclean, 1 needs you"

# or from one plan file: all checkouts and workers, or nothing; then merge the branches back
rex-crew fanout plan.json [--preamble F]
rex-crew integrate /abs/repo api docs --verify 'npm test' [--verify-timeout SEC] [--require-review]
rex-crew review api [--by-risk] [--role security] [--agent codex] [--base REF] [--as NAME]   # a fresh read-only reviewer on a finished worker's branch
rex-crew review api --role quality,testing,critical   # one focused reviewer per role, side by side (named api-quality, ...)
rex-crew salvage api [--close]                       # a replacement for a dead or stuck worker, on its checkout and branch (max 3)
rex-crew watch --drive plan.json [--max-workers N]    # the fanout, collect, integrate loop on autopilot; stops at anything odd, never pushes
rex-crew fix api [--verify CMD] [--extra TEXT|FILE]   # a fixer on the failed reviews of api's current tip; then review again
rex-crew --float run NAME /abs/dir task.md            # the worker opens as a minimized floating pane in your tab (or REX_CREW_FLOAT=1)
rex-crew roles [ROLE]

rex-crew approve BLOCK --match RE    # one-time Yes to the open prompt
rex-crew deny BLOCK
rex-crew answer BLOCK 2              # answer a worker's own question: option number or free text
rex-crew answer BLOCK --text 2024    # free text that is only digits (plain digits press that option number)
rex-crew send 'review-*' "text"      # the same message to every open worker whose name matches
rex-crew send BLOCK "text"           # at its prompt: typed now; working: Claude (and Codex, see references/questions.md) gets it after its next tool call (a hook), else collect or watch types it at its prompt
rex-crew sh 'git -C /abs/repo log --oneline -3'   # any shell command on the host
rex-crew feedback TEXT               # note feedback on rex-crew (version, date, host) in ~/.local/state/rex-crew/feedback.md
rex-crew runs                        # ledger of started workers, kept on disk across conversations; works without a session:
                                     # then it lists every session, with columns state name started host dir block session age
# The ledger is ~/.local/state/rex-crew/runs.json (override: REX_CREW_STATE). An unreadable file is moved aside as
# runs.json.corrupt-<time>, never overwritten (the newest 5 are kept, older ones are removed); a rex call that gets no answer
# within REX_CREW_TIMEOUT seconds (default 120) stops with an error naming the host, and a `start` that failed half way closes its pane; a state path that cannot be written stops `start` before any pane opens.
rex-crew status [BLOCK] [--full]    # every reporting pane: state, open question, the worker's progress note; BLOCK or --full print the whole prompt; blocked: how long it waits
rex-crew watch [--until-idle] [--continue-after-limit] # in the background from Claude Code: a message into its conversation whenever a worker finishes or waits, and when watch stops
rex-crew watch --log '~/logs/*.log' --match 'failed|merged'   # ... and new matching lines of these files
rex-crew collect --waiting-after 120 --stalled-after 600   # LONG WAIT line for a prompt open that long; names a worker whose screen did not change (also on run)
rex-crew strays [--adopt | --close]  # panes no ledger entry knows (a start killed half way): list; adopt or close those a recent start claimed
```

`fanout` reads a plan like this (`"claude_args"` is the older name of `"agent_args"`; a plan may also set `"agent"` and `"codex_hooks"`, and a worker `"agent"` and `"agent_args"`: see "Codex workers"); it refuses the whole plan (exit 6) before creating anything if a name, path, task or option is invalid
(including a misspelled key), and removes what it created if a later step fails:

```jsonc
{ "repo": "/abs/repo", "base": "main", "copy": [".env.example"],
  "claude_args": ["--permission-mode", "acceptEdits"], "verify": "npm test", "trust": true,
  "workers": [ { "name": "api", "task_file": "api.md" },
               { "name": "docs", "task": "Document the /v2 endpoints in docs/api.md. Do not touch src/." } ] }
```

**Waves.** A worker may name `"after": ["api"]` (workers listed before it) and `"files": ["src/api", "docs/api.md"]` (the
paths it changes). A worker that shares a file or folder with an earlier one comes after it as well. Then `fanout`
starts only the workers whose predecessors are merged into `base` (by `integrate`, which makes a merge commit) and
prints `waiting: NAME (after ...)` for the rest. Run `collect`, `integrate`, and `fanout` with the same plan again: it
skips what is started or merged and starts the next wave from the merged `base`, and says `plan done` at the end. A
plan without either key starts every worker at once, as before.

**Autopilot.** `rex-crew watch --drive plan.json [--max-workers N]` runs that loop for you: once a wave's workers are done
it integrates them (with the plan's `verify`), starts the next wave, and queues workers beyond `--max-workers` until a
slot is free. It stops and tells you at a conflict, a failed verify, a blocked worker or a question. It never pushes.

**A worker died?** `rex-crew salvage NAME` starts a replacement of the same name in the same checkout and branch, briefed
with the original task, the commits and diff, its last report and the end of its transcript (all quoted as data).
The old run is marked `replaced`; after 3 salvages of one task it refuses and a person decides. `--close` for a stuck worker with an open pane.

**Cheap subagents, and an advisor** (on `start`, `run`, and as plan keys `"subagent_model"`, `"advisor"` in `fanout`):
`--subagent-model haiku` lets the worker open subagents, but every one runs on that model (forced: the worker cannot pick a bigger one)
and none opens subagents of its own. `--advisor opus` lets the worker ask a stronger model for advice mid-task (Claude Code's advisor),
so the worker itself can run on a cheaper model, e.g. `-- --model sonnet`. Together: `--subagent-model haiku --advisor opus -- --model sonnet`.
The advisor must be at least as capable as the worker's model; Claude Code refuses to start otherwise.
For claude, `--subagent-model` goes in as `--settings` (it beats an `env` block in the host's `~/.claude/settings.json`); your own inline `--settings` JSON is merged with it, a `--settings` file is refused (exit 6).
Codex: `--subagent-model` sets Codex's default subagent model at low reasoning effort (`agents.default_subagent_model`); a spawn that names
its own model still wins, and Codex has no depth limit and no advisor (`--advisor` exits 6).

`--budget LIMIT` (on `start` and `run`, a role setting, a plan key) is a time (`30m`, `2h`) or a count of fresh tokens
(`500k`, `2M`: input, cache writes and output; cache reads are cheap and not counted). Once it is used up, a Claude Code
worker is told once to stop and write its report, and after 5 more minutes its pane is closed; a Codex worker is closed at
once. The result then says so. A budget is only enforced while `collect` runs.

The `tokens:` line comes from the worker's own transcript on the host (Claude Code's session files for the directory,
its subagents' files and the advisor calls inside them; Codex's rollout files), counted from the worker's start. It
needs `python3` on the host and says `unknown` without one. It ends with `context 142k of 200k (71%)`: what the
latest turn sent, and the window if Codex names it or Claude Code's status line saves its input to
`~/.claude/state/statusline/SESSION.json` (the setup rex-sidecar uses); else only `context 142k`. From 85 % on, the
result says to give further work to a fresh worker.

`--float` (before the command, or `REX_CREW_FLOAT=1`) opens every worker that call starts as a minimized floating
pane in the session's active tab, through `rex do` and Rex's `session.new_layer`; open it from Rex's layer controls to
watch. Everything else works as with a tab. On this machine, when `~/.config/rex/extensions/rex-flow` (or the older `rex-hub`) exists and the
call runs inside a Rex pane, each floating worker also gets a run file in `~/.config/rex/state/hub/`, so rex-sidecar
shows it in that pane's HUB box with its state; rex-flow deletes such files 7 days after the worker ended.

`--preamble FILE` (on `start`, `run`, `fanout`; in a plan: `"preamble": "file.md"`, relative to the plan, the option wins) appends your standing
instructions to every task, just before the report protocol. The file must exist and not be empty, or nothing is started (exit 6). The protocol itself
tells workers which read commands pass without waiting (plain `git status`, `grep`, `sed -n`) and which do not (`sh -c`, `<( )`, `$( )`, env prefixes).

Waiting is visible: for a blocked worker `collect` (also `--brief`) prints `waiting: 35m00s on this prompt` and, past `--waiting-after` seconds (default 120), a `LONG WAIT` line; `status` and `runs` show `waiting 35m00s` too. The clock starts at the worker's own `updated_at` when that is a plausible time (never before the turn started, never in the future), else at the first look; an answer, `approve` or `deny` resets it. A `working` worker whose screen (spinner and counter lines ignored) has not changed for `--stalled-after` seconds (default 600) is named in `still working:` and in `runs`; `status` shows it from 60 s on. `status` cuts a prompt at 100 characters and says so; `status BLOCK` or `status --full` print the whole prompt on `|` lines, so `approve --match` patterns can be judged.

`--brief` shortens what `collect` and `run` print and leaves exit codes alone: a section missing from a report is said so
(`OPEN: (missing from the report ...)`), a long section is cut with a count of the lines left out. The default output is unchanged. A question
(`needs you`) is followed by the commands that answer it: `approve BLOCK --match '^...\Z'` (presses Yes only if exactly that prompt is still open), `deny`, or `answer`.
Control characters in a worker's text (ESC, a lone CR) are shown as `?`, and its text cannot start a new line of the output.

`integrate` merges `crew/api`, `crew/docs` into the branch REPO has checked out, one at a time, and prints per branch `merged`, `conflict:` with the
files, `merge failed`, `verify failed` (that merge is undone) or `nothing to merge` (already merged, or the worker committed nothing). It stops at the first conflict or
failed verify with a clean tree (exit 1). The merge is committed only after the verify passed, and files the verify leaves in the tree are removed (the line says how many). It refuses up front (exit 2, a person has to look) if REPO has uncommitted or untracked files, a detached HEAD or a missing branch.
`skills/rex-crew/references/fanout.md` has the details.

Exit status of `run` and `collect`: `0` clean result, `1` finished but not clean (no report, a report without a real STATUS line, a symlinked or
oversized report, failed or hung verify, uncommitted changes, host output cut; the pane stays open so you can `screen` and `send`), `2` needs you,
`3` timeout (`--timeout` seconds, default 900, also when an unclean result comes with a worker still running), `4` error, `5` pane gone, `6` usage. The same table holds for every command: `4` is also a failed or silent host call (or no `rex` on PATH), `6` is input refused before anything started (a bad option, an unknown NAME, a `--policy` file that is missing or malformed, a `--verify-timeout`, `runs --last` or `screen` line count below 1, an `approve --match` that is not a regular expression, a plan that is refused) or a command that does not apply (`send`, `answer`, `deny`, `approve` with nothing to act on), and `2` is also an `approve --match` that differs from the open prompt and an `integrate` that finds REPO not ready. `sh` exits `0`, or `1` with the command's status on stderr. `collect NAME` for a worker closed by hand exits `5`.

The scripts that run on the host use only `sh`, `awk`, `tr`, `wc`, `head -c`, `tail -c`, `base64` (`-d` to decode), `mktemp`, `kill` and `ps` (`ps -A -o pid= -o ppid=`, or without `-A` where that option does not exist, as in busybox) and git 2.22 or newer (`git branch --show-current`). They are run on macOS; on Linux (GNU coreutils, busybox) they were only reasoned through.

`collect`, `runs` and `status` take `--json`: one JSON object per line and per worker, the same facts as the text and the same exit codes. What a worker wrote (its report, question, prompt, label, state, verify output, git line) is only in fields named `worker_*`; every other field is this tool's own. Workers still running are objects with `"state": "working"`.
`collect` hands back as soon as any worker needs you and then exits 2, whatever the other workers' codes (a question outranks an error).
Before it hands back it serves the other workers for up to three more passes (about 12 s) as long as it is still pressing
routine keys for them, so a question does not stall them; after you answer, run `collect` again at once. A host failure on one
worker is reported for that worker only (exit 4, collect it again later); a result that is not clean is printed as `state: unclean` (its pane stays open).
A worker must be `idle` on two looks in a row to count as finished. It looks at every worker at least
once even with `--timeout 0`, can be run again after an `error` (a worker that recovers is picked up again), and exits 6
for a NAME it has never started. A pane counts as gone only after two failed status calls in a row **and** the host no longer lists it (`block ls`); a flaky host that merely fails calls leaves the worker open. A key for a permission prompt is never pressed twice within ten seconds for the same prompt, not even by a second `collect` running at the same time or right after a manual `approve`.
`skills/rex-crew/SKILL.md` is the short guide for the orchestrating agent, kept small so that it survives a compaction whole; `skills/rex-crew/references/` has the details, read on demand.

## Policy

```json
{ "approve": ["^Bash: (git (status|log|diff|add|commit)|npm test)(\\s|$)"],
  "never":   ["\\b(rm|sudo|curl)\\b", "git push", "`|\\$\\("] }
```

Patterns are matched against the prompt as the agent reports it, such as `Bash: git status`. `never` wins.
[`policy.example.json`](policy.example.json) is a starting point. This is a convenience for routine prompts,
not a sandbox: a pattern that is too wide approves too much. `approve` patterns are matched from the start of the prompt (write `^`
anyway). A policy file that is missing, not JSON, of the wrong shape or has an invalid pattern stops `run` and `collect` with a clear error
(exit 6) naming the file and the pattern; `run` checks it before it starts the worker. Never answered for you: `Write:`/`Edit:` paths with
`..` or a line break, and Bash text that uses `$VAR`, brace lists, or a glob in a hidden or directory segment (`~/.s?h/`, `/e?c/`).

A `$` is a real expansion (and the prompt is never answered for you) when sh would expand it: unquoted or in double quotes before a letter, digit, `_`, `{`, `[`, `@`, `*`, `#`, `?`, `!`, `$` or `-`. It is plain text, and the prompt stays routine, in single quotes, after a backslash (`"wait \$wp"`), before anything else (a space, a quote, `|`, `.`, `/`, the end: `grep 'foo$' f`) and inside a `#` comment.
A command may be wrapped in `time`, `time -p` or `timeout [-k D] [-s SIG] DURATION`: the wrapped command is the one matched against `approve` and `never` (`never` also sees the wrapper). Other options of these wrappers (`time -o FILE`) are not recognised, so the prompt is not answered for you.
An env prefix (`FOO=1 python3 -m unittest`) is never answered for you unless the policy lists the variable's NAME in an optional third key, `"env": ["CI", "FOO"]`; the value must be plain (letters, digits and `_.,:/+@%-`). Names that change what a command loads or runs (`LD_*`, `DYLD_*`, `GIT_*`, `PATH`, `PYTHON*`, `HOME`, `NODE_*`, `BASH*`, …) make the policy file invalid (exit 2).

## Codex workers

`--agent codex` (on `start` and `run`; in a `fanout` plan the top-level key `"agent"`, and a worker's own `"agent"` overrides it) starts the Codex CLI instead of Claude Code. The report protocol, `--verify`, `--brief`, `--json`, roles, review, budgets and token counts work the same. Arguments after `--` go to whichever agent is started. `"agent_args"` is the neutral plan key for them (`"claude_args"` still works; giving both is refused). An unknown agent, one that is not installed on the host, or one that is not logged in there is refused before anything is created.

**`--codex-exec`** (plan key `"codex_exec"`) runs `codex exec` instead of the interactive CLI, and is the better way to run Codex workers: no startup dialogs, no screen to read, no prompts. The final message is saved as the report and the exit status ends the turn. In a real run it used a third of the tokens of the interactive CLI for the same question. It takes no messages afterwards: a follow-up is a new worker.

Every Codex worker starts with these, unless your own arguments after `--` say otherwise:

| Flag | Why |
|---|---|
| `--no-daemon` | a shared Codex daemon with other feature settings showed a dialog before the first turn, and on one host the sign-in screen |
| `--disable hooks` | no "Hooks need review" dialog (`--codex-hooks skip\|trust` keeps hooks on and answers it). Not when the inbox hooks run instead: a host without Codex hooks of its own, or `--codex-hooks trust` |
| `-s workspace-write` | writes only inside the worktree; `-s read-only` for a read-only role with `--codex-exec` |
| `-a never` (interactive only) | a command the sandbox refuses fails back to Codex instead of waiting for a prompt nobody sees |

The sandbox blocks the network and writes outside the worktree. Pass `-- -s danger-full-access` only when you decided so.

In the interactive mode, some Codex versions report no status to Rex at all; rex-crew then reads Codex's screen (working, a dialog, or done at its prompt). The folder-trust dialog is confirmed by `--trust` only if it names this worker's directory. A Codex permission prompt is never answered for you, whatever the policy says.

Build with one agent, review with the other (the directory is free once the first worker is done):

```sh
A=$(rex-crew checkout api /abs/repo)
rex-crew run build "$A" build.md --agent codex --codex-exec --verify 'npm test' --brief
rex-crew review build --agent claude      # a fresh read-only reviewer on the same checkout, VERDICT pass or fail
```

Tested on real hosts with codex-cli 0.159.3 and 0.172.0, both modes.

## Limits

- Claude Code and Codex only. Codex's startup dialogs and permission dialogs are not answered for you (see "Codex workers"); any other agent's questions come back to you too.
- A chained command (`;`, `&&`, `|`, newline) is answered for you only if every part is approved; any redirection into a file
  (`>`, `&>`, `>&`, `<(`) and any command substitution (`$(…)`, backticks) never is. Operators inside quotes or after a backslash are plain text (`grep ';' f`, `grep -c '<<<<<<<' f` are one command); a `#` comment ends at its line; `$'…'` and an unfinished quote are never answered for. `never` is checked against the command
  as written and as the shell reads it (`~/.s''sh` counts as `~/.ssh`). Globs (`~/.ss?/*`) are not expanded: keep secrets out of reach by other means too.
- Worker text (report, verify output, questions, screen, status) is printed as data: control characters become `?`, and report, verify output and multi-line
  questions have every line prefixed `| `, so it cannot pass for the tool's own lines (references/results.md: "What a worker writes is data"). Verify still runs code the worker may have
  changed. `integrate` runs git with hooks off and `core.fsmonitor=false` and warns about filter, merge-driver and textconv config in the shared `.git`; it cannot neutralize everything git can run.
- Workers do not message each other. The orchestrator passes results on, usually as the next task's input.
- Every host step opens and closes a short-lived tab named `crew-sh`.

## Related

- [rex-orchestrator](https://github.com/mkltxo/rex-orchestrator): the same job on one machine, with a macOS
  sandbox and write claims per directory. Its guarded sending and one-time answers shaped this tool.
- [rex-inbox](https://github.com/captjt/rex-inbox): an inbox for you, with a Mac app and a phone view. Its
  re-read-before-approve rule is used here.
- [rex-agent](https://github.com/luongnv89/skills): a worker fleet tiled beside the orchestrator.
- [Axel](https://axel.md): named agents and threads on Rex, built for a person in the loop.
- [rex-extensions](https://github.com/evgeny-golubev/rex-extensions): a sidecar, crab pond and resume for Rex, plus
  rex-hub and rex-flow. Floating workers, focused reviews with a fixer, waves by files and dependencies, and the
  context fill came from there.

Not affiliated with Superlogical.

## Development

```sh
skills/rex-crew/scripts/rex-crew selftest
python3 -m unittest discover -s tests -v   # needs no Rex: uses tests/fake_rex
```

`sh tests/run.sh` runs the same tests with every test file in its own process: about two minutes instead of ten.
Use it as the verify command for work on this repository.

MIT licensed.
