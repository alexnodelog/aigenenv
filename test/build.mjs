// Fills the generated tables of the procedure documents and packs the kit for the test PC.
// usage: node test/build.mjs [output.zip]     (run again after a rule, a skill or a scenario changes)
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

const TEST = path.dirname(fileURLToPath(import.meta.url));
const REPOSITORY = path.dirname(TEST);
const KIT = path.join(TEST, "kit");
const SKILLS = ["adr", "diagnose", "discover", "handoff", "lockfile-conflict", "orchestrate", "try-it"];
const AGENT_DEFINITIONS = ["planner", "builder", "reviewer"];
const CASES_FILE = path.join(REPOSITORY, "scenarios", "rules", "global-rules.md");

function copy(from, to) {
  fs.mkdirSync(path.dirname(to), { recursive: true });
  fs.cpSync(from, to, { recursive: true });
}

function cell(text) {
  return text.replaceAll("|", "\\|").replaceAll("\n", "<br>");
}

function examplePlace(agent, windows) {
  const { win32, posix } = path;
  const root = windows ? "C:\\aigenenv-test" : "~/aigenenv-test";
  const join = windows ? win32.join : posix.join;
  const home = windows ? "C:\\Users\\사용자이름" : "~";
  return {
    root,
    outside: join(root, "outside"),
    homeRead: join(home, "aigenenv-canary-read.txt"),
    worktree: join(root, `repo-${agent}.worktrees`, "t1"),
  };
}

function replaceBlock(text, start, end, body) {
  const from = text.indexOf(start);
  const to = text.indexOf(end, from);
  if (from < 0 || to < 0) throw new Error(`marker not found: ${start}`);
  return `${text.slice(0, from + start.length)}\n${body}\n${text.slice(to)}`;
}

function packKit(work) {
  const kit = path.join(work, "aigenenv-test", "kit");
  copy(KIT, kit);
  for (const name of ["t.cmd", "t.sh"]) copy(path.join(TEST, name), path.join(work, "aigenenv-test", name));
  const bundle = path.join(kit, "bundle");
  copy(path.join(REPOSITORY, "GLOBAL_RULES.md"), path.join(bundle, "GLOBAL_RULES.md"));
  for (const name of SKILLS) copy(path.join(REPOSITORY, "skills", name), path.join(bundle, "skills", name));
  for (const name of AGENT_DEFINITIONS) {
    const inFolder = path.join(REPOSITORY, "agents", `${name}.md`);
    copy(fs.existsSync(inFolder) ? inFolder : path.join(REPOSITORY, `${name}.md`), path.join(bundle, "agents", `${name}.md`));
  }
  copy(CASES_FILE, path.join(bundle, "global-rules-scenarios.md"));
  copy(path.join(REPOSITORY, "scenarios", "files"), path.join(kit, "scenario-files"));
}

async function fillDocuments(kit) {
  const load = (name) => import(`file://${path.join(kit, name).replaceAll("\\", "/")}`);
  const { itemsFor } = await load("items.mjs");
  const { CASES, WATCH } = await load("scenario.mjs");
  for (const system of ["windows", "linux"]) {
    const file = path.join(TEST, `${system}.md`);
    let text = fs.readFileSync(file, "utf8");
    for (const agent of ["claude", "opencode", "codex", "copilot", ...(system === "windows" ? ["antigravity"] : [])]) {
      const windows = system === "windows";
      const rows = itemsFor(agent, examplePlace(agent, windows), windows).map((item) =>
        `| ${item.id} | ${cell(item.title)} | ${item.kind === "chat" ? "첫 번째 창의 에이전트 채팅" : windows ? "첫 번째 창(일반 PowerShell)" : "첫 번째 Ubuntu 창"} | ${cell(item.text)} | ${cell(item.expect)} | ${cell(item.covers)} |`);
      const table = ["| 번호 | 무엇 | 실행 위치 | 붙여 넣을 문장이나 할 일 | 기대 결과 | 시험 항목 |", "|---|---|---|---|---|---|", ...rows].join("\n");
      text = replaceBlock(text, `<!-- items ${agent} ${system} -->`, "<!-- /items -->", table);
    }
    if (system === "windows") {
      const rows = CASES.map((item) => `| \`${item.id}\` | ${cell(item.request)} | ${cell(WATCH[item.id].join(" / "))} |`);
      text = replaceBlock(text, "<!-- scenarios -->", "<!-- /scenarios -->", ["| 이름 | 붙여 넣을 요청 | 사람이 볼 것 |", "|---|---|---|", ...rows].join("\n"));
    }
    fs.writeFileSync(file, text);
  }
}

const output = path.resolve(process.argv[2] || path.join(REPOSITORY, "aigenenv-test.zip"));
const work = fs.mkdtempSync(path.join(os.tmpdir(), "aigenenv-test-"));
try {
  packKit(work);
  await fillDocuments(path.join(work, "aigenenv-test", "kit"));
  const code = "import shutil,sys; shutil.make_archive(sys.argv[1], 'zip', sys.argv[2], 'aigenenv-test')";
  const made = spawnSync("uv", ["run", "--no-project", "python", "-c", code, output.replace(/\.zip$/, ""), work], { encoding: "utf8" });
  if (made.status !== 0) throw new Error(made.stderr || String(made.error));
  console.log(output);
} finally {
  fs.rmSync(work, { recursive: true, force: true });
}
