# Review before you merge

`$here` is the `scripts/` directory of this skill, as in SKILL.md.

## The loop

```sh
"$here/rex-crew" review api                     # a new pane, role reviewer, on api's branch; collect it like any worker
"$here/rex-crew" collect api-rv --brief
"$here/rex-crew" review api --role security --agent codex --as api-sec   # a second opinion from the other agent
"$here/rex-crew" review api --role quality,testing,critical   # one focused reviewer per role at once: api-quality, api-testing, api-critical
"$here/rex-crew" fix api --verify 'npm test'    # after a failed review: a fixer gets the failed reports' paths, fixes the real findings, commits
"$here/rex-crew" integrate /abs/repo api --require-review --verify 'npm test'
```

Reviewers and fixers work under the worker's rules: they inherit its `--preamble` (a fixer also its advisor, subagent
model, own agent arguments and `--verify`), unless the call gives its own. Both take `--effort`, `--preamble` and
`--advisor`. With `--advisor`, the worker is told it has one: offered silently it went unused in every run we checked,
and the `tokens:` line says `advisor offered, never asked` when that happens again.

The reviewer gets the commits after the point where the worker started (`--base REF` otherwise) and the worker's own
task. A missing `VERDICT` line counts as not passed. `integrate --require-review` merges nothing unless every branch's
current tip passed: after a fix, review again (a fresh reviewer, so it does not anchor on the last round).
With several roles on one tip, the newest review of every role must pass. Readers may share the worker's checkout;
a writer may not join them. `fix NAME --extra TEXT|FILE` gives the fixer your own decisions on top of the findings (which
finding is wanted behaviour, what to leave alone), as instructions, unlike the reports. The loop is review, `fix`, review the
failed roles again (`fix` prints the line); after three
rounds without a pass, stop and ask the user instead of a fourth.

## Review by risk

```sh
"$here/rex-crew" review api --by-risk      # looks at the changed paths, then picks
```

| What the branch changes | What happens |
|---|---|
| only docs, texts or tests, and the worker's `--verify` passed on exactly this commit, tree clean | no reviewer (`no reviewer needed`, with the file list); `integrate --require-review` accepts this commit |
| auth, login, secrets, permissions, migrations, SQL, deletion, backups (by path) | the reviewer gets `--model opus`, green tests or not |
| a file list that cannot be read, or is too long to check | the strong reviewer |
| anything else, and every other doubt | the normal reviewer |

It reads paths, not content: a permission check in `utils.py` looks harmless to it, so ask for `--role security`
yourself when you know the change touches rights or data, or `--agent codex` for the other agent's view. Never skipped:
with `--base`, after a real review of that commit, without a green verify, for `SKILL.md`, `CLAUDE.md`, `AGENTS.md`,
role, skill and prompt folders, requirements files, or a deleted test. Your own risky paths: one regex per line in
`~/.config/rex-crew/risky-paths`. A `fail` comes from blocking findings only; after `fix`, the next review is a fresh
reviewer, not the old one.

**Dearer than the role.** A start whose command line costs more than its `--role` (model, subagent model, advisor or
effort) says so on stderr: `rex-crew: api: role builder: sonnet/medium, you forced opus/high`. `runs` keeps showing
`forced opus/high`; add `--why TEXT` to note the reason there.
