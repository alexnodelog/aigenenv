// The hook of a PC where the coding agents work only in AIGenEnv projects. It refuses every tool in any other folder.
// The install script puts it where only an administrator can change it, and each agent calls it before a tool runs.
import fs from "node:fs";
import path from "node:path";

const agent = process.argv[2];
const COPIES = ".worktrees"; // a project's task folders are beside it, in <project>.worktrees
const REASON = "On this PC coding agents work only in AIGenEnv projects, and this folder is none. Nothing runs here. Tell the user to open an AIGenEnv project, or to run the AIGenEnv install script again to change this choice.";

const isProject = (folder) => fs.existsSync(path.join(folder, ".aigenenv", "project.json"));

function inProject(folder) {
  for (let at = path.resolve(folder); ; at = path.dirname(at)) {
    if (isProject(at) || (at.endsWith(COPIES) && isProject(at.slice(0, -COPIES.length)))) return true;
    if (path.dirname(at) === at) return false;
  }
}

let refused = true; // also when the input cannot be read
try {
  const input = JSON.parse(fs.readFileSync(0, "utf8"));
  // Antigravity starts a hook in the hook's own folder and names the open folders. The others name the one they work in.
  const folders = agent === "antigravity" ? input.workspacePaths : [input.cwd];
  refused = !folders.length || !folders.every(inProject);
} catch {}

if (agent === "antigravity") console.log(JSON.stringify(refused ? { decision: "deny", reason: REASON } : {}));
else if (agent === "copilot") {
  if (refused) console.log(JSON.stringify({ permissionDecision: "deny", permissionDecisionReason: REASON }));
} else if (refused) {
  console.error(REASON);
  process.exitCode = 2;
}
