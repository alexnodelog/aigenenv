// OpenCode's plugin on a PC where the coding agents work only in AIGenEnv projects: every tool is refused elsewhere.
import fs from "node:fs";
import path from "node:path";
import { Plugin } from "@opencode/plugin";

const COPIES = ".worktrees";
const REASON = "On this PC coding agents work only in AIGenEnv projects, and this folder is none. Tell the user to open an AIGenEnv project, or to run the AIGenEnv install script again to change this choice.";
const isProject = (folder) => fs.existsSync(path.join(folder, ".aigenenv", "project.json"));

function inProject(folder) {
  for (let at = path.resolve(folder); ; at = path.dirname(at)) {
    if (isProject(at) || (at.endsWith(COPIES) && isProject(at.slice(0, -COPIES.length)))) return true;
    if (path.dirname(at) === at) return false;
  }
}

export default Plugin.define({
  id: "aigenenv-only-projects",
  async setup(ctx) {
    ctx.permission.hook("evaluate", (event) => {
      if (inProject(ctx.location.directory)) return;
      event.effect = "deny";
      event.message = REASON;
    });
  },
});
