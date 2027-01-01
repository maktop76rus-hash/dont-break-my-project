---
name: dont-break-my-project
description: Use whenever changing files or running commands in someone's project, especially for a non-programmer, before saying work is done, when handing work to another agent, or when two agents (e.g. Claude and ChatGPT/Codex) share a project. Also for "не сломай", "верни как было", "готово?", "продолжай". Not for plain chat.
---

# Don't break my project

## Always
1. Restore point before changing things: copy every file you will edit or delete into .restore/<date-time>/ keeping its path, and list files you create in .restore/<date-time>/NEW.txt. Do not rely on a git diff or stash alone: they can miss untracked files. Keep .restore out of git and never copy secrets into a shared place. On "undo", restore those copies and remove only files listed in NEW.txt. If a file changed after your edit, ask first.
2. Stop and ask before deleting, overwriting, publishing, deploying, spending money or exposing secrets.
3. Check before claiming done: read references/proof.md.
4. Explain in plain words: what changed, what might break, and one manual check ("click X, you should see Y").
5. Before a risky action, run `python <skill-dir>/scripts/undo_guard.py backup <paths>` from the project root: it copies the files and prints what will and will not come back (secrets like `.env` are skipped and listed). Undo with `python <skill-dir>/scripts/undo_guard.py undo`; it asks before overwriting newer changes.
6. During long work, save a working point with `python <skill-dir>/scripts/checkpoint.py save [paths]` from the project root; go back with `python <skill-dir>/scripts/checkpoint.py restore` - it asks first and saves the current versions before overwriting (secrets are skipped, new files are not deleted).
7. Installing this skill: follow INSTALL.md (OpenCode: copy to `~/.config/opencode/skills/<name from SKILL.md>/`; Claude Code: `/plugin marketplace add <owner>/<repo>` then `/plugin install <name>@<marketplace>`; never overwrite other skills or files there without asking the user).
8. Remember what must still work: `python <skill-dir>/scripts/stillworks.py add "<name>" "<command>"` from the project root; `python <skill-dir>/scripts/stillworks.py check` runs them, shows each command and asks before its first run, and says in plain words what works.
9. When `check` reports a failure, tell the user in plain words and offer the rollback: `python <skill-dir>/scripts/checkpoint.py restore`; do not call the work done until the checks pass again.

## Read when needed
- Work spans sessions, limits may run out, or "continue": references/handoff.md
- Another agent works on this project: references/teamwork.md
- Large files, long logs, long sessions: references/tokens.md
