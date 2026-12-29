# AIGenEnv

[한국어](README.md) | **English**

*Translated from the Korean README, which is the original. The installer's messages and the manuals are in Korean only for now.*

### AI writes the code now. The hard part is finishing with an app that really works.

Working out what to build, choosing the technology, checking that it is built properly and safe, and getting it to the people who will use it: this is where people who have never built software get stuck.

**AIGenEnv stays with you from planning through development to release.** During development, too, it does not just leave things to the AI. The work is split into small tasks, tests are written first, and a different AI from the one that built it does the review. Having AI build while people stay responsible for direction and quality is called **agentic engineering**.

> Made for public officials with no development experience, by a serving public official with a background in software development. The aim is to let the people who know the work best build the apps they need themselves, all the way to the end.

A set of rules, skills and install scripts that lets people who never learned to code go from planning to release by asking a coding agent in plain words. AIGenEnv is free; what the coding agent costs is separate.
A coding agent is an AI, such as Claude Code or Codex, that creates files and runs commands on your own PC.

> [!WARNING]
> **⚠️ Do not use personal data, non-public work material or passwords while developing.** They can be sent outside, for example to AI services and GitHub. If you need data, use made-up data.
>
> AIGenEnv protects two things. While you develop, it **keeps the other files on your PC from being deleted or changed** (full install), and **it applies secure coding criteria and security checks to the app you build.**

> **This is a test release.** We are looking for people to try it early and tell us what they think. Do not use it yet for important work or real personal data. If you get stuck, please write it in [Issues](https://github.com/alexnodelog/aigenenv/issues).

## Why AIGenEnv

**1. You don't need to know the technology. You just answer questions.**<br>
It does not ask "Which language should I use?" It asks who will use the app, where and for what, then proposes a suitable technology and a way to release it, with reasons. You answer, try it, and approve.

**2. It protects your PC while you build.**<br>
A coding agent runs commands directly on your PC. One wrong command can delete documents that have nothing to do with the app. AIGenEnv lets the agent's commands write and delete files only inside the project folder. This is not a request to the AI; it is enforced by the operating system, such as Windows (this is called isolation).

**3. Security starts with the first question, not with a check at the end.**<br>
The secure development criteria of Korea's Ministry of the Interior and Safety and KISA are spread across planning, design, building and review. Weaknesses in the code, parts with known vulnerabilities and passwords left in by mistake are checked automatically, and web apps are checked for accessibility too.
A web app that an institution will adopt can also be checked for performance and scanned for vulnerabilities while it runs (test version).

**4. You end up with more than an app: there is also evidence an institution can review.**<br>
What was built and why (requirements), how the work was split (plan), why each technology was chosen (decision records) and what was tested (test and check results for each release) are all kept as files.
These records can be turned into documents like those a contractor delivers (requirements, design, test results, security check results, an adoption report and more) (test version). The full list is under [Documents for an institution](#documents-for-an-institution-test-version).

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

These are for the full install on Windows. Check [What you need](#what-you-need) first. The light install and the commands for Linux and macOS are under [Install](#install).

1. Paste this into a PowerShell window (not an administrator window): `& ([scriptblock]::Create((Invoke-RestMethod https://raw.githubusercontent.com/alexnodelog/aigenenv/v0.1.0/install/windows.ps1)))`
2. Choose the coding agents you want, read the table of what will be installed, and press `y`. Windows asks once for administrator rights.
3. When the install ends, an **AIGenEnv icon** appears on your desktop and the menu opens by itself. Type a name for your new project, then choose an agent and where to open it (the agent's own screen or VS Code). If you are not sure, choose the default, the agent's own screen.
4. **Your project's own icon** also appears on your desktop. Open the project with it, and sign in to the agent, the first time only.
5. In the chat, say `Let's plan.` and what you want to build. For example: `Let's plan. I want a small window app that opens a text file and shows its word count.`

| Icon | When to use it |
|---|---|
| Your project (for example, my-app) | To continue the app you are building. Most days this is the only one you need |
| AIGenEnv | To create a new project or change agents |

On Linux the menu does not open by itself. After installing, log out and in again, then open the AIGenEnv icon.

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
| 6. Release | Releases it as an installer or a web address. PC and mobile apps are published only after they are installed and started on a fresh virtual computer and pass | Approve the version and its publication |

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
| Windows, for Codex, Copilot or Antigravity | Also a recent Windows update. In `Windows key + R` → `winver`, the OS build must be at least 26100.9278, 26200.9278 or 26300.9550 (compare with the one that starts with the same number) |
| Linux | Ubuntu (tested on 24.04) |
| macOS | It can be installed, but no person has used it yet. [Please try it and tell us](https://github.com/alexnodelog/aigenenv/issues) |

**Administrator rights are needed once, the first time.** Without them, use the [light install](#light-install-no-protection-for-your-pc). Tools are installed for the whole PC, and on Windows an account for isolation (`srt-sandbox`) and firewall rules are created too.
On Windows Home, we have checked everything from installing to building an app with Claude Code. The other agents on Home, and Windows accounts without administrator rights, have not been tested yet.

**On a PC that belongs to your employer or institution**, ask your IT staff first. Installing programs, creating accounts or the agent's connections may be blocked.
Networks that inspect HTTPS traffic were taken into account, but we have not confirmed that it works in every institution.
What you write to an agent and the code it reads are sent to the company behind that agent. Follow your institution's rules on whether work material or personal data may be used.

**An account for the coding agent.** Claude Code cannot be used with a free account. The other four can be used for free, with usage limits.

## Install

| | Full install<br>① AIGenEnv only (default) | Full install<br>② AIGenEnv and other folders | Light install |
|---|---|---|---|
| **In short** | The safest | Keep working as before, build new apps safely | Without changing your PC's settings |
| **For you if** | You are new to agents | You already work with agents in other folders | You have no administrator rights, or want to try only the rules and skills first |
| **Apps you build with AIGenEnv** | Your PC is protected | Your PC is protected | No protection from AIGenEnv. Your agent's own settings apply |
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
- **Copilot, Antigravity**: open AIGenEnv projects with the desktop icon or with the start command in a terminal. If you type only `copilot` or `agy`, no commands will run.<br>Start command (Windows, in the project folder): `uv run --no-project "C:\projects\AIGenEnv\hosts\start.py" .`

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

Use `/logout` in the agent's chat first, then run the line below. For OpenCode, close the chat and run `opencode auth logout` in PowerShell or a terminal instead. Your project folders and the AIGenEnv folder stay.

- Windows (PowerShell): `$s = 'C:\projects\AIGenEnv'; & ([scriptblock]::Create([IO.File]::ReadAllText("$s\install\windows.ps1"))) -Source $s -Uninstall`
- Ubuntu (terminal): `bash ~/projects/AIGenEnv/install/linux.sh --uninstall --source ~/projects/AIGenEnv`
- macOS (terminal): `bash ~/projects/AIGenEnv/install/macos.sh --uninstall --source ~/projects/AIGenEnv`

Your agent settings come back by themselves: only what AIGenEnv added is taken out, and settings you made yourself stay. If you open a remaining project with an agent, it opens without isolation.

## Supported coding agents

An agent is supported only after tests show that it really cannot touch files outside the project. The install script installs the versions that were tested, except Antigravity, which is installed at its latest version.

| Agent | Version tested | Windows | Ubuntu | macOS | VS Code side panel, Windows |
|---|---|---|---|---|---|
| Claude Code | 2.1.354 | Tested by a person | Automatic tests | Automatic tests | Works |
| OpenCode | 2.6.6 | Tested by a person* | Automatic tests | Automatic tests | Works with the official extension (sst-dev.opencode). Checked on Ubuntu |
| Codex CLI | 0.179.0 | Tested by a person* | Automatic tests | Automatic tests | Works |
| Copilot CLI | 1.0.129 | Tested by a person* | Automatic tests | Automatic tests | Being checked |
| Antigravity CLI | 1.6.3 | Tested by a person* | Being checked | Not checked yet | Being checked |

**Open projects with their icon on your desktop.** It opens the place you chose when you created the project (the agent's own screen or VS Code).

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
2. Open the **AIGenEnv** icon on your desktop and choose `프로젝트의 코딩 에이전트 바꾸기` (change a project's coding agent).
3. Open the project with its own icon and say `Let's continue`.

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

**On a PC where isolation cannot be turned on**, you can use the [light install](#light-install-no-protection-for-your-pc), which adds only the rules and skills.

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

AIGenEnv is made of three things. You do not have to remember their names or call them yourself. The agent finds and uses what fits the work at hand.

| | What it is | How many |
|---|---|---|
| **Rules** | Standards that always apply: which technology to use and what must not be done | 1 common, 8 app types, 7 added features |
| **Skills** | The steps of a job, such as planning, finding a bug or deploying. Read only when that job is done | 25 |
| **Roles (subagents)** | AIs that share the work, so that the AI that made something does not review it itself | 3 |

<details>
<summary>The 3 roles</summary>

- **planner**: splits the approved plan document into small tasks.
- **builder**: takes one task, writes the test first, then the code.
- **reviewer**: separately from the AI that made it, checks that the result is correct and safe.

</details>

<details>
<summary>The 25 skills</summary>

| When | Skills |
|---|---|
| Starting and planning | `project-setup` prepare the project, `discover` ask questions and write the plan document, `adr` record technical decisions and their reasons |
| Building | `orchestrate` run planning, building and review, `diagnose` find the cause of an error, `lockfile-conflict` resolve conflicts in the list of parts, `handoff` leave a record to continue from |
| Checking and automatic checks | `try-it` try the app yourself before release, `ci-setup` prepare GitHub's automatic checks and deployment |
| Building and releasing each app type | `pyside-release`, `electron-release` PC apps; `static-site-release`, `python-web-release`, `next-web-release`, `web-api-release` web; `expo-android-release` mobile apps; `agent-plugin-release` agent plugins |
| Document search (RAG) | `rag-setup` add search, `rag-documents` read Hangul (HWP), PDF and other documents, `rag-eval` measure quality, `rag-techniques` advanced search |
| Document writing | `docgen-setup` add document writing, `docgen-writing` write with AI, `docgen-eval` measure quality |
| Hand-over to an institution (test version) | `institution-prep` checks, documents and the install package |

</details>

<details>
<summary>The 16 rules</summary>

- **Common**: `GLOBAL_RULES.md`
- **App types**: PC apps `pc-app-python`, `pc-app-electron`; web `web-static`, `web-python`, `web-ts`, `web-api`; mobile `mobile`; agent plugins `agent-plugin`
- **Added features**: connecting to AI `module-ai-api`, local models `module-ai-local`, `module-model-fetch`, document search `module-rag`, document writing `module-docgen`, deployment `module-deployment`, hand-over to an institution `module-institution`

</details>

The folders are laid out like this.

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

**Getting a new version.** When there is a new version, you are told when you open an icon. To take it, open the AIGenEnv icon on your desktop and choose `새 AIGenEnv 판 받기` (get the new AIGenEnv version). It first shows what will change, and changes nothing without asking. You can also keep using the version you have.

**Manuals.** On GitHub, opening one shows its code instead of the page. After installing, open the files by double-clicking them in the `manuals` folder of AIGenEnv.
Available now, in Korean: 00 getting started, 01 Git, 02 GitHub, 03 VS Code, 04 uv, 05 pnpm and Node.js, 06 build tools, 08 Docker and Podman, 09 PostgreSQL, 10 age (locking backups), 11 using local models, 12 deployment services, 14 hand-over to an institution and its documents.
Not written yet: 07 Android tools, 13 cleanup and removal, and the user guide.

## Light install (no protection for your PC)

This install adds only the rules and skills. It needs no administrator rights and does not change your PC's settings. It helps you build the app properly just as the full install does; only the protection for your PC is missing.

| | An agent on its own | Light install | Full install |
|---|---|---|---|
| Guidance in order, from planning to release | You have to ask for each step | Yes | Yes |
| Secure coding rules and security checks | You have to take care of them | Yes | Yes |
| Continuing after you change agents | You have to explain again | Yes | Yes |
| Protection for your PC | Depends on the agent's settings | Depends on the agent's settings | Yes |

**Which commands need your approval, and what is blocked, follow the settings of the agent you already use.** AIGenEnv does not change them, so you are responsible for the results of the commands the agent runs. In particular, OpenCode as first installed runs commands without asking, so check its approval settings before you use it.

**AIGenEnv blocks only one thing.** If the agent tries to change AIGenEnv's rules and skills, it is refused, and if something was changed anyway, you are asked whether to restore it when you open the project. This is not a perfect block. For it to work, answer that you trust the folder the first time you open it, and in Codex choose "Trust all and continue" when "Hooks need review" appears.

**Before you start.** Install [Git](https://git-scm.com), [uv](https://docs.astral.sh/uv/) and your coding agent yourself. Then choose **only one of the two ways below**. The result is the same.

| | For you if |
|---|---|
| **Way A. With commands** | You use any of the five agents. It takes two commands |
| **Way B. Guided by your agent** | You already use Claude Code, Codex or Copilot |

### Way A. With commands

1. Get AIGenEnv in a terminal: `git clone https://github.com/alexnodelog/aigenenv C:\projects\AIGenEnv`
2. Create a project: `uv run --no-project C:\projects\AIGenEnv\hosts\set_up_project.py C:\projects\my-app --agent claude --not-isolated`

`my-app` is the project name. In place of `claude` you can write `opencode`, `codex`, `copilot` or `antigravity`. On Windows a project cannot be created under `C:\Users`, so keep `C:\projects`. On Linux and macOS, write `~/projects/AIGenEnv/hosts/set_up_project.py`
instead of `C:\projects\AIGenEnv\hosts\set_up_project.py`, and so on.

### Way B. Guided by your agent (plugin)

1. In a terminal, run the two commands for your agent.

   | Agent | Commands |
   |---|---|
   | Claude Code | `claude plugin marketplace add alexnodelog/aigenenv`<br>`claude plugin install aigenenv@aigenenv` |
   | Codex | `codex plugin marketplace add alexnodelog/aigenenv`<br>`codex plugin add aigenenv@aigenenv` |
   | Copilot | `copilot plugin marketplace add alexnodelog/aigenenv`<br>`copilot plugin install aigenenv@aigenenv` |

2. Tell the agent "I want to start a new project". When you answer that you will work without isolation, it gives you the commands of Way A with your own folder names filled in. Run them in a terminal.

The plugin holds only this guidance. The rules and skills go in when the project is created.

### Then (both ways)

Open the project with its new icon on your desktop and start with `Let's plan.`

### If your agent is not supported

You can copy `GLOBAL_RULES.md` and the rule for your kind of app from `rules/` into your project, and tell the agent, in the file it reads first, to read and follow both.
The skills do not work that way, and we do not test or support it.

## Documents for an institution (test version)

AIGenEnv can write the documents you submit when an institution adopts your app. Release the app once, then tell the agent `기관 도입 준비` (prepare for adoption by an institution) to start. The documents are in Korean. Manual 14 explains the steps.

**This is still a test version.** It has been checked only on Linux with a sample app. It has not been tried on Windows or macOS, or from start to finish with a real coding agent. The database documents and the install package for an institution's server work only for apps made in Python. Read and check the documents before you submit them.

| Group | Number | Examples |
|---|---|---|
| Requirements | 4 | Requirements definition, requirements traceability table |
| Design | 7 | Architecture design, screen design |
| Database | 20 | Table definitions, data standard dictionary |
| Build and test | 7 | Integration test plan and results, performance test results |
| Security | 9 | Secure coding check and fixes, web vulnerability check and fixes |
| Pilot | 3 | Pilot log, user satisfaction survey |
| Transition and operation | 8 | User manual, completion report |
| Project management | 2 | How development was done, detailed schedule |
| Adoption decision | 5 | Adoption report, three-year cost estimate |

There are 65 in all. The 15 that are mostly tables are made as Excel files, and the rest in both Hangul (HWPX) and Word. For an app with screens, 31 are always made, and 34 only when a condition is met, such as using a database or AI.
Values only the institution knows, such as server details, have to come from the institution. It also registers metadata and IT resources and has the privacy impact assessment done itself; AIGenEnv makes the material for that.

<details>
<summary><b>All 65 documents</b> (click to open)</summary>

- **Requirements**: Requirements definition, function specification, requirements traceability table, requirements change log
- **Design**: Architecture design, technology compliance table, program design, interface design, screen design, API specification, system diagram after adoption
- **Database**: Data model design, logical data model, physical data model, entity definitions, attribute definitions, table definitions, column definitions, database definition, list of database objects, data standard dictionary, business rule definitions, data model verification plan and results, data value check plan and results, data management manual, initial data script guide, metadata registration guide, linked data management manual, open data support plan, data migration plan, data migration results
- **Build and test**: Unit test plan and results, integration test plan and results, acceptance test results, defect log, source code configuration management, performance test results, deployment plan and results
- **Security**: Secure coding check and fixes, secure development measures applied, security vulnerability check results, web vulnerability check and fixes, web quality check results, material for a privacy impact assessment, material for a security review, evidence of personal data protection measures, AI security checklist
- **Pilot**: Pilot log, incident log, user satisfaction survey
- **Transition and operation**: User manual, operator manual, training material, operation results report, completion report, system transition plan, transition results, IT resource inventory material
- **Project management**: Description of how development was done, detailed schedule
- **Adoption decision**: Adoption report, three-year cost estimate, RAG evaluation report, AI attack test results, model intake log

</details>

## Getting help

Please open a [GitHub issue](https://github.com/alexnodelog/aigenenv/issues). Tell us not only about errors but also **when an agent broke a rule**: it went ahead without approval, or changed files it was not asked to.

**Making a problem report.** On Windows, run `uv run --no-project C:\projects\AIGenEnv\hosts\report.py` in PowerShell. It only makes a file with names, folders and keys hidden, and sends nothing. Read it, then add it to your issue. On Linux and macOS, use `~/projects/AIGenEnv/hosts/report.py` instead.

Include your operating system and version, the coding agent and version, what you were trying to do, the error text on the screen, and the install record if the problem is with installing.
Anyone can read an issue, so remove names, institutions, passwords and work material first.

## License

[MIT](LICENSE)

The programs and coding agents that the install script downloads have their own licenses and terms.
