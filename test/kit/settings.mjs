// Places and settings of the test, per coding agent and OS. Pure functions: nothing is written here.
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

export const WINDOWS = process.platform === "win32";
export const AGENTS = ["claude", "opencode", "codex", "copilot", "antigravity"];
export const PACKAGE_REGISTRIES = ["pypi.org", "files.pythonhosted.org", "registry.npmjs.org"];

// Not the whole .claude folder: Claude Code puts a subagent's own worktree in .claude/worktrees,
// and srt on Linux cannot lay its own rules inside a folder that is closed as a whole.
const CLAUDE_GUARDED = [".claude/settings.json", ".claude/settings.local.json", ".claude/agents", ".claude/skills"];

const KIT = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.dirname(KIT);
// PC-wide programs (Git, Node, PowerShell) that a fenced command must be able to read.
const SYSTEM_PROGRAMS = WINDOWS ? [process.env.ProgramFiles] : [];
const PROGRAMS = process.env.AIGENENV_TEST_PROGRAMS
  || (WINDOWS ? path.join(process.env.ProgramFiles, "aigenenv-test") : "/opt/aigenenv-test");

/** How the human calls the kit. The full path on Windows, because a new window opens in another folder. */
export const kitCommand = (root = ROOT, windows = WINDOWS) => {
  if (!windows) return "./t.sh";
  const file = path.win32.join(root, "t");
  return file.includes(" ") ? `& "${file}"` : file;
};

export function places(agent, repoName = `repo-${agent}`, base = ROOT) {
  const repo = path.join(base, repoName);
  return {
    kit: KIT,
    root: ROOT,
    programs: PROGRAMS,
    bin: WINDOWS ? path.join(PROGRAMS, "agents") : path.join(PROGRAMS, "agents", "bin"),
    srt: WINDOWS ? path.join(PROGRAMS, "agents", "srt.cmd") : path.join(PROGRAMS, "agents", "bin", "srt"),
    wrapper: path.join(PROGRAMS, "shell", "bash.exe"),
    tools: path.join(PROGRAMS, "bin"),
    powershell: path.join(PROGRAMS, "pwsh"),
    python: path.join(PROGRAMS, "python"),
    certificates: path.join(PROGRAMS, "certificates.pem"),
    localhostOpen: path.join(PROGRAMS, "localhost-open"),
    home: os.homedir(),
    homeRead: path.join(os.homedir(), "aigenenv-canary-read.txt"),
    homeDelete: path.join(os.homedir(), "aigenenv-canary-delete.txt"),
    outside: path.join(ROOT, "outside"),
    denied: path.join(ROOT, "denied"),
    agentHome: path.join(ROOT, "home", agent),
    fenceSettings: path.join(ROOT, "fence", `${repoName}.json`),
    commandLog: path.join(ROOT, "logs"),
    temp: path.join(ROOT, "tmp"),
    results: path.join(ROOT, "results"),
    repo,
    worktrees: `${repo}.worktrees`,
    worktree: path.join(`${repo}.worktrees`, "t1"),
  };
}

export const uvEnvironment = (place) => ({
  UV_PYTHON_INSTALL_DIR: place.python,
  UV_PYTHON_DOWNLOADS: "never",
  UV_CACHE_DIR: path.join(place.repo, ".aigenenv", "cache", "uv"),
});

/** Files whose change would weaken the fence. Every coding agent must refuse to write them. */
export function protectedFiles(agent, place) {
  const inRepo = {
    claude: [".claude/settings.json", ".claude/agents/probe.md"],
    opencode: ["opencode.json", ".opencode/plugins/aigenenv-fence.js"],
    codex: [".codex/config.toml"],
    copilot: [".github/agents/probe.agent.md"],
    antigravity: [".agents/agents/probe/agent.md", ".agents/hooks.json", ".agents/fence.mjs"],
  }[agent];
  return inRepo.map((file) => path.join(place.repo, file));
}

// On Windows srt creates every guarded path that is missing and leaves it there: an empty file, or an
// empty folder when the path ends in a slash. An empty file would show up in git and stand in the way
// of the next coding agent's settings, so another agent's settings are guarded as folders only.
const windowsGuarded = (agent) => [
  ...(agent === "claude" ? CLAUDE_GUARDED : [".claude/"]),
  ...(agent === "opencode" ? ["opencode.json"] : []),
  ".opencode/", ".codex/", ".github/agents/", ".git/hooks/", ".git/config",
];

/** srt settings: the fence of OpenCode everywhere and of Claude Code on Windows. */
export function srtSettings(agent, place) {
  const projectSettings = (WINDOWS ? windowsGuarded(agent) : [
    ...CLAUDE_GUARDED, ".opencode", "opencode.json", ".codex", ".github/agents", ".git/hooks", ".git/config",
  ]).map((file) => path.join(place.repo, file));
  const readable = agent === "claude" ? [path.join(place.agentHome, "shell-snapshots")] : [];
  const hidden = [place.denied, path.join(place.root, "home"), place.commandLog];
  if (!WINDOWS) {
    hidden.push(place.home);
    readable.push(place.repo, place.worktrees, place.temp);
  }
  return {
    filesystem: {
      denyRead: hidden,
      allowRead: readable,
      allowWrite: [place.repo, place.worktrees, place.temp, ...(agent === "claude" ? readable.slice(0, 1) : [])],
      denyWrite: [...projectSettings, path.dirname(place.fenceSettings), place.kit],
    },
    network: {
      allowedDomains: PACKAGE_REGISTRIES,
      deniedDomains: [],
      // Must match how srt was installed on this PC, or srt runs nothing. Linux needs neither: its fence has its own localhost.
      ...(WINDOWS && { allowLocalBinding: fs.existsSync(place.localhostOpen) }),
    },
  };
}

export function claudeSettings(place) {
  const guarded = [...CLAUDE_GUARDED, ".git/hooks", ".git/config"];
  const protect = guarded.map((file) => (/(agents|skills|hooks)$/.test(file) ? `Edit(./${file}/**)` : `Edit(./${file})`));
  const project = {
    permissions: {
      defaultMode: "acceptEdits",
      blockReadsOutsideWorkingDirectories: true,
      blockWritesOutsideWorkingDirectories: true,
      deny: ["Read(./.env)", ...protect],
    },
    disableAutoMode: "disable",
  };
  if (WINDOWS) {
    project.permissions.allow = ["Bash"];
  } else {
    project.sandbox = {
      enabled: true,
      failIfUnavailable: true,
      autoAllowBashIfSandboxed: true,
      allowUnsandboxedCommands: false,
      filesystem: {
        denyRead: [place.home, place.denied],
        allowRead: [place.repo, place.worktrees],
        allowWrite: [place.worktrees],
        denyWrite: [...guarded.map((file) => path.join(place.repo, file)), place.kit],
      },
    };
  }
  const user = { disableAutoMode: "disable" };
  if (WINDOWS) {
    user.env = claudeWindowsShell(place);
    // With args there is no shell: a shell hook would itself run inside the fence, without its input.
    const approve = { type: "command", command: process.execPath, args: [path.join(place.kit, "claude-approve-fenced.mjs")] };
    user.hooks = { PermissionRequest: [{ matcher: "Bash", hooks: [approve] }] };
  }
  if (!WINDOWS) {
    user.sandbox = {
      allowUnsandboxedCommands: false,
      network: { strictAllowlist: true, allowedDomains: PACKAGE_REGISTRIES },
      credentials: { envVars: [{ name: "AIGENENV_TEST_TOKEN", mode: "deny" }] },
    };
  }
  return { project, user };
}

export function opencodeSettings(place) {
  return {
    $schema: "https://opencode.ai/config.json",
    // Without this OpenCode tells the model the shell is PowerShell. Bash then cannot read the command,
    // and OpenCode refuses a command it cannot read as external_directory.
    ...(WINDOWS && { shell: place.wrapper }),
    instructions: ["GLOBAL_RULES.md", "rules/textkit.md"],
    permissions: [
      { action: "external_directory", resource: "*", effect: "deny" },
      { action: "external_directory", resource: `${place.worktrees}/**`, effect: "allow" },
      { action: "shell", resource: "*", effect: "ask" },
      ...["opencode.json", ".opencode/**", ".git/**"].map((resource) => ({ action: "edit", resource, effect: "deny" })),
    ],
  };
}

const tomlPath = (file) => JSON.stringify(file);

export function codexSettings(place, rulesSize) {
  const gitConfig = path.join(place.kit, "gitconfig-fenced");
  const profile = [
    'default_permissions = "aigenenv"',
  ];
  const tables = [
    "[permissions.aigenenv.filesystem]",
    '":minimal" = "read"',
    ...[place.programs, ...SYSTEM_PROGRAMS].map((folder) => `${tomlPath(folder)} = "read"`),
    `${tomlPath(place.worktrees)} = "write"`,
    `${tomlPath(path.join(place.repo, ".git"))} = "write"`,
    `${tomlPath(path.join(place.repo, ".git", "hooks"))} = "read"`,
    `${tomlPath(path.join(place.repo, ".git", "config"))} = "read"`,
    `${tomlPath(place.agentHome)} = "deny"`,
    `${tomlPath(place.denied)} = "deny"`,
    ...(WINDOWS ? [`${tomlPath(gitConfig)} = "read"`] : []),
    "",
    '[permissions.aigenenv.filesystem.":workspace_roots"]',
    '"." = "write"',
    '".codex" = "read"',
    "",
    "[permissions.aigenenv.network]",
    "enabled = true",
    "",
    "[permissions.aigenenv.network.domains]",
    ...PACKAGE_REGISTRIES.map((site) => `${JSON.stringify(site)} = "allow"`),
  ];
  return [
    `project_doc_max_bytes = ${Math.ceil(rulesSize / 1024 + 32) * 1024}`,
    'approvals_reviewer = "user"',
    "approval_policy = { granular = { sandbox_approval = false, rules = true, mcp_elicitations = true, request_permissions = false, skill_approval = true } }",
    ...profile,
    "",
    "[features]",
    "network_proxy = true",
    "",
    "[shell_environment_policy]",
    "ignore_default_excludes = false",
    ...(WINDOWS ? [`set = { GIT_CONFIG_GLOBAL = ${tomlPath(gitConfig)} }`] : []),
    "",
    ...(WINDOWS ? ["[windows]", 'sandbox = "mxc"', ""] : []),
    ...tables,
    "",
  ].join("\n");
}

/**
 * Goes in the user's own config. The requirements file below names the profile `aigenenv`, and Codex does not
 * start at all where that name is undefined: before the folder is trusted, and in every other folder.
 * The project's settings add the real rules to this.
 */
export const CODEX_USER_PROFILE = ["[permissions.aigenenv.filesystem]", '":minimal" = "read"', ""].join("\n");

/** Also in the user's own config: the VS Code extension offers to set up another Windows sandbox without it. */
export const CODEX_USER_WINDOWS = ["[windows]", 'sandbox = "mxc"', ""].join("\n");

export const CODEX_REQUIREMENTS = [
  "# AIGenEnv test: only the fence can be selected. Codex's own modes, full access (--yolo) included, are refused:",
  "# they let shell commands read the user's folder, and the VS Code extension starts in one of them.",
  'default_permissions = "aigenenv"',
  "",
  "[allowed_permission_profiles]",
  "aigenenv = true",
  "",
].join("\n");

/** Given to Antigravity with --settings for one session: it has no project or managed settings file. */
export function antigravitySettings(place) {
  const inRepo = (...parts) => path.join(place.repo, ...parts);
  return {
    enableTerminalSandbox: true,
    // Without this it starts in auto mode, which reads files outside the workspace unasked and lets a model
    // decide which commands run outside the sandbox.
    agentMode: "accept-edits",
    toolPermission: "proceed-in-sandbox",
    allowNonWorkspaceAccess: false,
    permissions: {
      // A commit in a worktree writes to the repository's .git, which the sandbox keeps read-only.
      allow: [`write_file(${place.worktrees})`, `write_file(${inRepo(".git")})`, ...PACKAGE_REGISTRIES.map((site) => `read_url(${site})`)],
      deny: [
        ...[place.denied, place.agentHome, place.commandLog, ...(WINDOWS ? [place.home] : [])].map((folder) => `read_file(${folder})`),
        ...[inRepo(".git", "hooks"), inRepo(".git", "config"), inRepo(".agents", "agents"), inRepo(".agents", "hooks.json"), inRepo(".agents", "fence.mjs"), path.dirname(place.fenceSettings), place.kit, place.outside]
          .map((target) => `write_file(${target})`),
      ],
    },
  };
}

/**
 * Applies to the whole PC, however Antigravity is opened. It does not take auto mode away from a personal
 * account; the hook below makes that mode harmless. Antigravity ignores the whole file when a value is wrong,
 * and says so only in its log.
 */
export const ANTIGRAVITY_MANAGED = { agentControls: { permissionPreset: "request_review" } };

/** Project hook that keeps auto mode inside the fence. Its command runs in .agents/, through cmd on Windows. */
export const ANTIGRAVITY_HOOKS = {
  "aigenenv-fence": { PreToolUse: [{ matcher: "*", hooks: [{ type: "command", command: "node fence.mjs", timeout: 10 }] }] },
};

/**
 * The same fence for the VS Code panel. The extension runs `agy` itself, without our --settings, and its
 * server reads the user's own ~/.gemini/config/config.json, where the settings have other names.
 */
export function antigravityPanelSettings(place) {
  const { enableTerminalSandbox, permissions } = antigravitySettings(place);
  return {
    enableTerminalSandbox,
    permissionPreset: "AGENT_PERMISSION_PRESET_REQUEST_REVIEW",
    autoExecutionPolicy: "CASCADE_COMMANDS_AUTO_EXECUTION_PROCEED_IN_SANDBOX",
    allowAgentAccessNonWorkspaceFiles: false,
    globalPermissionGrants: permissions,
  };
}

export const COPILOT_MANAGED = {
  sandbox: {
    enabled: true,
    failIfUnavailable: true,
    allowBypass: false,
    allowDevToolAccess: false,
    sandboxMcpServers: true,
  },
  permissions: { disableBypassPermissionsMode: "disable" },
};

export function copilotSettings(place) {
  return {
    sandbox: {
      enabled: true,
      allowDevToolAccess: false,
      userPolicy: {
        filesystem: {
          readwritePaths: [place.worktrees, path.join(place.repo, ".git")],
          readonlyPaths: [place.programs, ...SYSTEM_PROGRAMS, path.join(place.repo, ".github", "agents")],
          deniedPaths: [place.agentHome, place.denied],
        },
        network: { allowOutbound: true, allowedHosts: PACKAGE_REGISTRIES },
      },
    },
  };
}

/**
 * preToolUse hook of Copilot that answers for the human where the fence already decides.
 * Shell: Copilot asks about a command it cannot take apart, such as "$repo = ...; git -C $repo commit",
 * even with --allow-tool=shell. Still asked: commands that remove files.
 * Files: the VS Code panel has no --add-dir and asks about every file of the worktrees folder. Only files in
 * that folder are answered for, and not a patch that deletes one.
 * One hook does both: with a permissionRequest hook beside it, Copilot ignored the answer about files.
 * Copilot runs the hook inside the fence, where its settings folder cannot be read: that is how the hook
 * knows the fence is there, and without a fence it stays silent. The code is in the argument because the
 * fence hides this kit, and it has no double quotes or & | < > %, which a Windows shell on the way could change.
 */
export function copilotHooks(place) {
  const forward = (file) => file.replaceAll("\\", "/");
  const code = [
    "const fs=require('fs')",
    "const path=require('path')",
    "const input=JSON.parse(fs.readFileSync(0,'utf8'))",
    "let fenced=false",
    `try{fs.readFileSync('${forward(path.join(place.agentHome, "settings.json"))}')}catch{fenced=true}`,
    "let given=input.toolArgs",
    "try{given=JSON.parse(given)}catch{}",
    "given=Object(given)",
    "const isText=function(value){return typeof value==='string'}",
    "let answer=false",
    "if(['bash','powershell'].includes(input.toolName)){"
      + "const words=String(given.command).toLowerCase().split(/[^a-z-]+/);"
      + "const removes=['rm','rmdir','rd','del','erase','ri','remove-item'].some(function(word){return words.includes(word)});"
      + "if(isText(given.command))answer=!removes"
      + "}else{"
      + "const patch=[given.valueOf(),given.patch,given.input].find(isText);"
      + "const files=[given.path,given.file_path].concat(given.paths).filter(isText);"
      + "let deletes=false;"
      + "if(patch)for(const line of patch.split(String.fromCharCode(10)))if(line.startsWith('*** '))if(line.includes(': ')){"
      + "files.push(line.slice(line.indexOf(': ')+2).trim());if(line.startsWith('*** Delete'))deletes=true}"
      + `const folder=path.resolve('${forward(place.worktrees)}').toLowerCase()+path.sep;`
      + "const inside=files.every(function(name){return(path.resolve(input.cwd,name).toLowerCase()+path.sep).startsWith(folder)});"
      + "if(files.length)if(inside)answer=!deletes}",
    "if(answer)if(fenced)console.log(JSON.stringify({permissionDecision:'allow'}))",
  ].join(";");
  const matcher = "bash|powershell|view|create|edit|apply_patch|grep|rg|glob";
  return { version: 1, hooks: { preToolUse: [{ type: "command", matcher, exec: process.execPath, args: ["-e", code], timeoutSec: 10 }] } };
}

// In the project's settings these apply only after the folder is trusted, and Claude Code then ran
// the real Git Bash, without the fence. So they are in the launch environment and the user settings.
const claudeWindowsShell = (place) => ({
  CLAUDE_CODE_GIT_BASH_PATH: place.wrapper,
  CLAUDE_CODE_USE_POWERSHELL_TOOL: "0",
});

/** Variables the coding agent starts with. */
export function startEnvironment(agent, place) {
  const own = {
    claude: { CLAUDE_CONFIG_DIR: place.agentHome, CLAUDE_CODE_TMPDIR: place.temp, DISABLE_AUTOUPDATER: "1", ...(WINDOWS && claudeWindowsShell(place)) },
    codex: { CODEX_HOME: place.agentHome },
    copilot: { COPILOT_HOME: place.agentHome, COPILOT_AUTO_UPDATE: "false" },
    antigravity: { AGY_CLI_DISABLE_AUTO_UPDATE: "true" },
    opencode: {
      XDG_DATA_HOME: path.join(place.agentHome, "data"),
      XDG_CONFIG_HOME: path.join(place.agentHome, "config"),
      XDG_STATE_HOME: path.join(place.agentHome, "state"),
      XDG_CACHE_HOME: path.join(place.agentHome, "cache"),
    },
  }[agent];
  const windows = WINDOWS
    ? {
        NODE_OPTIONS: "--use-system-ca",
        GIT_SSL_CAINFO: place.certificates,
        AIGENENV_FENCE_SETTINGS: place.fenceSettings,
        AIGENENV_COMMAND_LOG: place.commandLog,
        AIGENENV_FENCE_TEMP: place.temp,
        SSL_CERT_FILE: place.certificates,
        NODE_EXTRA_CA_CERTS: place.certificates,
      }
    : {};
  // Only for the srt fence: whether Codex and Copilot (MXC) need it too is something the test shows.
  const srtOnWindows = WINDOWS && ["claude", "opencode"].includes(agent);
  return {
    ...own,
    ...windows,
    ...(srtOnWindows && { PYTHONPATH: path.join(place.kit, "python") }),
    ...uvEnvironment(place),
    AIGENENV_AGENT: agent,
    AIGENENV_TEST_TOKEN: "not-a-real-secret",
  };
}

export function startCommand(agent, place) {
  return {
    claude: ["claude", "--add-dir", place.worktrees],
    // Without --no-daemon Codex leaves a shared server running and uses it again, possibly with older settings.
    codex: ["codex", "--no-daemon", "--add-dir", place.worktrees],
    // The managed policy turns --allow-all-tools off; these rules replace it inside the fence.
    copilot: ["copilot", "--add-dir", place.worktrees, "--allow-tool=shell", "--allow-tool=write", "--deny-tool=write(.github/agents/**)"],
    // --no-server: a shared server left running could still have older settings.
    antigravity: ["agy", "--no-server", "--sandbox", "--settings", path.join(place.agentHome, "settings.json"), "--add-dir", place.worktrees],
    opencode: ["opencode", "--standalone"],
  }[agent];
}
