// AIGenEnv fence plugin. Every shell command runs inside srt.
// Without this plugin opencode.json keeps the shell permission at "ask".
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { Plugin } from "@opencode/plugin";

const fence = __FENCE__;

function fenceRuns() {
  const probe = fence.windows
    ? spawnSync(fence.wrapper, ["-c", "exit 0"], { timeout: 60000 })
    : spawnSync(fence.srt, ["--settings", fence.settings, "-c", "exit 0"], { timeout: 60000 });
  return probe.status === 0;
}

const quote = (text) => `'${text.replaceAll("'", `'\\''`)}'`;

// The Windows shell wrapper writes its own, fuller line. Here the command's end is not seen.
function log(command) {
  const now = new Date();
  fs.mkdirSync(fence.log, { recursive: true });
  const file = path.join(fence.log, `commands-${now.toISOString().slice(0, 10)}.jsonl`);
  fs.appendFileSync(file, `${JSON.stringify({ time: now.toISOString(), agent: "opencode", cwd: process.cwd(), command, isolated: true })}\n`);
}

export default Plugin.define({
  id: "aigenenv-fence",
  async setup(ctx) {
    // Tells the Windows shell wrapper that this is a project's session, however OpenCode was started.
    process.env.AIGENENV_AGENT = "opencode";
    // OpenCode lists its models before a slow plugin is done, and then without the project's settings (host.py, check_local).
    const ready = !process.env.AIGENENV_LISTS_MODELS && fenceRuns();
    ctx.shell.hook("create.before", (event) => {
      if (fence.windows) {
        event.shell = fence.wrapper;
        return;
      }
      log(event.command);
      event.command = `${quote(fence.srt)} --settings ${quote(fence.settings)} -c ${quote(event.command)}`;
    });
    ctx.permission.hook("evaluate", (event) => {
      if (event.action === "shell" && event.effect === "ask" && ready) event.effect = "allow";
    });
  },
});
