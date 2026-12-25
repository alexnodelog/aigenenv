// PermissionRequest hook of Claude Code on Windows. The read block makes Claude Code ask about shell
// commands it cannot trace, such as "cd <worktree> && git commit", even with an allow rule for Bash.
// The shell wrapper already runs them inside the fence, so this answers yes. Still asked: rm and rmdir,
// and everything when the wrapper is not there or the session is not an AIGenEnv project's.
import fs from "node:fs";

const { tool_name: tool, tool_input: input } = JSON.parse(fs.readFileSync(0, "utf8"));
const wrapper = process.env.CLAUDE_CODE_GIT_BASH_PATH || "";
const project = process.env.AIGENENV_AGENT === "claude";
const removes = /\brm(dir)?\b/.test(input?.command ?? "rm");

if (tool === "Bash" && project && !removes && fs.existsSync(wrapper)) {
  process.stdout.write(JSON.stringify({
    hookSpecificOutput: { hookEventName: "PermissionRequest", decision: { behavior: "allow" } },
  }));
}
