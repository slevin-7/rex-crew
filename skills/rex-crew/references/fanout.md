# Fan out from one plan, integrate afterwards

`$here` is the `scripts/` directory of this skill, as in SKILL.md.

`fanout PLAN.json` does the `checkout` and `start` of every worker in one call, all or nothing. `integrate REPO NAME...` merges the
workers' branches `crew/NAME` into the branch that REPO has checked out.

```jsonc
{ "repo": "/abs/repo", "base": "main", "copy": [".env.example"],
  "claude_args": ["--permission-mode", "acceptEdits"], "verify": "npm test", "trust": true,
  "workers": [ { "name": "api",  "task_file": "api.md" },
               { "name": "docs", "task": "Document the new /v2 endpoints in docs/api.md. Do not touch src/." } ] }
```

```sh
"$here/rex-crew" fanout plan.json                  # one "started NAME block: b5 dir: ... branch: crew/NAME" line per worker, then a "next:" hint; exit 6 = plan refused, nothing created
"$here/rex-crew" collect --policy policy.json      # as above; every worker must have COMMITTED its work
"$here/rex-crew" integrate /abs/repo api docs --verify 'npm test'   # NAMEs, not crew/NAME; the plan's verify is only for collect
```

```text
crew/api: merged (verify ok)
crew/docs: conflict: docs/api.md, README.md
stopped at crew/docs; the tree is clean at 4be2c1a
```

Plan keys: `repo` (required), `base` (default HEAD), `copy`, `agent`, `agent_args` (or the older `claude_args`, never both), `codex_hooks`, `verify`, `verify_timeout`, `trust`, `workers`. A worker has
`name`, optionally `agent`, `agent_args`, `after` and `files`, plus exactly one of `task_file` (relative to the plan file) or `task`.

**Waves.** `"after": ["api"]` (only workers listed earlier) and `"files": ["src/api"]` (paths it changes; a shared file or
folder with an earlier worker means after it) make the plan run in waves. Each `fanout` call starts the workers whose
predecessors are merged into `base` by `integrate`, prints `waiting: NAME (after ...)` for the rest, and skips workers
already started or merged. Loop: `fanout` → `collect` → `integrate` → `fanout` again, until it prints `plan done`, or let `rex-crew watch --drive plan.json [--max-workers N]` do the loop: when a wave is done it runs
`integrate` (with the plan's `verify`), starts the next wave, and queues workers beyond `--max-workers` until a slot frees up. Any
conflict, failed verify, blocked or unclean worker or question stops it with a `DRIVE STOPPED: ...` message to you; it never pushes. Give
`files` whenever two tasks might touch the same code: they then never run at the same time, and the later one starts
from the merged result instead of conflicting at `integrate`. A misspelled key, a bad or repeated NAME, an unreadable or empty task,
a `copy` path that is absolute, uses `..` or does not exist, an empty `verify`, a base that is not a commit, an existing branch or checkout of that name,
or a live worker of the same name refuses the whole plan (exit 6) before anything is created. If a later step fails (or you press Ctrl-C), the panes are
closed and the worktrees and branches that this call made are removed again (also one whose answer was lost); ones it did not make are never touched.

`integrate` runs `--verify` after each merge, on the tree merged so far, not once at the end; the merge is committed only after the verify passed, so a host that dies during the verify leaves a merge in progress (the next call refuses and says so: `git merge --abort`), never an unchecked merge commit. Files the verify leaves in the tree (changed or untracked) are removed and the line says how many. It first refuses (exit 2, nothing merged) if the tree of REPO has any change or untracked file, HEAD is detached, a merge or rebase is
under way, a branch is missing, listed twice or is the current branch. Then, per branch, in the order given: `merged`; `conflict: FILES` (the merge is
aborted); `merge failed: MESSAGE` (for example unrelated histories); `verify failed (exit N)` or `verify did not finish within Ns` (`--verify-timeout`, default 600;
that merge is undone and files the verify left behind are removed); `nothing to merge` (the branch has no commit the current one lacks: it is already merged, or the worker did not commit;
the run goes on but exits 1). At the first conflict or failed verify it stops, prints the rest as `not attempted`, leaves the tree clean and exits 1.
A worker's uncommitted changes are not in its branch: `integrate` warns when a branch's checkout has some. Run `integrate` only when nobody else uses REPO's working tree. Checkouts and `crew/NAME` branches stay: `close BLOCK` the panes, then `git worktree remove` / `git branch -d` via `sh`.

`"$here/rex-crew" runs` lists what was started, with state and block. It is kept on disk, so a new conversation can pick up open workers.
