# watch: be told instead of waiting

`$here` is the `scripts/` directory of this skill, as in SKILL.md.

`collect` blocks you until a worker ends. When you are inside Claude Code, start `watch` once, **in the background**, right
after the workers, and go on with the user:

```sh
"$here/rex-crew" watch          # background job; runs until stopped (--timeout SECS, --until-idle: when no worker is open), and says so when it stops
```

It sends one message into your own conversation per change: a worker finished its turn, waits for a permission prompt or a
question (only once it has been open for `--waiting-after SECS`, default 20), reports an error, or its pane is gone. Each
message names the worker and the command to run next (`rex-crew collect NAME`, `rex-crew status BLOCK`), never the worker's
own text. It reads only: it presses nothing and answers nothing, so a routine prompt still needs `collect --policy` or you
(the one exception: a message `send` queued for a worker is typed when the worker reaches its prompt).
It finds your session through `CLAUDE_CODE_MESSAGING_SOCKET`, which Claude Code sets for its shell (`--socket PATH`
otherwise); one watch per session at a time. When a message arrives, run the command it names.
**Start it from your Claude Code shell, not with `systemd-run`, cron or another terminal:** it delivers through the messaging
socket that only Claude Code's own shell has, and elsewhere it stops at once (exit 6). If it must run elsewhere (so it outlives
a Rex restart, say), give it your pane: `watch --to "$REX_BLOCK"` types each message into that pane and submits it. watch keeps
`watch-*.json` next to the ledger (running since, last look, why it stopped), so a dashboard can tell when none is running.
`watch --continue-after-limit` sends a worker that stopped at the usage limit `continue` 90 s after the reset time it
showed, once; a reset on another day stays yours.
`watch --log GLOB --match REGEX` also watches files on the machine watch runs on (repeat `--log`; e.g. the logs of jobs you
started with `systemd-run`): new lines matching REGEX come in the same messages, at most the last three per file and look,
prefixed `log FILE:`. Files there at the start are read from their end, files that appear later from their start. With
`--log`, watch keeps running even with `--until-idle`.
**One watch follows one host and session:** the ones of its own `-S`/`-s`. Workers you started with `rex-crew -S mac2 -s agents
start` need `rex-crew -S mac2 -s agents watch`. A watch tells you (once per change) about open workers of other hosts or
sessions that no watch follows, with the command to start one; `start` prints a note when no watch follows its host and
session. Entries older than a day are not counted for that warning.
**watch never stops in silence:** however it ends (`--timeout`, `--until-idle`, an error, SIGTERM or SIGHUP), it sends one last
message, "watch has STOPPED (why)". From then on nothing tells you about your workers: start it again, or poll
`rex-crew status`. Only SIGKILL or a crash of the machine ends it without that message (its `watch-*.json` then has no end).
**After an update, leave watch running:** when its rex-crew file changes on disk (`git pull`), watch restarts itself with the
new version, same process and arguments, and keeps what it already told; no STOPPED message. Not after `/plugin update`,
which installs to a new directory: restart watch then. A host that does not answer for 5 minutes is told once
("host X has not answered"), and again when it answers; a worker that reported a status and then reports none for
2 minutes is told as "no longer reports a status" (its program ended, e.g. after a network drop); the worker's hooks
write `turn_start` / `turn_stop` lines to `.rex-crew/turns-NAME.jsonl`, so a turn that started and never ended says
"crashed or killed", one that ended says "after a finished turn". Every 60 s watch also compares what the open workers
of one repository changed (per pair since their common ancestor, `git merge-base`, plus uncommitted and untracked files:
a worker that built on another's branch does not count its commits) and lists each file several workers changed, one line
per file (`terminkette.go: ru1, t08`), each file once per pair. `--overlap digest` (default) adds that line to the next
other news and never sends it alone; `now` sends it at once, `off` does not look. The workers get a line in their inbox.
Generated files are skipped: those marked `linguist-generated` in `.gitattributes`, and `watch --overlap-ignore GLOB`
(repeatable, e.g. `'docs/*/handbuch/*'`). Same host and session only, like the rest of watch. `status` hides rex-crew's own throwaway tabs (`crew-sh`). The long preamble comes with the first message of a watch only. A watch
stopped by a signal says STOPPED only if no new watch runs 60 s later, and a missing watch for another host or session is
told only after 60 s, so a restart by hand is quiet. Feedback on rex-crew itself: `rex-crew feedback TEXT` (or `-` for
stdin) notes it with version, date and host in `~/.local/state/rex-crew/feedback.md`; `rex-crew feedback` prints it.
