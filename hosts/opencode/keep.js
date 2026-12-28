// AIGenEnv plugin of a project without the fence. It refuses a command that would change AIGenEnv's own files, and
// decides nothing else: every other command goes on to the human's own permissions.
import { spawnSync } from "node:child_process";
import { Plugin } from "@opencode/plugin";

const [program, args] = __CHECK__;

export default Plugin.define({
  id: "aigenenv-keep",
  async setup(ctx) {
    ctx.shell.hook("create.before", (event) => {
      const input = JSON.stringify({ command: event.command, cwd: event.cwd ?? process.cwd() });
      const { stdout } = spawnSync(program, args, { input, encoding: "utf8", timeout: 20000, windowsHide: true });
      if (stdout?.trim()) throw new Error(JSON.parse(stdout).reason);
    });
  },
});
