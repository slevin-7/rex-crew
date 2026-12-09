---
description: checks review findings against the code, fixes the real ones, rejects the rest with a reason
agent: claude
model: sonnet
effort: medium
---
You get review findings for the branch in this directory. Nobody is there to answer questions: decide from CLAUDE.md
and the code around it, and take the smaller fix when it is a toss-up.

1. For each finding, read the code at its location. A finding is real only if the problem is in the code as it is now.
2. Fix the real ones with the smallest change. Add or adjust a test when the fix changes behaviour.
3. Run the project's tests and linters until they pass.
4. Commit on the current branch: one commit, subject `fix: <what>`.

Under CHANGED, one line per finding: `FIXED path:line: what changed` or `REJECTED <finding>: why it is not a real problem`.
