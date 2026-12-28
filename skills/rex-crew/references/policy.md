# Policy

`$here` is the `scripts/` directory of this skill, as in SKILL.md.

A JSON file with two lists of regular expressions, matched against the prompt text such as `Bash: git status`:

```json
{ "approve": ["^Bash: (git (status|log|diff)|npm test)(\\s|$)"],
  "never":   ["\\b(rm|sudo|curl)\\b", "git push", "`|\\$\\("] }
```

A prompt that comes without its command (a very long command is reported as just `permission prompt`) is never answered for you, whatever the policy says; `needs you` then includes the tail of the worker's screen so you can decide at once. A prompt that carries a hook failure (`PreToolUse hook failed: ... · approve Bash: rtk git status`) is read by its `· approve` part. Commands rewritten by a host hook (`rtk git status`) are matched as written: write the policy for what the prompt says; `policy.example.json` allows both forms. A prompt is answered for you only if an `approve` pattern matches and no `never` pattern does. A chained command
(`a; b | c`) is split outside quotes, and every part must match an `approve` pattern on its own. A newline also separates commands. Operators inside quotes or after a backslash are plain text (`grep ';' f`, `grep -c '<<<<<<<' f` are one command); a `#` comment ends at its line; `$'…'` and an unfinished quote are never answered for. Command substitution (`$(…)`, backticks) is never answered for you. `never` also sees the command with quotes removed (`~/.s''sh` = `~/.ssh`). A command that redirects output into a file (including `&>` and `>&`) is never
answered for you (`2>&1` and `>/dev/null` do not count). It is re-read
immediately before the key is pressed, and the answer is always the one-time Yes, never "always".
End `approve` patterns in `(\\s|$)`, not `\\b` (`\\b` lets `npm run build:publish` through). Read-only tools can write or run code through options (`sort -o`, `git diff --output`, `rg --pre`); the example `never` list covers those. `approve` patterns are matched from the start of the prompt. `Write:`/`Edit:` prompts whose path has `..` or a line break, and Bash text with `$VAR`, brace lists or a glob in a hidden or directory segment (`~/.s?h/`), always come to you; so does `cd` into a directory that `never` matches (`cd /etc/`). A `$` is only a problem when sh would expand it: `'foo$'`, `"wait \$wp"`, `grep -E 'a$|b'`, a `$` before a space, quote, `|`, `.`, `/` or the end, and a `$` in a `#` comment are plain text and stay routine; `$X`, `${X}`, `$1`, `$$`, `$?`, `$[..]` in double quotes or bare never are. `time CMD`, `time -p CMD` and `timeout [-k D] [-s SIG] DURATION CMD` are judged by the wrapped command. An env prefix (`CI=1 python3 -m unittest`) is answered only if the policy lists the NAME in a third key, `"env": ["CI"]`, with a plain value; `LD_*`, `DYLD_*`, `GIT_*`, `PATH`, `PYTHON*` and similar names make the policy invalid (exit 6). A bad policy file (missing, not JSON, wrong type, invalid regex) stops `run`/`collect` with exit 6 and names the pattern; `run` checks it before starting the worker. Without `--policy`, nothing is answered for you. Start from `policy.example.json` and keep the list short.

Two limits. Read-only patterns such as `cat` approve reading anywhere the worker's user can read: keep secret locations in `never`. `acceptEdits` lets Claude Code create, move and delete files inside `DIR` unasked; use `-- --permission-mode default` when every write should pass your policy (`"^(Write|Edit): /abs/dir/"`).
