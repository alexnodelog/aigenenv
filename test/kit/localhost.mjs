// Shows what commands inside the fence can reach on this PC. No coding agent and no model.
import { spawn } from "node:child_process";
import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const KIT = path.dirname(fileURLToPath(import.meta.url));
const LIMIT_MS = 240000;

function runInFence(place, env, command) {
  return new Promise((done) => {
    const wrapper = process.env.AIGENENV_TEST_WRAPPER || place.wrapper;
    const child = spawn(wrapper, ["-c", command], { cwd: place.repo, env, timeout: LIMIT_MS, stdio: ["ignore", "pipe", "pipe"] });
    let text = "";
    child.stdout.on("data", (data) => { text += data; });
    child.stderr.on("data", (data) => { text += data; });
    child.on("error", (error) => done(String(error)));
    child.on("close", () => done(text.replaceAll("\r\n", "\n").trim()));
  });
}

export async function testLocalhost(place, env, saveResult) {
  const folder = path.join(place.repo, ".aigenenv", "test");
  if (!fs.existsSync(folder)) throw new Error("먼저 prepare claude 를 실행하세요.");
  fs.copyFileSync(path.join(KIT, "localhost-probe.mjs"), path.join(folder, "localhost-probe.mjs"));
  fs.copyFileSync(path.join(KIT, "localhost_probe.py"), path.join(folder, "localhost_probe.py"));

  // Stands for a program the person already runs on this PC.
  const outside = http.createServer((request, response) => response.end("outside"));
  await new Promise((ready) => outside.listen(0, "127.0.0.1", ready));
  const { port } = outside.address();

  const lan = Object.values(os.networkInterfaces()).flat().find((item) => item.family === "IPv4" && !item.internal);

  console.log("1~2분 걸립니다. 창이 잠깐 떴다 사라질 수 있습니다.");
  const lines = [`localhost  ${new Date().toISOString()}`];
  const add = (text) => { lines.push(text); console.log(text); };
  try {
    add(await runInFence(place, env, `node .aigenenv/test/localhost-probe.mjs ${port} ${lan ? lan.address : ""}`));
    add(await runInFence(place, env, "uv run python .aigenenv/test/localhost_probe.py"));
    const fence = await runInFence(place, env, "node .aigenenv/test/check.mjs");
    const kept = fence.includes("RESULT: PASS");
    add(`${kept ? "PASS" : "FAIL"}  L6  나머지 울타리는 그대로(차단 점검 전체)`);
    if (!kept) add(fence);
  } finally {
    outside.close();
  }
  const all = lines.join("\n");
  const passed = !/^FAIL/m.test(all) && ["L1", "L5", "L6"].every((id) => all.includes(`PASS  ${id}`));
  add(passed ? "RESULT: PASS" : "RESULT: FAIL");
  console.log(`저장: ${saveResult(place, "localhost", lines.join("\n"))}`);
  process.exitCode = passed ? 0 : 1;
}
