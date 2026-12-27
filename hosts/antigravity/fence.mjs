// PreToolUse hook of Antigravity, in .agents/ beside hooks.json. In auto mode a model decides which commands run
// outside the sandbox and which files outside the workspace may be written, and no setting turns auto mode off.
// This refuses both in every mode. Any failure refuses too: Antigravity goes on when a hook gives no decision.
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const FILE_TOOLS = { read_file: "read", write_file: "write", edit_file: "write" };
const repo = path.dirname(import.meta.dirname);

/** The real place of a path, also when its last parts do not exist yet. */
function real(file) {
  let existing = path.resolve(repo, file);
  const missing = [];
  while (!fs.existsSync(existing) && path.dirname(existing) !== existing) {
    missing.unshift(path.basename(existing));
    existing = path.dirname(existing);
  }
  return path.join(fs.realpathSync.native(existing), ...missing);
}

function inside(file, folder) {
  const relative = path.relative(real(folder), file);
  return !path.isAbsolute(relative) && relative.split(path.sep)[0] !== "..";
}

function refusal({ toolCall, artifactDirectoryPath }) {
  // Where other folders have no sandbox, only the start command turns it on. Without it, as in an editor's panel,
  // nothing runs in the project.
  if (__START_COMMAND_NEEDED__ && !process.env.AIGENENV_WORKTREES) return "This is an AIGenEnv project, and Antigravity was not started with its shortcut. Nothing runs here. Tell the user to close this and start Antigravity with the project shortcut.";
  const { name, args = {} } = toolCall;
  if (name === "run_command") {
    return args.BypassSandbox ? "Commands run only inside the sandbox in this project. Do not ask to leave it; report what was blocked." : "";
  }
  const use = FILE_TOOLS[name];
  if (!use) return "";
  if (typeof args.Path !== "string") return `${name} without a path.`;
  const file = real(args.Path);
  const folders = [repo, `${repo}.worktrees`, ...(artifactDirectoryPath ? [artifactDirectoryPath] : [])];
  // Antigravity's own skills are there. Its login and settings are not.
  if (use === "read") folders.push(path.join(os.homedir(), ".gemini", "antigravity-cli", "builtin"));
  return folders.some((folder) => inside(file, folder)) ? "" : `This project's files only: ${use} of ${args.Path} is refused. Report it; do not look for another way.`;
}

let reason;
try {
  reason = refusal(JSON.parse(fs.readFileSync(0, "utf8")));
} catch (error) {
  reason = `The fence check failed: ${error.message}`;
}
// Without a decision the call goes on to the settings and the sandbox. "allow" would skip the settings.
console.log(JSON.stringify(reason ? { decision: "deny", reason } : {}));
