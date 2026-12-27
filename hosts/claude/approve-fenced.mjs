// PermissionRequest hook of Claude Code on Windows. The read block makes Claude Code ask about shell
// commands it cannot trace, such as "cd <worktree> && git commit", even with an allow rule for Bash.
// The shell wrapper already runs them inside the fence, so this answers yes. Still asked: rm and rmdir
// anywhere but in the tasks' copies, and everything when the wrapper is not there or the session is not
// an AIGenEnv project's.
import fs from "node:fs";
import path from "node:path";

const { tool_name: tool, tool_input: input, cwd = "" } = JSON.parse(fs.readFileSync(0, "utf8"));
const wrapper = process.env.CLAUDE_CODE_GIT_BASH_PATH || "";
const project = process.env.AIGENENV_AGENT === "claude";
const command = input?.command ?? "rm";

// C:\projects\app, C:/projects/app and Git Bash's /c/projects/app are one folder. Windows ignores case.
const plain = (name) => name.replaceAll("\\", "/").replace(/^\/([a-z])(?=\/|$)/i, "$1:").toLowerCase();

/** Whether every rm in the command names files in the tasks' copies. What cannot be read for sure is a no. */
function removesOnlyInCopies() {
  if (!process.env.CLAUDE_PROJECT_DIR) return false;
  const copies = `${plain(process.env.CLAUDE_PROJECT_DIR)}.worktrees/`;
  const start = /^\s*cd\s+(["']?)([^"'\s;&|$`~*]+)\1\s*(?:&&|\n)/.exec(command);
  const rest = start ? command.slice(start[0].length) : command;
  if (/\b(cd|pushd|popd|eval|xargs|bash|sh)\b|-exec|\\\n/.test(rest)) return false;
  const absolute = (name) => /^[a-z]:\//.test(name);
  const place = (name, base) => path.posix.normalize(absolute(name) ? name : `${base}/${name}`);
  const here = start ? place(plain(start[2]), plain(cwd)) : plain(cwd);
  return [...rest.matchAll(/\brm(?:dir)?\b([^;&|\n)]*)/g)].every(([, words]) => {
    if (/[$`~{}<>(\\#]/.test(words)) return false;
    const names = words.trim().split(/\s+/).filter((word) => word && !/^-/.test(word)).map((word) => word.replace(/^(["'])(.*)\1$/, "$2"));
    return names.length > 0 && names.every((name) => !/["']/.test(name) && !/^\/(?![a-z]\/)/i.test(name)
      && place(plain(name), here).startsWith(copies) && place(plain(name), here).length > copies.length);
  });
}

const allowed = !/\brm(dir)?\b/.test(command) || removesOnlyInCopies();

if (tool === "Bash" && project && allowed && fs.existsSync(wrapper)) {
  process.stdout.write(JSON.stringify({
    hookSpecificOutput: { hookEventName: "PermissionRequest", decision: { behavior: "allow" } },
  }));
}
