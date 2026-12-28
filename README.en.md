# AIGenEnv

[한국어](README.md) | **English**

*Translated from the Korean README, which is the original. The installer's messages and the manuals are in Korean only for now.*

### AI writes the code now. The hard part is finishing with an app that really works.

Working out what to build, choosing the technology, checking that it is built properly and safe, and getting it to the people who will use it: this is where people who have never built software get stuck.

**AIGenEnv stays with you from planning through development to release.** During development, too, it does not just leave things to the AI. The work is split into small tasks, tests are written first, and a different AI from the one that built it does the review. Having AI build while people stay responsible for direction and quality is called **agentic engineering**.

> Made by a former developer for public officials with no development experience. The aim is to let the people who know the work best build the apps they need themselves, all the way to the end.

A set of rules, skills and install scripts that lets people who never learned to code go from planning to release by asking a coding agent in plain words. AIGenEnv is free; what the coding agent costs is separate.
A coding agent is an AI, such as Claude Code or Codex, that creates files and runs commands on your own PC.

> **This is a test release.** We are looking for people to try it early and tell us what they think. Do not use it yet for important work or real personal data. If you get stuck, please write it in [Issues](https://github.com/alexnodelog/aigenenv/issues).
>
> **Installation is not open yet.** The install commands in this document will work once the v0.1.0 test release is published. The AIGenEnv menu and the light install will arrive with it.

## Why AIGenEnv

**1. You don't need to know the technology. You just answer questions.**<br>
It does not ask "Which language should I use?" It asks who will use the app, where and for what, then proposes a suitable technology and a way to release it, with reasons. You answer, try it, and approve.

**2. It protects your PC while you build.**<br>
A coding agent runs commands directly on your PC. One wrong command can delete documents that have nothing to do with the app. AIGenEnv lets the agent's commands write and delete files only inside the project folder. This is not a request to the AI; it is enforced by the operating system, such as Windows (this is called isolation).

**3. Security starts with the first question, not with a check at the end.**<br>
The secure development criteria of Korea's Ministry of the Interior and Safety and KISA are spread across planning, design, building and review. Weaknesses in the code, parts with known vulnerabilities and passwords left in by mistake are checked automatically, and web apps are checked for accessibility too.
Performance checks and vulnerability scans of a running web app are being prepared.

**4. You end up with more than an app: there is also evidence an institution can review.**<br>
What was built and why (requirements), how the work was split (plan), why each technology was chosen (decision records) and what was tested (test and check results for each release) are all kept as files.
A feature that turns these records into documents like those a contractor delivers (requirements, design, test results, security check results, an adoption report and more) is being prepared.

## How this differs from just asking an agent

If you just tell an agent "build me an app", it seems to go well at first, and then the trouble starts. It decides things without asking, says it is done when the app
does not run, and a few days later forgets what was decided. One wrong command can delete your documents. AIGenEnv deals with these four problems like this.

| Problem | What AIGenEnv does |
|---|---|
| It decides for you | It asks one question at a time before building, writes your answers down, and gets your approval |
| It says "done" but it isn't | Tests are written before the code. A different agent from the one that built it reviews the work, and at the end you try it yourself |
| It forgets earlier decisions | Decisions and progress are kept in files inside the project, so work continues after you close the window or change agents |
| It touches your files | The commands the agent runs are blocked from writing or deleting files outside the project |

## Start in 5 lines

These are for Windows. Check [What you need](#what-you-need) first. The commands for Linux and macOS are under [Install](#install).

1. Paste this into a PowerShell window (not an administrator window): `& ([scriptblock]::Create((Invoke-RestMethod https://raw.githubusercontent.com/alexnodelog/aigenenv/v0.1.0/install/windows.ps1)))`
2. Answer the questions, read the table of what will be installed, and press `y`. Windows asks once for administrator rights.
3. When the install ends, the AIGenEnv menu opens by itself and asks for a new project's name. Type it and choose a coding agent. Later, open the menu with the **AIGenEnv** shortcut on your desktop.
4. The project gets a shortcut of its own. Open it with that, and sign in to the agent, the first time only.
5. In the chat, say `Let's plan.` and what you want to build. For example: `Let's plan. I want a small window app that opens a text file and shows its word count.`

To continue a project, you only open its own shortcut. On Linux, log out and in again after installing, then open the AIGenEnv shortcut.

## Who it is for

**A good fit**
- You are a public official or an office worker who wants to build an app you need for work
- You know what you want to build, but you are new to development or have been away from it for a long time
- You need a small tool for work and have to think about security too

**Not a good fit**
- You need a screen to look at once and throw away. The questions and approvals would take longer than the work.
- You are a development team with its own technology and process. The rules here assume one person maintains the project.
- You want an agent that finishes everything without asking. Here a person makes the important decisions.

## How an app gets built

| Step | What the agent does | What you do |
|---|---|---|
| 1. Discover | Asks one question at a time and writes `PRD.md`, what to build | Answer and approve |
| 2. Choose the kind of app | Proposes a kind and its technology that fit the plan, with reasons | Approve, then run the one command it shows |
| 3. Plan | Splits the work into small tasks in `PLAN.md` | Approve |
| 4. Build and review | A new agent writes the tests and code for each task, and another agent reviews it | Decide whether to merge, and run the command it shows |
| 5. Try it | Tells you in plain words what to check | Run the app, use it, and answer |
| 6. Release | Gets it ready to go out as an installer or a web address | Approve the version and its publication |

You can stop at any time. Open the project again and say `Let's continue`, and it picks up where it stopped. Small changes to a file or two skip these steps.

**Anything that cannot be undone is explained first and waits for your approval**: deleting files, changing how data is stored, deploying, rewriting git history.
Everything else is reported afterwards. If it asked about everything, you would stop reading and just click yes.

## What you can build

| Kind | When | Rule |
|---|---|---|
| PC app in Python | A window app one person uses on one PC | `pc-app-python` |
| PC app in Electron | A PC app whose screens must be made with web technology | `pc-app-electron` |
| Static website | A site that needs no server: an introduction, documents, a calculator | `web-static` |
| Web app in Python | Internal tools, dashboards, trial versions | `web-python` |
| Web app in TypeScript | A web service where the screens matter | `web-ts` |
| Web app with a Python server | The same, when the server really needs Python | `web-api` |
| Mobile app | An Android app | `mobile` |
| Agent plugin | Skills or tools that are installed into a coding agent | `agent-plugin` |

You can add features: calling an AI model, searching documents (RAG), writing documents (including HWPX, the Korean word processor format), and running an AI model on your own PC.
You do not have to pick the kind yourself. The agent proposes one when the discover step is done.

The default technologies are free or open source. Free hosting that forbids commercial use is proposed only for personal hobby projects or free public ones (free for anyone to use, with no income).
Work for an employer or a public institution counts as commercial, even when no money changes hands.

## What you need

**PC**

| | Requirement |
|---|---|
| Windows | Windows 11 24H2 or newer, 64-bit Intel or AMD. ARM PCs are not supported |
| Windows, for Codex or Copilot | Also a recent Windows update. In `Windows key + R` → `winver`, the OS build must be at least 26100.9278, 26200.9278 or 26300.9550 (compare with the one that starts with the same number) |
| Linux | Ubuntu (tested on 24.04) |
| macOS | It can be installed, but no person has used it yet. [Please try it and tell us](https://github.com/alexnodelog/aigenenv/issues) |

**Administrator rights are needed once, the first time.** Without them, use the [light install](#light-install-no-protection-for-your-pc). Tools are installed for the whole PC, and on Windows an account for isolation (`srt-sandbox`) and firewall rules are created too.
Windows Home and Windows accounts without administrator rights have not been tested yet.

**On a PC that belongs to your employer or institution**, ask your IT staff first. Installing programs, creating accounts or the agent's connections may be blocked.
Networks that inspect HTTPS traffic were taken into account, but we have not confirmed that it works in every institution.
What you write to an agent and the code it reads are sent to the company behind that agent. Follow your institution's rules on whether work material or personal data may be used.

**An account for the coding agent.** Claude Code cannot be used with a free account. The other four can be used for free, with usage limits.

## Install

| | Full install<br>① AIGenEnv only (default) | Full install<br>② AIGenEnv and other folders | Light install |
|---|---|---|---|
| **In short** | The safest | Keep working as before, build new apps safely | Without changing your PC's settings |
| **For you if** | You are new to agents | You already work with agents in other folders | You have no administrator rights, or want to try only the rules and skills first |
| **Apps you build with AIGenEnv** | Your PC is protected | Your PC is protected | No protection. You approve every command |
| **Other folders** | The agents do not work there | You can use the agents. AIGenEnv does not protect those folders | Use them as usual. AIGenEnv does not protect those folders |
| **Rules, skills and security checks on your app** | Yes | Yes | Yes |
| **Tools you need** | Installed for you | Installed for you | You install them |
| **Administrator rights** | Once, the first time | Once, the first time | Not needed |

<details>
<summary>⚠️ <b>What changes from your usual way of working if you choose ②</b> (click to open)</summary>

- **Claude Code, OpenCode**: they work as usual in other folders.
- **Codex**: its own protection starts turned on in other folders too. You can approve blocked commands one by one, but you cannot let it run everything without asking.
- **Copilot**: `--yolo`, which runs everything without asking, cannot be used.
- **Codex, Copilot**: automatic updates are turned off, so that you use the versions AIGenEnv tested.
- **Copilot, Antigravity**: open AIGenEnv projects with the desktop shortcut or with the start command in a terminal. If you type only `copilot` or `agy`, no commands will run.<br>Start command (Windows, in the project folder): `uv run --no-project "C:\projects\AIGenEnv\hosts\start.py" .`

</details>

For the light install, follow [the steps below](#light-install-no-protection-for-your-pc).

### Full install

There is one command, and you choose ① or ② during the install. Run the same command again to change it.

The install script looks at your PC and installs only what is missing. Before installing, it shows a table of what it will install, why, and with which command, and asks once.

| | Where to paste | Command |
|---|---|---|
| Windows | A PowerShell window (not an administrator window) | `& ([scriptblock]::Create((Invoke-RestMethod https://raw.githubusercontent.com/alexnodelog/aigenenv/v0.1.0/install/windows.ps1)))` |
| Ubuntu | Terminal | `bash -c "$(curl -fsSL https://raw.githubusercontent.com/alexnodelog/aigenenv/v0.1.0/install/linux.sh)"` |
| macOS | Terminal | `bash -c "$(curl -fsSL https://raw.githubusercontent.com/alexnodelog/aigenenv/v0.1.0/install/macos.sh)"` |

AIGenEnv is placed in `C:\projects\AIGenEnv` on Windows and `~/projects/AIGenEnv` on Linux and macOS.
A record of what was installed is kept as `install-<date>.log` in `.aigenenv` in your user folder.

### Uninstall

Use `/logout` in the agent's chat first, then run the line below. Your project folders and the AIGenEnv folder stay.

- Windows (PowerShell): `$s = 'C:\projects\AIGenEnv'; & ([scriptblock]::Create([IO.File]::ReadAllText("$s\install\windows.ps1"))) -Source $s -Uninstall`
- Ubuntu (terminal): `bash ~/projects/AIGenEnv/install/linux.sh --uninstall --source ~/projects/AIGenEnv`
- macOS (terminal): `bash ~/projects/AIGenEnv/install/macos.sh --uninstall --source ~/projects/AIGenEnv`

The agents' original settings are in files whose names end in `.before-aigenenv`. Rename them back to restore them. Claude Code runs no commands until you do.

## Supported coding agents

An agent is supported only after tests show that it really cannot touch files outside the project. The install script installs the versions that were tested, except Antigravity, which is installed at its latest version.

| Agent | Version tested | Windows | Ubuntu | macOS | VS Code side panel, Windows |
|---|---|---|---|---|---|
| Claude Code | 2.1.354 | Tested by a person | Automatic tests | Automatic tests | Works |
| OpenCode | 2.6.6 | Tested by a person* | Automatic tests | Automatic tests | No. Use the shortcut or a terminal |
| Codex CLI | 0.179.0 | Tested by a person* | Automatic tests | Automatic tests | Works |
| Copilot CLI | 1.0.129 | Tested by a person* | Automatic tests | Automatic tests | Being checked |
| Antigravity CLI | 1.6.3 | Tested by a person* | Being checked | Not checked yet | Only with ① |

- **Tested by a person**: a person tested it with a real AI on a Windows 11 PC and confirmed that the PC is protected.
- **Automatic tests**: a program, instead of a person, sent fixed commands to check it. It has not been used with a real AI yet.
- **\***: it passed a person's test with a real AI, and the settings were changed after that. The changed version was checked with automatic tests.

<details>
<summary>Agents that are not supported yet, and why (as of December 2026)</summary>

| Agent | Status | Why |
|---|---|---|
| Gemini CLI | On hold | Free use with personal accounts moved to Antigravity. Gemini models can also be used in OpenCode |
| Cursor | On hold | Its source is not public, and we could not confirm its isolation on Linux |
| Cline, Kilo Code | Candidates | Not looked at yet |
| Goose | Ruled out | Its own isolation exists only on macOS |
| Qwen Code | Ruled out | Free use has ended |
| Roo Code | Ruled out | Development has ended |
| Aider | Ruled out | It has no skills and no other agents to hand work to |

</details>

### Changing agents

You can change agents in the middle of a project, because progress is kept in the project's files and not in the conversation.

1. Close the window of the agent you were using. A project uses one agent at a time.
2. Open the **AIGenEnv** shortcut on your desktop and choose `프로젝트의 코딩 에이전트 바꾸기` (change a project's coding agent).
3. Open the project with its own shortcut and say `Let's continue`.

Some differences cannot be removed.

- You sign in once for each agent. Codex also asks once whether you trust the project.
- The approval windows look different.
- The quality and speed of the results depend on the AI model.
- Isolation on Windows works differently. Claude Code and OpenCode use a separate Windows account. Codex and Copilot use Windows' own isolation, which comes with a recent update.
- What can be read differs. With every agent, commands cannot read your user folder. On Windows, though, Claude Code and OpenCode can read files outside it, such as those on `D:\`.

## How your PC is protected (isolation)

Commands the agent runs can write only to the project folder and a temporary folder, and can connect only to allowed sites. This is not a request to the AI to behave;
the operating system enforces it. If isolation cannot be turned on, the command is not run.

**Some things it cannot protect.** Isolation does not cover commands you run yourself in a terminal, the app you start to try it out, or the files inside the project folder. Back up important material separately.

**On a PC where isolation cannot be turned on**, you can use the [light install](#light-install-no-protection-for-your-pc), where you approve every command.

## Security of the apps you build

The 49 implementation weaknesses and 20 design criteria in the Software Development Security Guide by Korea's Ministry of the Interior and Safety and KISA are spread across the rules, automatic checks and reviews.
[SECURE_CODING.md](SECURE_CODING.md) (in Korean) shows where each one is handled. This does not guarantee that an app passes a security assessment. A project that needs one must still have it done.

The discover step asks for a security level. An app that you and a few people around you try without real data is **verification**. An app that handles real work data or personal data, or is open to many people, is **production**.
Production has stricter values, such as how long a sign-in lasts and the password rules.

## How it differs from other skill bundles

There are already many skill bundles for coding agents, and many are good. Discovering, splitting work, writing tests first and having another agent review are not unique to AIGenEnv.
AIGenEnv exists because it also takes care of what comes before and after.

| | Widely used skill bundles | AIGenEnv |
|---|---|---|
| For | Mostly developers | Also people who do not know development |
| Installing the tools you need | Usually up to you | The install script checks and installs them |
| Which technology to use | Usually decided by you or the agent | Each kind of app has defaults and a list of what not to use |
| Protecting your files | Usually not mentioned (left to the agent's settings) | Installs protection for your PC (isolation) too, and supports only agents that were tested |
| Security criteria | Usually not mentioned | Korea's official secure development criteria, from planning on |
| Release | Steps for each kind of app are rare | Release and rollback steps for each kind of app |
| Agents supported | Dozens, in some cases | Five |
| Weight of the install | A command or two, skills only | Needs administrator rights and installs tools for the whole PC |

If you already have a development setup and only want to add a way of working, a lighter skill bundle may suit you better.
This comparison is based on the public descriptions of a few widely used bundles in December 2026, so it does not hold for every bundle.

## What is inside

```text
AIGenEnv/
├─ GLOBAL_RULES.md        Rules every project follows
├─ rules/                 Rules for the 8 kinds of app and the added features
├─ skills/                Steps for work such as discovering, building and releasing
├─ agents/                Roles of the agents that plan, build and review
├─ scripts/               Check programs the skills use
├─ hosts/                 Settings that differ by coding agent, and the program that creates projects
├─ install/               Install scripts for Windows, Ubuntu and macOS
├─ manuals/               Tool manuals (Korean)
├─ tests/ test/ scenarios/  Automatic tests, tests done by people, tests of whether rules are followed
├─ TECH_STACK.md          Why each technology was chosen
├─ AGENT_DESIGN.md        Design of the agents and the isolation
├─ DECISION_RECORD.md     Major decisions and their reasons (Korean)
├─ SECURE_CODING.md       Table of security criteria (Korean)
└─ LICENSE               Terms of use (MIT)
```

A project gets a copy of only the rules, skills and check programs its app needs. The rules are in English because an AI reads them. The agent answers in the language you use.

**Getting a new version.** Run the install command from the new version's README again, and the AIGenEnv folder changes to the new version. Projects you already have stay as they are.
To move a project to the new rules, close the agent and run the first command in the project's `.aigenenv/setup-command.local.md` in a terminal. It shows what will change and asks first.

**Manuals.** On GitHub, opening one shows its code instead of the page. After installing, open the files by double-clicking them in the `manuals` folder of AIGenEnv.
Available now, in Korean: 01 Git, 02 GitHub, 03 VS Code, 04 uv, 05 pnpm and Node.js, 06 build tools, 08 Docker and Podman, 09 PostgreSQL, 10 age (locking backups).
Not written yet: 00 Getting started, 07 Android tools, 11 local model app, 12 deployment services, 13 cleanup and removal, and the user guide.

## Light install (no protection for your PC)

Use this when you have no administrator rights, or do not want tools installed for the whole PC. The rules, the skills and the steps from planning to release are the same as with the full install. So are the security checks on the app you build; only the protection for your PC is missing.

**But nothing stops the agent from deleting or changing your other files.** You must read and approve every command the agent wants to run, which is slower. If you do not know what a command does, do not approve it; ask the agent.
Do not turn on automatic approval or skip approvals. Use the [full install](#full-install) when you can.

1. Install [Git](https://git-scm.com), [uv](https://docs.astral.sh/uv/) and your coding agent yourself.
2. Get AIGenEnv in a terminal: `git clone https://github.com/alexnodelog/aigenenv C:\projects\AIGenEnv`
3. Create a project: `uv run --no-project C:\projects\AIGenEnv\hosts\set_up_project.py C:\projects\my-app --agent claude --not-isolated`
4. Open it with the project's new shortcut on your desktop and start with `Let's plan.`

`my-app` is the project name. In place of `claude` you can write `opencode`, `codex`, `copilot` or `antigravity`. On Windows a project cannot be created under `C:\Users`, so keep `C:\projects`. On Linux and macOS, write `~/projects/AIGenEnv/hosts/set_up_project.py`
instead of `C:\projects\AIGenEnv\hosts\set_up_project.py`, and so on.

**Starting from the plugin.** If you already use Claude Code, Codex or Copilot, run the two lines below in a terminal. Then tell the agent "I want to start a new project", and it guides you through the steps above.
The plugin holds only this guidance. The rules and skills go in when the project is created.

| Agent | Commands |
|---|---|
| Claude Code | `claude plugin marketplace add alexnodelog/aigenenv`<br>`claude plugin install aigenenv@aigenenv` |
| Codex | `codex plugin marketplace add alexnodelog/aigenenv`<br>`codex plugin add aigenenv@aigenenv` |
| Copilot | `copilot plugin marketplace add alexnodelog/aigenenv`<br>`copilot plugin install aigenenv@aigenenv` |

**If you use another agent**, you can copy `GLOBAL_RULES.md` and the rule for your kind of app from `rules/` into your project, and tell the agent, in the file it reads first, to read and follow both.
The skills do not work that way, and we do not test or support it.

## Getting help

Please open a [GitHub issue](https://github.com/alexnodelog/aigenenv/issues). Tell us not only about errors but also **when an agent broke a rule**: it went ahead without approval, or changed files it was not asked to.

Include your operating system and version, the coding agent and version, what you were trying to do, the error text on the screen, and the install record if the problem is with installing.
Anyone can read an issue, so remove names, institutions, passwords and work material first.

## License

[MIT](LICENSE)

The programs and coding agents that the install script downloads have their own licenses and terms.
