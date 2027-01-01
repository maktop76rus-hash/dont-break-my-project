# Saving input tokens
- Search first, then read only the matching lines, not whole files.
- Do not reread a file that has not changed and is still in context.
- Trim long output (errors, tail, quiet flags), but keep the exit code and failure messages. With pipes, make sure the real exit code is not lost.
- Skip generated folders (node_modules, dist, lock files) unless they are the problem.
- For a new, unrelated task, suggest a fresh chat.
Never save tokens by skipping a needed check.
