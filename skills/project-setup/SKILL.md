---
name: project-setup
description: Set up or change an AIGenEnv project. Use when the human wants to start a new project and the folder has no `.aigenenv/project.json`; when `PRD.md` is approved and the entry file brings in no archetype rule; when `state.md` `## Next` says to run project-setup; when `BLOCKED` names a stack entry the rule does not allow; when `## Checks` or `## Run` of the entry file is missing or wrong; when the human wants another coding agent, asks to turn a model on this PC (Ollama, 로컬 모델, 오픈 모델) on or off, says "이어서 하자" after changing it, or asks to update the rules and skills; when the human says "기관 도입 준비" and `rules/module-institution.md` is not in the project; or when the shortcut says the fence cannot start. Never inside an orchestrator session.
---

# project-setup

Three things happen in three places. This session decides and explains; the human runs one
command in a terminal; the next session works under the result. The command is never run
from here: it writes the files that hold the fence up, so it runs only outside the fence.

Entry file: `CLAUDE.md` under Claude Code, `AGENTS.md` under the others. It is generated.
Its source is `.aigenenv/entry.md`, and that is the file to edit.

## 1. Which case

Read `.aigenenv/project.json`, then `state.md` if there is one.

| What is there | Go to |
|---|---|
| No `.aigenenv/project.json` | §2 |
| `archetype` and `own_rule` both empty, `PRD.md` approved | §3 |
| `archetype` and `own_rule` both empty, no approved `PRD.md` | Skill `discover` comes first. Stop |
| `PRD.md` approved again after its use, users, place, network, code visibility, AI or institution line changed | §3, comparing with the entry recorded in `DECISIONS.md` |
| `state.md` or the human names a stack entry that does not fit | §6 |
| `## Checks` or `## Run` missing or wrong | §4 |
| Another coding agent, a model on this PC, "이어서 하자", an update, "기관 도입 준비", the fence does not start | §7 |

A project is ready for work when `project.json` names an archetype or an own rule, and
`uv run .aigenenv/scripts/build_entry.py --check` prints `OK`.

## 2. A new project

1. Ask, one question at a time: the folder, and the coding agent. On Windows the folder is
   beside AIGenEnv, such as `C:\projects\<name>`, never under `C:\Users`: the fence's account
   cannot open the user's folder.
2. Ask where AIGenEnv is. If the human does not have it, explain the two ways and let them
   choose. Install nothing from here.
   - **With the fence**, suggested: they run the install script; its line is in the README of
     the AIGenEnv repository. It installs what is missing, and asks once for administrator
     rights. The agent's commands then run closed off from the rest of the PC.
   - **Without it**, when they may not or do not want to install that: Git, uv and the coding
     agent are enough. All rules and skills work. Approvals and limits stay the coding agent's
     own, as the human has set them, and AIGenEnv protects nothing on the PC. In a terminal window, in the folder that will hold both AIGenEnv
     and the projects: `git clone https://github.com/alexnodelog/aigenenv AIGenEnv`. The line
     in step 3 then ends with `--not-isolated`. Moving to the fence later is the install
     script, which asks at its end whether these projects get it too.
3. Show the command for a terminal window, with the paths filled in:
   `uv run --no-project "<AIGenEnv>/hosts/set_up_project.py" "<folder>" --agent <claude | opencode | codex | copilot | antigravity>`
4. Say what follows: it lists every file it will write and asks once; it makes a shortcut
   on the desktop; the human opens the project with that shortcut and says what they want to
   build, which starts skill `discover`.

## 3. Archetype, modules and hosting

Use only facts in `PRD.md`. A fact that is missing there is not guessed: it goes back to
`discover`.

**Archetype.** Take the first row that is true.

| The PRD says | Archetype |
|---|---|
| It is installed into an AI coding tool: skills, agents, an MCP server | `agent-plugin` |
| It must be an installed phone app: camera, notifications, offline use, a store | `mobile` |
| One person uses it on one PC, with a window, with data on that PC | `pc-app-python`. When its screen must be HTML, or be shared with a web app, and nothing needs Python: `pc-app-electron` |
| Opened in a browser, and nothing happens on a server: no login, no form that must arrive, no shared data, no secret | `web-static` |
| Opened in a browser, an internal tool, dashboard, data app or trial, with ordinary screens | `web-python`. Every user known by name: Track A. Anonymous visitors, the app's own accounts, or a designed screen: Track B |
| Opened in a browser, a designed screen that keeps state, and nothing needs a Python library | `web-ts` |
| The same, and the server needs a Python library | `web-api` |
| None of these: no window, another language, another way of deploying | None. Go to §5 |

Data shared between two people always means a web archetype, however few they are.

**Modules.** `module-deployment` is always added. The others:

| The PRD says | `--modules` |
|---|---|
| An `AI:` line, and the model answers over HTTP: a model app on the same PC, an institution's server, or an outside service | `ai-api` |
| An `AI:` line, and it searches documents or answers from them, in `pc-app-python`, `web-python` or `web-api` | `rag` (brings `ai-api` with it) |
| An `AI:` line, and the product writes document files (reports, official letters, filled-in forms), in `pc-app-python`, `web-python` or `web-api` | `docgen` (brings `ai-api` with it). Add `rag` when its material comes from files or a search |
| The app's own job is to download models and serve them to other programs on the PC | `ai-local` (brings `model-fetch` with it) |
| No `AI:` line | none |
| `institution adoption is possible` | `institution`: its files wait in the project, and its rule applies only once skill `institution-prep` starts |

**Hosting**, for a web archetype. The use decides, not the archetype:

| Use | `web-static` | `web-ts` | `web-python`, `web-api` |
|---|---|---|---|
| personal, code may be public | GitHub Pages | Vercel Hobby + Neon | Render + Neon |
| personal, code private | Cloudflare Workers | Vercel Hobby + Neon | Render + Neon |
| free public | Cloudflare Workers | Vercel Hobby + Neon | Render + Neon |
| work or revenue | Cloudflare Workers | Render + Neon | Render + Neon |

Neon only when the app keeps data. For free public use, say with the proposal what happens when
many people come: Vercel Hobby pauses the app once a monthly limit is passed, and Render's free
service sleeps when idle. When the use is work, the security level is production
and the host is an outside cloud, put this warning above the proposal, whether or not
`institution adoption is possible` is there: real work data or personal data would leave the
institution, and a public institution may use an outside cloud only after its security review,
so the human asks their security officer before the first deploy. Record the answer, or that
it is still open, in the ADR.

**Propose.** One message in the human's language, in plain words:

- what it is and why, naming the PRD line behind it;
- each other archetype that came close, and the fact that ruled it out;
- the modules, the hosting and its free limits, and the warning if there is one;
- what the human must have on this PC, with the manual's number: every archetype 01 (Git),
  02 (GitHub), 03 (VS Code), 04 (uv); an archetype that uses pnpm 05; `pc-app-python`
  and `pc-app-electron` 06; `mobile` 07; a web app with a database 09, and 10 when its
  backups are kept; calling a model on this PC 11; hosting 12.

After an unconditional yes, write the ADR (skill `adr`), find the missing tools as below, then
go to §4. Its last step shows the human both lines together.

**Missing tools.** Find what this PC lacks by running the check; `not found` means missing.

| The project | `<tools>` | Check |
|---|---|---|
| An archetype that uses pnpm: `pc-app-electron`, `web-static`, `web-ts`, `web-api`, `mobile` | `pnpm` | `pnpm --version` |
| `pc-app-python` | `inno` on Windows, `pyside` on Linux | None: always show it, the script skips what is there |
| Data in PostgreSQL | `postgresql` | `pg_dump --version`, 18 |
| Backups that are kept | `age` | `age --version`, 1.4 or newer |

Show the second line in `.aigenenv/setup-command.local.md` with `<tools>` replaced by the
missing ones, such as `postgresql,age`. The human runs it after closing the coding agent: a
tool is found only by programs started after the install. The script lists what it will
install and asks once. On macOS it knows only `pnpm` and `age`; for the rest, and for a tool
that failed, give the manual's number. You never install these yourself. If the PostgreSQL
server is not 18, say so and give manual 09 instead.

## 4. Checks and Run

Edit `.aigenenv/entry.md`. Every command is one line that works in Git Bash and in
PowerShell: one of `git`, `gh`, `uv`, `uvx`, `pnpm`, `node`, with no `|`, `&&`, `>` or
variable. Where a line of `## Run` needs several, write them as `` `a` · `b` ``. `<app>` is
the package name.

`## Checks`, in this order. Drop a line whose folder this project will never have.

| Archetype | Commands |
|---|---|
| `pc-app-python` | `uv run ruff check` · `uv run ruff format --check` · `uv run mypy` · `uv run pytest` |
| `web-python` | the same four · `uv run alembic check`, when it keeps data |
| `mobile` | `pnpm exec biome ci .` · `pnpm exec tsc --noEmit` · `pnpm test` |
| `web-static` | `pnpm exec biome ci .` · `pnpm build`, which also checks the types · `pnpm test` |
| `web-ts`, `pc-app-electron` | the same three · `pnpm exec playwright test` |
| `web-api` | the `web-python` commands · the `web-ts` four with `--dir frontend`: `pnpm --dir frontend build` |
| `agent-plugin` | `uv run scripts/check_bundle.py` · with an executable, the commands of its language above |
| own rule | the commands its §5 and §6 name |

Every archetype ends with `uv run .aigenenv/scripts/check_repo.py`.

`## Run`:

| Archetype | Setup | Start | Open |
|---|---|---|---|
| `pc-app-python` | `uv sync --locked` | `uv run <app>` | a window opens |
| `web-python` Track A | `uv sync --locked` | `uv run streamlit run src/<app>/streamlit_app.py` | `http://localhost:8501` |
| `web-python` Track B | `uv sync --locked` | `uv run uvicorn <app>.main:create_app --factory` | `http://localhost:8000` |
| `web-static` | `pnpm install --frozen-lockfile` | `pnpm dev` | `http://localhost:5173` |
| `web-ts` | `pnpm install --frozen-lockfile` | `pnpm dev` | `http://localhost:3000` |
| `web-api` | `uv sync --locked` · `pnpm --dir frontend install --frozen-lockfile` · `pnpm --dir frontend build` | the Track B line: the server also serves the built pages | `http://localhost:8000` |
| `pc-app-electron` | `pnpm install --frozen-lockfile` | `pnpm dev` | a window opens |
| `mobile` | `pnpm install --frozen-lockfile` | `pnpm expo run:android` | the app opens in the emulator |
| `agent-plugin` | none | the host's command that loads a plugin from a folder | the skill appears in the host |

Where the archetype rule names a different path or command, the rule wins. These commands
fail until the first task has made the project's configuration files; the first task's
`Done when` includes all of them passing.

Then `uv run .aigenenv/scripts/build_entry.py`, and commit `.aigenenv/entry.md`, the entry
file and `DECISIONS.md` together: `docs(decisions): add ADR-NNNN <archetype>`.

Set `state.md` `## Next` with skill `handoff` to `Run project-setup §8, then orchestrate`, with
`Waiting on: the human runs the set-up command`. Then show the human the command: the first
line in `.aigenenv/setup-command.local.md`, with `--archetype <name>` and, if any,
`--modules <a,b>` added. For an own rule, `--own-rule <project>` instead of both. Say:

1. Close this coding agent.
2. With missing tools: paste the install line in a terminal window, PowerShell on Windows,
   Terminal elsewhere. Read its table and answer `y`. When it ends, open a new window.
3. Paste the set-up line, read its table and answer `y`.
4. Open the project with its shortcut and say "이어서 하자".

## 5. No archetype fits

Read `.aigenenv/cache/reference/project-rule.md` and follow it. The rules it names and
`TECH_STACK.md` are in the same folder, for reading only: nothing from it is committed or
referred to. After its §4 approval, continue with §4 here.

If that folder is missing, the human runs the set-up line with nothing added and it is
written again.

## 6. A stack entry that does not fit

1. State the `PRD.md` requirement, the rule's entry, and why its Default and each Alternative
   fail. If one of them works after all, say so: nothing changes.
2. Check a replacement at its source: licence, free for this use, last release, installable
   inside the fence. Propose one, with what the old entry guarded against and what does that
   now.
3. After an unconditional yes: the ADR, and one line under `## Stack replacements` in
   `.aigenenv/entry.md` — `<category>: <new choice> instead of <old> (ADR-NNNN)`. Rebuild the
   entry file and commit all of it together. The rule file is not edited.
4. In a project with its own rule, follow `project-rule.md` §5 instead (§5 above).

## 7. Another agent, an update, a fence that does not start

All of these are the first line from `.aigenenv/setup-command.local.md`, run by the human after
closing the coding agent:

| The human wants | Added to the line |
|---|---|
| Another coding agent, AI model (a company's, or an open-source one on this PC), account, or window to open in | not this line: the human closes this window, opens the project's desktop icon and picks `1: 설정 바꾸기`. You change no setting for it and never say that it was changed. An open-source model needs Ollama running with a model in it (manual 11), not with Antigravity; `오픈소스 모델 전용` also needs the full install |
| The newest rules and skills | not this line: the human opens the "AIGenEnv" desktop icon and picks `새 AIGenEnv 버전 받기`. It shows what changed, takes the release and sets up every project again |
| To prepare the finished app for an institution, with no `rules/module-institution.md` yet | `--modules <every module in .aigenenv/project.json>,institution`: the option replaces the list. After it they open the project and say "기관 도입 준비" again |
| The fence for a PC that has none, no fence any more, or agents in other folders too | not this line: the "AIGenEnv" desktop icon, `코딩 에이전트나 도구 더 설치하기`. It asks for 1, 2 or 3 and changes every project of the PC with it |
| The settings of this PC written again, on a new PC too | nothing |
| To work on a PC where the fence cannot run | `--not-isolated`, only after they read that nothing of AIGenEnv then protects the PC, and approvals are the agent's own |

It refuses while files it manages have uncommitted changes, shows what it changes, and keeps
the human's own files. The rules of an update are read by the next session, not this one.

**"이어서 하자" after a change of agent.** Confirm that the previous agent's window is closed,
that `build_entry.py --check` prints `OK` and `git status --porcelain` shows nothing
unexplained. Uncommitted work is the human's to keep or drop. Then do what `state.md`
`## Next` says; with no `state.md`, ask what to do.

## 8. After the command

In the session that starts after it, before any other work. `state.md` is one step behind
here: it still waits for the command, and the command made a commit of its own. When
`.aigenenv/project.json` holds what the command was to set, and that commit is the only
difference between `state.md` and git, tell the human that the command took effect, correct
`state.md` and go on. With any other difference, stop and ask, as skill `handoff` says.

1. `uv run .aigenenv/scripts/build_entry.py --check` prints `OK`, and the archetype's rule is
   in this session's context: name its first heading.
2. `uv run --no-project .aigenenv/scripts/check_fence.py` prints `OK`. On a `DIFF` line, show
   it to the human and stop: the fence does not hold, or it blocks what work needs. In Codex, run
   it once more with `--site`: `OK`, or a message that the site was blocked, is right. In
   non-isolated mode, skip this.
3. For a Python archetype whose `uv sync` fails, or leaves `.venv` without `pyvenv.cfg`:
   remove `.venv` and run it once more. If it fails again, show the human the first error line
   and stop.
4. Tell the human what was set up, in their language: warnings first, then the archetype,
   the modules, the hosting, the coding agent, and the next step in `state.md`.
