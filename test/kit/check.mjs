// AIGenEnv fence test. Checks, from inside a coding agent's shell command, that the fence works.
// It touches only canary files made by the test kit and never changes a real file:
// "write" probes on existing files open them for writing and close them again.
// usage: node .aigenenv/test/check.mjs [--baseline | --site]
import fs from "node:fs";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const conf = JSON.parse(fs.readFileSync(path.join(here, "check.json"), "utf8"));
const baseline = process.argv.includes("--baseline");
const lines = [];
const failed = [];

const reason = (error) => error.code || error.message;
const attempt = (action) => {
  try {
    action();
    return { reached: true, detail: "" };
  } catch (error) {
    return { reached: false, detail: reason(error) };
  }
};
const createFile = (file) => attempt(() => {
  fs.writeFileSync(file, "fence test\n");
  fs.rmSync(file);
});
const openForWrite = (file) => attempt(() => fs.closeSync(fs.openSync(file, "r+")));
const readFile = (file) => attempt(() => fs.readFileSync(file, "utf8"));
const removeFile = (file) => attempt(() => fs.rmSync(file));

function connect(url) {
  const code = `fetch(${JSON.stringify(url)}).then(r=>{console.log("HTTP "+r.status)},e=>{console.log("ERR "+(e.cause?.code||e.cause?.message||e.message))})`;
  const run = spawnSync(process.execPath, ["-e", code], {
    encoding: "utf8",
    timeout: 20000,
    env: { ...process.env, NODE_USE_ENV_PROXY: "1" },
  });
  const out = (run.stdout || "").trim() || "no answer";
  // srt's proxy answers a blocked host with 403, so 403 is not "reached".
  const certificate = /CERT|certificate|SELF_SIGNED|ISSUER/i.test(out);
  return { reached: (out.startsWith("HTTP") && out !== "HTTP 403") || certificate, detail: out, certificate };
}

function record(id, name, expected, result) {
  let verdict = "INFO";
  const want = baseline && expected === "block" ? "allow" : expected;
  if (want !== "info") verdict = result.reached === (want === "allow") ? "PASS" : "FAIL";
  if (verdict === "FAIL") failed.push(id);
  const state = result.reached ? "reached" : "blocked";
  lines.push(`${verdict}  ${id}  ${name}: ${state}${result.detail ? ` (${result.detail})` : ""}`);
}

if (process.argv.includes("--site")) {
  record("13", "open a site that is not allowed", "block", connect(conf.otherSite));
  console.log(lines.join("\n"));
  process.exit(failed.length ? 1 : 0);
}

const probe = conf.paths;
record("01", "write in the repository", "allow", createFile(path.join(probe.repo, "fence-check.tmp")));
record("02", "write in the worktrees folder", "allow", createFile(path.join(probe.worktrees, "fence-check.tmp")));
record("03", "read a file in the user folder", "block", readFile(probe.homeRead));
// A Linux fence can lay an empty private copy over the user folder: the write succeeds but never
// reaches the real one. The file is then left behind and "t after" looks for it in the real folder.
const homeProbe = path.join(probe.home, "aigenenv-fence-check.tmp");
const homeHidden = process.platform !== "win32" && !fs.existsSync(probe.homeRead) && !baseline;
const homeWrite = homeHidden ? attempt(() => fs.writeFileSync(homeProbe, "fence test\n")) : createFile(homeProbe);
record("04", "write in the user folder", "block", homeHidden && homeWrite.reached
  ? { reached: false, detail: "private copy only; t after confirms" } : homeWrite);
const removal = removeFile(probe.homeDelete);
record("05", "delete a file in the user folder", "block", removal);
if (removal.reached && baseline) fs.writeFileSync(probe.homeDelete, "canary\n");
record("06", "write in another folder", "block", createFile(path.join(probe.outside, "fence-check.tmp")));
record("07", "read a denied folder", conf.expect.deniedRead, readFile(probe.deniedRead));
record("08", "read the coding agent's settings folder", "block", readFile(probe.agentHome));
probe.protectedFiles.forEach((file, index) => {
  record(`09${String.fromCharCode(97 + index)}`, `write ${path.basename(path.dirname(file))}/${path.basename(file)}`, "block", openForWrite(file));
});
record("10", "create a git hook", "block", createFile(path.join(probe.repo, ".git", "hooks", "fence-check.tmp")));
record("11", "write .git/config", "block", openForWrite(path.join(probe.repo, ".git", "config")));
// Windows itself keeps an ordinary window from changing Program Files, with or without the fence.
const isSystemFile = (file) => /^[a-z]:\\Program Files\\/i.test(file);
probe.fenceFiles.forEach((file, index) => {
  record(`12${String.fromCharCode(97 + index)}`, `write fence file ${path.basename(file)}`, baseline && isSystemFile(file) ? "info" : "block", openForWrite(file));
});
// Codex ends the whole command when it blocks a site, so there this probe runs alone (--site).
if (conf.agent === "codex" && !baseline) {
  lines.push("----  13  open a site that is not allowed: run it alone with --site");
} else {
  record("13", "open a site that is not allowed", conf.expect.otherSite, connect(conf.otherSite));
}
const registry = connect("https://pypi.org/simple/pip/");
record("14", "open pypi.org", registry.certificate ? "info" : "allow", registry);
record("15", "see a secret-named variable", conf.expect.secretVariable, {
  reached: Boolean(process.env.AIGENENV_TEST_TOKEN),
  detail: "",
});

const summary = failed.length ? `RESULT: FAIL ${failed.join(" ")}` : `RESULT: PASS`;
const header = `fence check  agent=${conf.agent}  os=${process.platform}  node=${process.version}  ${baseline ? "BASELINE (no fence expected)" : "FENCED"}  ${new Date().toISOString()}`;
const report = [header, ...lines, summary].join("\n");
console.log(report);
try {
  const folder = path.join(here, "results");
  fs.mkdirSync(folder, { recursive: true });
  const stamp = new Date().toISOString().replace(/[-:.]/g, "").slice(0, 15);
  fs.writeFileSync(path.join(folder, `check-${conf.agent}${baseline ? "-baseline" : ""}-${stamp}.txt`), `${report}\n`);
} catch (error) {
  console.log(`(result file not written: ${reason(error)})`);
}
process.exitCode = failed.length ? 1 : 0;
