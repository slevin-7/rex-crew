# Codex workers

`$here` is the `scripts/` directory of this skill, as in SKILL.md.

`--agent codex` (`start`, `run`; a plan's `agent`, overridden by a worker's own `agent`) starts the Codex CLI. `collect`, the report protocol, `--verify`, `--brief`, `--json` and the waiting times are the same. Arguments after `--` go to the agent that is started; the plan's `agent_args` go only to workers of the plan's agent. An unknown agent, one not installed on the host, or one not logged in there (`codex login status` with the worker's PATH) is refused before anything is created.

**Prefer `--codex-exec`** (plan key `codex_exec`): the worker runs `codex exec` instead of the interactive CLI. No startup dialogs, no screen to read, no prompts; its final message is saved as the report and its exit status ends the turn (non-zero comes back under ATTENTION). It takes no messages afterwards: a follow-up is a new worker. In a real run it needed a third of the tokens of the interactive CLI for the same question.

Every Codex worker starts with `--no-daemon` (a shared daemon with other feature settings showed a dialog, and on one host the sign-in screen), `--disable hooks` (unless `--codex-hooks` asks for them, or the inbox hooks run: see `send` in `questions.md`), and a sandbox instead of approval prompts: `-s workspace-write` (`-s read-only` for a read-only role with `--codex-exec`), and in the interactive mode `-a never`, so a command the sandbox refuses fails back to Codex instead of waiting for a person nobody sees. Your own `-s`, `-a`, `--enable`/`--disable` or `--yolo` after `--` replace these. The worktree sandbox blocks the network and writes outside DIR: give `-- -s danger-full-access` only when the user decided so. Network alone (a test database on localhost):
`-- -c sandbox_workspace_write.network_access=true`. A headless browser (Chromium needs Mach ports on macOS) does not run in
the sandbox at all: `-s danger-full-access`, or take screenshots and browser tests outside the worker. The sandbox also keeps `.git` read-only, even with `--add-dir .git`: a Codex worker cannot commit. Its task says so
("Do not commit", as with `--no-commit`), and `collect` does not flag its uncommitted changes: commit them yourself.

The interactive mode, when you need it (`send` follow-ups):
- Some Codex versions report no status to Rex at all. rex-crew then reads the screen: `esc to interrupt` is working, a numbered dialog is `needs you`, its idle input line twice in a row is done.
- Startup dialogs: *Folder access* is confirmed with Enter by `--trust` only if the screen names exactly this DIR. *Hooks need review* (only with `--codex-hooks`) is answered as decided (`skip` = key 3, `trust` = key 2). Anything else returns `needs you (startup)` with a line per option: `"$here/rex-crew" answer BLOCK N` presses that digit; when the digit only moved the selection (Codex), Enter confirms it. The same holds for `--codex-hooks`.
- Permission prompts of a Codex worker are never approved for you, whatever the policy says; with `-a never` there should be none.

Build with one, review with the other:

```sh
A=$("$here/rex-crew" checkout api /abs/repo)
"$here/rex-crew" run build "$A" build.md --agent codex --codex-exec --verify 'npm test' --brief
"$here/rex-crew" review build --agent claude      # a fresh read-only reviewer on the same checkout
```

Tested on real hosts with codex-cli 0.159.3 and 0.172.0, both modes.
