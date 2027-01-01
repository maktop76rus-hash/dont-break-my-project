/**
 * dont-break-my-project plugin for OpenCode V2 (2.0.4+).
 *
 * Registers the skill (SKILL.md at the plugin root) and adds a short reminder
 * to the first user message of every session. No external dependencies.
 */
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../..");
const SKILL_PATH = path.join(ROOT, "SKILL.md");
const MARKER = "<!-- dont-break-my-project -->";

function readSkill() {
  const raw = fs.readFileSync(SKILL_PATH, "utf8").replace(/\r\n/g, "\n");
  const match = raw.match(/^---\n([\s\S]*?)\n---\n?([\s\S]*)$/);
  if (!match) {
    return { frontmatter: {}, content: raw };
  }
  const frontmatter = {};
  for (const line of match[1].split("\n")) {
    const colon = line.indexOf(":");
    if (colon > 0 && !/^\s/.test(line)) {
      frontmatter[line.slice(0, colon).trim()] = line
        .slice(colon + 1)
        .trim()
        .replace(/^(["'])([\s\S]*)\1$/, "$2");
    }
  }
  return { frontmatter, content: match[2] };
}

function bootstrapText() {
  return (
    MARKER +
    " dont-break-my-project plugin is active. Before the first file edit or risky command in this project" +
    " read the dont-break-my-project skill (SKILL.md at " +
    SKILL_PATH +
    ") and follow it. Its scripts live in " +
    path.join(ROOT, "scripts")
  );
}

async function setup(ctx) {
  if (
    !ctx ||
    !ctx.skill ||
    typeof ctx.skill.transform !== "function" ||
    !ctx.session ||
    typeof ctx.session.hook !== "function"
  ) {
    return;
  }

  try {
    const { frontmatter, content } = readSkill();
    const skill = {
      id: "dont-break-my-project",
      name: frontmatter.name || "dont-break-my-project",
      ...(frontmatter.description ? { description: frontmatter.description } : {}),
      path: SKILL_PATH,
      content,
    };
    await ctx.skill.transform((draft) => {
      try {
        draft.add(skill);
      } catch (err) {
        console.error("[dont-break-my-project] skill rejected by host:", err);
      }
    });
  } catch (err) {
    console.error("[dont-break-my-project] skill registration failed:", err);
  }

  const inject = async (event) => {
    try {
      if (!event || !Array.isArray(event.messages) || event.messages.length === 0) {
        return;
      }
      const firstUser = event.messages.find((m) => m && m.role === "user");
      const text = bootstrapText();
      if (firstUser) {
        if (!Array.isArray(firstUser.content) || firstUser.content.length === 0) {
          return;
        }
        if (
          firstUser.content.some(
            (p) => p && p.type === "text" && typeof p.text === "string" && p.text.startsWith(MARKER)
          )
        ) {
          return;
        }
        firstUser.content.unshift({ type: "text", text });
      } else {
        event.messages.push({ role: "user", content: [{ type: "text", text }] });
      }
    } catch (err) {
      console.error("[dont-break-my-project] session hook failed:", err);
    }
  };

  for (const hookName of ["context", "compaction", "generate"]) {
    try {
      await ctx.session.hook(hookName, inject);
    } catch (err) {
      console.error("[dont-break-my-project] hook registration failed:", hookName, err);
    }
  }
}

export default {
  id: "dont-break-my-project",
  setup,
};
