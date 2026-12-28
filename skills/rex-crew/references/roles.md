# Roles, effort, gates and budgets

`$here` is the `scripts/` directory of this skill, as in SKILL.md.

## Roles: say who the worker is, not how to work

`--role NAME` (on `start`, `run`; `"role"` in a plan, top level or per worker) puts the role's standing instructions
before your task and sets its agent, model, subagent model, advisor and budget wherever your command line gives none.
`"$here/rex-crew" roles` lists them; `roles NAME` prints one. Pick by the job:

| Role | Use it for |
|---|---|
| `explorer` | a question about the code ("where is X decided?"): haiku, read-only, answers with `path:line`. Ask it instead of reading files yourself. |
| `builder` | one change end to end, tested and committed: sonnet with haiku subagents |
| `tester` | tests that fail without the change |
| `reviewer` | a fresh review of a finished branch, ending in `VERDICT: pass` or `fail` |
| `security` | the same, for security holes |
| `quality`, `testing`, `simplification`, `documentation`, `smells`, `critical` | focused reviews, one concern each, same `VERDICT` line |
| `fixer` | checks review findings against the code, fixes the real ones, commits |

With a role, the task file shrinks to what is specific: the goal, the files or finding it starts from, how to check it.
The user's own roles live in `~/.config/rex-crew/roles/NAME.md` and replace a shipped one of the same name.
A `read_only` role that leaves a commit or uncommitted files behind is reported under ATTENTION.

## How many workers, how hard they think, and the gates

**How many.** One worker for a fact or a single change, 2 to 4 for a comparison or independent parts, more than 10 only
for large work with separate files. Multi-agent runs cost many times the tokens of one agent: parallel only where
the parts do not touch each other. `fanout` refuses a call that would start more than `--max-workers` (default 10).

**Every task file names:** the goal, the output (what the report must say), the boundaries (files it may touch, what it
must not do), what done means, and the check (`--verify`). A one-line task gets duplicated work and gaps.

**Effort.** `--effort low|medium|high|xhigh|max` (or `effort:` in a role) sets how hard the worker thinks: Claude Code's
`--effort`, Codex's `model_reasoning_effort` (`max` becomes `xhigh`). The shipped roles: `explorer` low, `builder`,
`tester`, `fixer` medium, every review role high. Next to the model, the second lever on cost.

**Plan first.** `--plan-first` (or `plan_first: true` in a role) for UI, permissions, migrations: the worker presents
its plan and waits. A Claude worker starts in plan mode; `collect` returns `needs you (plan)` with the plan on screen and
one `answer BLOCK N` line per option: `2` (yes, you approve each edit), `1` (yes, in auto mode), `3` (tell it what to
change), or `deny` to cancel. No policy ever approves a plan. A Codex worker ends its turn with the plan: read it with
`screen`, then `send NAME go` (or what to change). Not with `--codex-exec`.

**A failed verify goes back.** With `--verify`, a failed check is sent to the worker with the end of its output, and the
worker fixes it and reports again: at most `--verify-rounds` times (default 2, `0` = never), then the result is unclean.
Not for `--codex-exec` workers, reviewers, or a worker over its budget. stderr says each round. A worker that ends its
turn without writing the report (not at a limit, not asking you) is reminded once; `--verify-rounds 0` turns both off.
**Sign-off.** The worker's own Stop hook (the inbox hook, Claude and Codex with hooks) does the same at the turn's end,
before `collect` looks: no report file, no question file and a last message that does not end in `?` make it block once
and ask for the report (or the reason it cannot); `stop_hook_active` keeps it to once. The second end is let through
and the run is recorded as `incomplete` (`runs`, `status`, `collect`, `watch`), and `collect` does not remind again.

**Lessons.** Every report ends with `LEARNED:` (one line per lesson for the next worker in this role, or `none`);
`--brief` shows it when there is one. Workers only propose: you decide what goes into the role file
(`~/.config/rex-crew/roles/NAME.md`) or your notes, so the role does not fill up with noise.

**What came before.** In a plan, a worker with `"after": ["a"]` gets a's report (its first 6000 characters, marked as
data) appended to its task, not only a's merged code.

**Prompt cache.** `--cache-ttl 1h` (claude only, Claude Code 2.1.242+) keeps the worker's and its subagents' prompt
cache for an hour instead of five minutes: worth it for long workers with pauses (waiting on you, on a long test);
cache writes cost more, so not for short bursts.

**Build, then review, in one call.** `run NAME DIR task.md --verify CMD --review reviewer` (or `quality,security`):
after a clean build, fresh reviewers start; a `fail` gets the `fixer` and a new review, at most 3 rounds, then a person
decides. Anything else that needs you stops the chain with its usual exit code.

**Commits.** `--no-commit` when you commit yourself: the worker is told not to, and its uncommitted changes are not unclean.

## Budgets and token counts

`--budget 30m` or `--budget 500k` (fresh tokens: input, cache writes, output). When it is used up, a Claude Code worker
is told once to stop and report; 5 minutes later, or at once for Codex, its pane is closed and the result says so. It is
enforced only while `collect` runs. Every result has a `tokens:` line per model (main, subagents, advisor),
read from the worker's transcript on the host. Use it: a worker on an expensive model doing mechanical work, or
subagents not on haiku, show up there first. The line ends with the worker's context fill (`context 142k of 200k (71%)`);
from 85 % on, ATTENTION says so: give the next task to a fresh worker instead of `send`ing it to this one.
