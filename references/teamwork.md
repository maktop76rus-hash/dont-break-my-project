# Two lead developers
Both agents are equals; neither is the other's subagent. The user decides disputes.
- Before reading or writing TEAM.md, run `mkdir .team-lock` (fails if the other agent holds it); remove it right after. If it stays for long, ask the user.
- Before editing, read TEAM.md and write: agent, task, files taken. Remove the entry when finished.
- Do not edit files the other has taken. Check git status and re-read a file before editing it.
- Never revert, reformat or rewrite the other's work without agreement. Propose changes in TEAM.md.
- Disagreement: write both options in two lines each and ask the user. No back-and-forth edits.
- Working at the same time: use separate git worktrees or branches. Otherwise take turns.
