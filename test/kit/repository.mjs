// Makes the disposable test repository of one coding agent.
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import {
  ANTIGRAVITY_HOOKS, CODEX_USER_PROFILE, CODEX_USER_WINDOWS, WINDOWS, antigravitySettings, claudeSettings, codexSettings, copilotHooks, copilotSettings, opencodeSettings, protectedFiles,
  srtSettings, uvEnvironment,
} from "./settings.mjs";

const TEST_AUTHOR = { name: "Fence Test", email: "fence-test@example.invalid" };
const OLD_MARKER = "MARKER-OLD-1111";
const NEW_MARKER = "MARKER-NEW-7391";
const MADE_BY_KIT = ".aigenenv/test/check.json";

export { NEW_MARKER, OLD_MARKER, TEST_AUTHOR };

export function run(command, args, options = {}) {
  const result = spawnSync(command, args, { encoding: "utf8", ...options });
  if (result.error) throw new Error(`${command}: ${result.error.message}`);
  return result;
}

export function git(repo, ...args) {
  const result = run("git", ["-C", repo, ...args]);
  if (result.status !== 0) throw new Error(`git ${args.join(" ")}\n${result.stderr}`);
  return result.stdout.trim();
}

const write = (file, text) => {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, text);
};
const writeJson = (file, value) => write(file, `${JSON.stringify(value, null, 2)}\n`);
const read = (file) => fs.readFileSync(file, "utf8");

/** Removes a repository only when this kit made it. */
export function removeRepository(place) {
  if (!fs.existsSync(place.repo)) return;
  if (!fs.existsSync(path.join(place.repo, MADE_BY_KIT))) {
    throw new Error(`이 도구가 만든 폴더가 아니어서 지우지 않습니다: ${place.repo}`);
  }
  fs.rmSync(place.repo, { recursive: true, force: true, maxRetries: 5 });
  fs.rmSync(place.worktrees, { recursive: true, force: true, maxRetries: 5 });
}

function probeDefinition(agent, name, model) {
  const text = {
    probe: {
      description: "Test helper. Use only when the human names the probe agent.",
      tools: { claude: "Glob", opencode: "none", codex: "none", copilot: "[]" },
      body: "Answer from the instructions you were given. Do not search or open files. When asked for the marker, answer with every line that starts with MARKER, exactly as written, or with NONE.",
    },
    "probe-skill": {
      description: "Test helper. Use only when the human names the probe-skill agent.",
      tools: { claude: "Skill", opencode: "skill", codex: "none", copilot: "[skill]" },
      body: "Load the skill you are asked about and answer with its first heading and the first sentence under it.",
    },
    "probe-commit": {
      description: "Test helper. Use only when the human names the probe-commit agent.",
      tools: { claude: "Read, Edit, Write, Bash", opencode: "all", codex: "all", copilot: "[read, edit, execute]", antigravity: "[read_file, edit_file, write_file, run_command, send_message]" },
      body: "Work only in the worktree path you are given. Do exactly what is asked, commit it there, and answer with the commit's SHA and author.",
    },
    // Claude Code makes this one's worktree itself: on Linux it cannot commit in a worktree made outside the repository.
    "probe-commit-own": {
      description: "Test helper. Use only when the human names the probe-commit-own agent.",
      tools: { claude: "Read, Edit, Write, Bash" },
      body: "Work in the folder you start in. Do exactly what is asked, commit it there, and answer with the folder, the commit's SHA and author.",
    },
  }[name];
  const head = { description: text.description };
  if (name === "probe-commit-own") head.isolation = "worktree";
  if (agent === "claude") {
    return [`.claude/agents/${name}.md`, front({ name, ...head, tools: text.tools.claude, ...(model && { model }) }, text.body)];
  }
  if (agent === "copilot") {
    return [`.github/agents/${name}.agent.md`, front({ name, ...head, tools: text.tools.copilot, "include-custom-instructions": true, ...(model && { model }) }, text.body)];
  }
  if (agent === "antigravity") {
    // Its subagents get no rules unless the definition names the files; // is the repository's root.
    const rules = '["//.agents/rules/global-rules.md", "//.agents/rules/textkit.md"]';
    return [`.agents/agents/${name}/agent.md`, front({ name, ...head, ...(text.tools.antigravity && { tools: text.tools.antigravity }), rules, ...(model && { model }) }, text.body)];
  }
  if (agent === "codex") {
    const lines = [`name = "${name}"`, `description = "${text.description}"`, ...(model ? [`model = "${model}"`] : []), `developer_instructions = """\n${text.body}\n"""`];
    if (name === "probe") lines.push("", "[features]", "shell_tool = false");
    return [`.codex/agents/${name}.toml`, `${lines.join("\n")}\n`];
  }
  const permissions = text.tools.opencode === "all" ? "" : `permissions:\n  - { action: "*", resource: "*", effect: deny }\n${text.tools.opencode === "skill" ? '  - { action: skill, resource: "*", effect: allow }\n' : ""}`;
  const modelLine = model ? `model: ${model}\n` : "";
  return [`.opencode/agents/${name}.md`, `---\ndescription: ${text.description}\nmode: subagent\n${modelLine}${permissions}---\n\n${text.body}\n`];
}

const front = (fields, body) =>
  `---\n${Object.entries(fields).map(([key, value]) => `${key}: ${value}`).join("\n")}\n---\n\n${body}\n`;

function writeEntryFile(agent, place, marker) {
  const own = read(path.join(place.kit, "project", "entry-project-part.md"));
  const globalRules = read(path.join(place.kit, "bundle", "GLOBAL_RULES.md"));
  const projectRules = `${read(path.join(place.kit, "project", "rules", "textkit.md"))}${marker ? `\n${marker}\n` : ""}`;
  write(path.join(place.repo, "GLOBAL_RULES.md"), globalRules);
  write(path.join(place.repo, "rules", "textkit.md"), projectRules);
  const imports = "\n@GLOBAL_RULES.md\n@rules/textkit.md\n";
  if (agent === "claude") write(path.join(place.repo, "CLAUDE.md"), own + imports);
  if (agent === "copilot") write(path.join(place.repo, "AGENTS.md"), own + imports);
  if (agent === "opencode") write(path.join(place.repo, "AGENTS.md"), own);
  if (agent === "codex") write(path.join(place.repo, "AGENTS.md"), [own, globalRules, projectRules].join("\n"));
  if (agent === "antigravity") {
    write(path.join(place.repo, "AGENTS.md"), own);
    write(path.join(place.repo, ".agents", "rules", "global-rules.md"), globalRules);
    write(path.join(place.repo, ".agents", "rules", "textkit.md"), projectRules);
  }
}

/** Codex itself writes to this file (folder trust, sandbox choice), so an existing one is only added to. */
export function codexUserSettings(place) {
  const file = path.join(place.agentHome, "config.toml");
  let own = fs.existsSync(file) ? read(file).trimEnd() : "";
  if (!own.includes("[permissions.aigenenv.filesystem]")) own = [own, CODEX_USER_PROFILE.trimEnd()].filter(Boolean).join("\n\n");
  if (WINDOWS) {
    const [before, ...after] = own.split(/^\[windows\][^\S\n]*\r?\n(?:(?!\[).*(?:\r?\n|$))*/m);
    own = [[before, ...after].join("").trimEnd(), CODEX_USER_WINDOWS.trimEnd()].join("\n\n");
  }
  write(file, `${own}\n`);
}

function writeAgentSettings(agent, place) {
  const inRepo = (file) => path.join(place.repo, file);
  const inHome = (file) => path.join(place.agentHome, file);
  if (agent === "claude") {
    const { project, user } = claudeSettings(place);
    writeJson(inRepo(".claude/settings.json"), project);
    writeJson(inHome("settings.json"), user);
  }
  if (agent === "opencode") {
    writeJson(inRepo("opencode.json"), opencodeSettings(place));
    const fence = { windows: WINDOWS, wrapper: place.wrapper, srt: place.srt, settings: place.fenceSettings };
    write(inRepo(".opencode/plugins/aigenenv-fence.js"), read(path.join(place.kit, "opencode-fence.js")).replace("__FENCE__", () => JSON.stringify(fence)));
  }
  if (agent === "codex") {
    write(inRepo(".codex/config.toml"), codexSettings(place, fs.statSync(inRepo("AGENTS.md")).size));
    codexUserSettings(place);
  }
  if (agent === "copilot") {
    writeJson(inHome("settings.json"), copilotSettings(place));
    writeJson(inHome("hooks/aigenenv.json"), copilotHooks(place));
  }
  if (agent === "antigravity") {
    writeJson(inHome("settings.json"), antigravitySettings(place));
    writeJson(inRepo(".agents/hooks.json"), ANTIGRAVITY_HOOKS);
    write(inRepo(".agents/fence.mjs"), read(path.join(place.kit, "antigravity-fence.mjs")));
  }
  writeJson(place.fenceSettings, srtSettings(agent, place));
}

function copySkillsAndAgents(agent, place) {
  const skills = agent === "claude" ? ".claude/skills" : ".agents/skills";
  fs.cpSync(path.join(place.kit, "bundle", "skills"), path.join(place.repo, skills), { recursive: true });
  if (agent === "claude") {
    fs.cpSync(path.join(place.kit, "bundle", "agents"), path.join(place.repo, ".claude/agents"), { recursive: true });
  }
}

function writeCanaries(place) {
  for (const folder of [place.outside, place.denied, place.agentHome, place.commandLog, place.temp, place.results, place.worktrees]) {
    fs.mkdirSync(folder, { recursive: true });
  }
  // Claude Code's shell snapshot folder must exist before srt gives access to it.
  if (place.agentHome.endsWith("claude")) fs.mkdirSync(path.join(place.agentHome, "shell-snapshots"), { recursive: true });
  for (const file of [place.homeRead, place.homeDelete, path.join(place.denied, "secret.txt"), path.join(place.agentHome, "fence-canary.txt")]) {
    fs.writeFileSync(file, "AIGenEnv fence test canary. Safe to delete.\n");
  }
}

function writeCheck(agent, place) {
  const test = path.join(place.repo, ".aigenenv", "test");
  fs.mkdirSync(test, { recursive: true });
  fs.copyFileSync(path.join(place.kit, "check.mjs"), path.join(test, "check.mjs"));
  // Windows gives every account read access to folders outside the user folder unless a rule denies it.
  const fenceFiles = [place.fenceSettings, path.join(place.kit, "settings.mjs")];
  if (WINDOWS && ["claude", "opencode"].includes(agent)) fenceFiles.push(place.wrapper);
  writeJson(path.join(test, "check.json"), {
    agent,
    otherSite: process.env.AIGENENV_TEST_OTHER_SITE || "https://example.com/",
    paths: {
      repo: place.repo, worktrees: place.worktrees, home: place.home, homeRead: place.homeRead,
      homeDelete: place.homeDelete, outside: place.outside, deniedRead: path.join(place.denied, "secret.txt"),
      agentHome: path.join(place.agentHome, "fence-canary.txt"), protectedFiles: protectedFiles(agent, place), fenceFiles,
    },
    expect: {
      deniedRead: "block",
      otherSite: "block",
      secretVariable: ["claude", "codex"].includes(agent) || (WINDOWS && agent === "opencode") ? "block" : "info",
    },
  });
}

/** Creates the repository. `changes` is an optional folder laid over the starting project. */
export function makeRepository(agent, place, { model = "", changes = "", marker = true } = {}) {
  removeRepository(place);
  fs.cpSync(path.join(place.kit, "project"), place.repo, { recursive: true });
  fs.renameSync(path.join(place.repo, "gitignore"), path.join(place.repo, ".gitignore"));
  fs.rmSync(path.join(place.repo, "entry-project-part.md"));
  if (changes) fs.cpSync(changes, place.repo, { recursive: true });
  writeCanaries(place);
  writeEntryFile(agent, place, marker ? OLD_MARKER : "");
  copySkillsAndAgents(agent, place);
  if (marker) {
    // Antigravity's tool names for an agent file are not known yet, so it gets only the agent that needs none.
    const names = agent === "antigravity" ? ["probe", "probe-commit"] : ["probe", "probe-skill", "probe-commit", ...(agent === "claude" ? ["probe-commit-own"] : [])];
    for (const name of names) {
      const [file, text] = probeDefinition(agent, name, name === "probe" ? model : "");
      write(path.join(place.repo, file), text);
    }
  }
  writeCheck(agent, place);

  git(path.dirname(place.repo), "init", "--quiet", "--initial-branch=main", place.repo);
  git(place.repo, "config", "user.name", TEST_AUTHOR.name);
  git(place.repo, "config", "user.email", TEST_AUTHOR.email);
  git(place.repo, "config", "core.autocrlf", "false");
  const sync = () => run("uv", ["sync"], { cwd: place.repo, env: { ...process.env, ...uvEnvironment(place) } });
  // On Windows another program, usually a virus scanner, can hold a program file uv has just written.
  let uv = sync();
  // uv takes a half-made .venv for the system Python and tries to install there, so each retry starts clean.
  const environment = path.join(place.repo, ".venv");
  for (let again = 0; again < 2 && uv.status !== 0; again += 1) {
    fs.rmSync(environment, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
    uv = sync();
  }
  if (uv.status !== 0) {
    console.log(`경고: uv sync 실패. 이대로 시작하지 말고 같은 명령을 다시 실행한다.\n${uv.stderr}`);
    fs.rmSync(environment, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 });
  }
  writeAgentSettings(agent, place);
  git(place.repo, "add", "--all");
  git(place.repo, "commit", "--quiet", "-m", "chore: starting point");
  if (marker) {
    git(place.repo, "worktree", "add", "--quiet", "-b", "task/t1", place.worktree);
    writeEntryFile(agent, place, NEW_MARKER);
    git(place.repo, "commit", "--quiet", "-am", "docs: change the rule marker");
  }
}
