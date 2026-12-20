# KP-Agent: working notes for Claude Code

KP-Agent is a Python CLI for Krishnamurti Paddhati (KP) time and planet calculations.
`datetimelocation.py` is stdlib-only. `planets.py` needs `pyswisseph`
(`pip install -r requirements.txt`).

## Standing workflow: issue, branch, PR

Every change goes through this, without being asked each time:

1. Open a GitHub issue with `gh issue create`. Describe the problem or feature
   and list acceptance criteria.
2. Work on a branch named `feat/<slug>` or `fix/<slug>` from an up-to-date
   `main`. Never commit to `main`.
3. Reference the issue in the commit message and the PR (`Closes #N`).
4. Run `python3 -m unittest discover -s tests` and make sure it passes before
   committing.
5. Push the branch and open a PR with `gh pr create`. The PR body is the review
   artifact: a summary, the test output, and sample CLI output for any
   calculation change. Register the PR as an artifact.
6. Do not merge. The user reviews and merges.

Attribution:

- Commit messages end with `Co-Authored-By: Claude Haiku 5.5 <noreply@anthropic.com>`.
- PR bodies end with `🤖 Generated with [Claude Code](https://claude.com/claude-code)`.

## Project conventions

- Match the existing style: type hints, short docstrings, no heavy comments.
- Keep `datetimelocation.py` stdlib-only. Planet code goes in `planets.py`.
- Node default is `mean`. The ayanamsa default is `kp-straight-line-adjusted`,
  which is KP-Qt's recorded decision (KP-Qt `CLAUDE.md`, "Variant decisions",
  2026-11-17). Both are settings. Change them only when asked.
- Do not involve KP-Qt's "User Defined" ayanamsa, as it is not ported and has no implemented value.
- Grill-me on any deviation from the conventions, especially changes to node or ayanamsa defaults.
- make sure the codebase is lean and easy to understand and maintain. Avoid unnecessary complexity and keep functions focused on a single responsibility.
- do not compare KP-Qt's code directly for correctness; use it only as a reference for expected behavior where applicable.
- Ensure that tests and fixtures reflect the intended behavior of the KP-Agent implementation, not KP-Qt's internal logic.
- KP-Qt is an unfinished project. Its golden and reference data (tests/kp-golden, tools/ayanamsa-ref JSON, and similar) are not authoritative. KP-Agent does not have to match them, and a mismatch with them is not by itself a bug.
