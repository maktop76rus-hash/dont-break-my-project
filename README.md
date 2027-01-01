# Don't Break My Project

**Your AI says "Done!" but the app is broken?**
This skill tells your AI agent to save a copy before editing, check its work and explain changes in plain words.

## Install in 1-2 commands

**Claude Code** — in a Claude Code chat, type these two lines:

```
/plugin marketplace add maktop76rus-hash/dont-break-my-project
/plugin install dont-break-my-project@dont-break-my-project
```

**OpenCode** — in a terminal, run one line:

```
opencode plugin add github:maktop76rus-hash/dont-break-my-project
```

Or, for a local folder, add its path as a one-line entry in `opencode.json`: `"plugins": ["C:/path/to/dont-break-my-project"]`. A reload or a new session picks it up.

The skill turns on by itself in every new chat — nothing else to do. After installing, the agent reminds you where its files are; say "не сломай" or just start working.

No plugin? Copy the folder by hand — see "Installation" below. The scripts in `scripts/` need Python 3.8+ (optional; without it the rules still work).

**You:** Fix the login button.

**Agent:** Saved a copy. Fixed it and ran the login test: passed. Not checked: the phone layout. Say "undo" to go back.

**Early version. Not tested yet** on AI agents. Instructions for Claude Code and Codex are included, but the skill has not been checked in practice.

- Restore point and "undo"
- Asks before dangerous actions
- Checks before saying "done", with no made-up libraries or stubs
- Explains changes in plain words
- Handoff between models (HANDOFF.md)
- Two agents working together (shared TEAM.md)
- Tips for saving tokens

## Installation

**Download ZIP:** open https://github.com/maktop76rus-hash/dont-break-my-project, click the green **Code** button and choose **Download ZIP**. Unzip it and rename the folder to `dont-break-my-project`.

**Claude Code:** copy the folder to `~/.claude/skills/`
(Windows: `%USERPROFILE%\.claude\skills\`).

**ChatGPT Codex:** put the folder in your project and add this line to `AGENTS.md`:
`Before working, read dont-break-my-project/SKILL.md`

**Undo script (optional):** `scripts/undo_guard.py` needs Python 3.8+ installed (standard library only, no extra packages). Without Python the skill still works — the agent just copies files by hand.

To use Claude in the same project, add the same line to `CLAUDE.md`.

## Limitations

These are instructions, not a security barrier. An agent may ignore them, so keep backups.

Add the service files (`.restore/`, `HANDOFF.md`) to `.gitignore`. In a git repository, `.team-lock/` and `TEAM.md` live in the common git directory (shared by all worktrees), so they are not tracked; in a project without git they are created in the project root.
