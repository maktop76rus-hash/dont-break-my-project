# Install "Don't break my project"

Instructions for an agent. Never delete or overwrite anything without asking the user first.

## Claude Code

In a Claude Code chat, type these two lines:

```
/plugin marketplace add maktop76rus-hash/dont-break-my-project
/plugin install dont-break-my-project@dont-break-my-project
```

The plugin adds this skill (SKILL.md at the plugin root) and a SessionStart hook that reminds the agent to follow this skill in every new chat.

## OpenCode

1. Take the skill name from the `name:` line in `SKILL.md` front matter. It is `dont-break-my-project`.
2. Target folder: `~/.config/opencode/skills/dont-break-my-project/`
   Windows: `%USERPROFILE%\.config\opencode\skills\dont-break-my-project\`
   Create the `skills` folder if it is missing. Do not touch other folders there: other skills belong to the user.
3. Check whether the target folder already exists:
   - It exists and matches this skill: say it is already installed and stop.
   - It exists and differs: list what would change and ask the user: replace, keep, or cancel. Never silently overwrite files this skill does not own.
4. Copy this folder to the target, without `.git/` and `.restore/`:
   - PowerShell (from the skill folder):
     `robocopy . "$env:USERPROFILE\.config\opencode\skills\dont-break-my-project" /E /XD .git .restore /NFL /NDL`
   - Bash (from the skill folder):
     `mkdir -p ~/.config/opencode/skills/dont-break-my-project && rsync -a --exclude .git --exclude .restore ./ ~/.config/opencode/skills/dont-break-my-project/`
5. Verify: `SKILL.md` exists in the target and its `name:` matches the folder name.
6. OpenCode reads global skills from `~/.config/opencode/skills/` automatically. If the new skill does not show up, run `/reload` or start a new session.
7. The scripts in `scripts/` need Python 3.8+ (standard library only, nothing to pip install). Without Python the text rules still work.
