# AGENT_DESIGN.md

Which agents exist, where each one's work starts and stops, and how they hand work to each
other, and how one set of roles runs under each supported coding agent. This document is
**not deployed**. Like `TECH_STACK.md`, it is the source from which deployed files are
derived: `agents/*.md` (agent definitions), the orchestration skills, the `hosts/<agent>/`
templates and `scripts/`. Edit here first, then regenerate the derived files. Deployed files
MUST NOT reference this document.

"Coding agent" below means the CLI the human runs (Claude Code, OpenCode, Codex, Copilot,
Antigravity); "agent" alone means a role in §2. Which coding agents are supported, and at
which versions, is recorded elsewhere; a coding agent is supported only after it passes the
tests, and only at the versions that passed.

Precedence is unchanged: `GLOBAL_RULES.md → rules/<project>.md → entry file → current task`.
The **entry file** is the file the coding agent reads at the start of every session: `CLAUDE.md`
under Claude Code, `AGENTS.md` under the others (§10.2). Where this document says `CLAUDE.md`
in a flow that every coding agent shares, read the entry file.
An agent definition adds role-specific behaviour; it never relaxes a rule.

**Precondition.** The `GLOBAL_RULES.md` changes in §9 are made. No file derived from this
document is deployed for a coding agent before every skill an agent definition names exists,
the way that coding agent's entry file brings the rules into a subagent (§10.2) has been
verified on its installed version, its subagents have been shown to load skills and to run
with the tools and model they are given, and the human has confirmed that the machine
agents run on holds no production credentials (§3). Agents run in **isolated mode**: shell
commands run inside OS-level isolation that meets the agent-isolation requirement in
`TECH_STACK.md` — writes only to the repository, its task copies, and a temporary
directory; no reads of personal credential files; network only to allowlisted hosts; a
command that cannot be isolated is not run. Task copies sit outside the main checkout, so
their root is one of the allowed write paths. Worktrees and the git checks here do not
provide this isolation. On a PC where the isolation cannot be installed, the project runs in
**non-isolated mode** (§10.6) instead of not at all: approvals and limits are then the coding
agent's own, and the human is told so when the project is made.

---

## 1. Facts this design depends on

Checked 2026-10-26 against the Claude Code subagent docs
(`https://code.claude.com/docs/en/sub-agents`) and the Codex subagent docs
(`https://developers.openai.com/codex/subagents`); the model rows checked 2026-11-28 against
the Claude Code subagent and model-configuration docs. Re-check against the docs and the
installed CLI version before changing a decision that rests on one.

| Fact | Consequence |
|---|---|
| A subagent cannot hold a dialogue with the human. It receives one prompt and returns one final message | Any phase that is mostly asking (Discover, trying the product) cannot be a subagent. A subagent that needs a decision stops and returns |
| The subagent's final message is the only channel back to the parent | That message carries status only, in a fixed shape (§5). Anything needed later is persisted to a file by the parent before it acts |
| Claude Code custom subagents load `CLAUDE.md` and the git status; their context otherwise starts from the definition body and the prompt | Agent definitions MUST NOT restate global or archetype rules. The entry file is what brings those rules into every agent |
| Nesting: the Claude Code docs say subagents cannot spawn subagents; the v2.1.172 changelog says they can, up to 5 levels | Unresolved. The design MUST NOT depend on nesting: only the main session spawns |
| Definition formats differ by coding agent: Claude Code uses Markdown + YAML in `.claude/agents/`; Codex TOML in `.codex/agents/` (`name`, `description`, `developer_instructions`); Copilot `.github/agents/*.agent.md`; OpenCode `.opencode/agents/`; Antigravity `.agents/agents/<name>/agent.md` | One canonical Markdown form (§6), converted per coding agent by `project-setup` from `hosts/<agent>/` (§10) |
| Subagents and the entry file's rules: Claude Code passes them (verified); Copilot passes them only with `include-custom-instructions: true` in the definition (docs); Codex and OpenCode are expected to (inferred from two docs each); Antigravity's docs say nothing | Rules are delivered per coding agent as §10.2 states, and each way is a test item before that coding agent is supported |
| On Windows, Claude Code and OpenCode run shell commands with Git Bash; Codex always uses PowerShell, Copilot PowerShell 6 or later, and neither can be switched | Commands in skills, rules and definitions use only forms both shells run the same way (§13) |
| Claude Code: a model passed when a subagent is started takes precedence over the definition's `model`; with none, `CLAUDE_CODE_SUBAGENT_MODEL` applies, then the main session's model. `CLAUDE_CODE_SUBAGENT_MODEL_FORCE=1` with that variable set overrides every passed model | The orchestrator passes the model per spawn (§3 Model tiers). The tools manual warns about the force variable |
| Claude Code model aliases (`haiku`, `sonnet`, `opus`) move to the newer model of their family without any change on the user's side; a full model id does not | The tier table holds aliases only, so it rarely needs editing |

---

## 2. Roster

Three subagents, three main-session skills. Nothing else is an agent.

| Role | Runs as | Phase | Reads | Writes | Never |
|---|---|---|---|---|---|
| `discover` | Skill, in an interactive session with the human | Discover | The request, existing `PRD.md`, code only to answer a factual question | `PRD.md`; its approval record in `state.md` | Writes code or `PLAN.md`; leaves an open question in `PRD.md` |
| `orchestrate` | Skill, in the main session | Plan → acceptance review | `PRD.md`, `PLAN.md`, `state.md`, `.aigenenv/model-tiers.local.md`, subagent return messages | `state.md`, `known-issues.md` | Edits code, tests, `PRD.md`, `PLAN.md`; writes in `DECISIONS.md` more than the answers a module rule wants before the plan; forwards a builder's message to the reviewer; merges; raises a tier on its own |
| `planner` | Subagent | Plan | `PRD.md`, `PLAN.md` when amending, the code it needs to size tasks | `PLAN.md` | Writes code; adds a task with no requirement behind it; names a model |
| `builder` | Subagent, in a task copy (§7) | Build | One `PLAN.md` task, its requirement, the code in scope | Code, tests, `DECISIONS.md`, `README.md`, `.env.example` — on its task branch | Touches `state.md`; widens scope; starts another task |
| `reviewer` | Subagent, in a copy at the commit under review | Verify, and the acceptance review | The task text or `PRD.md`'s requirements, the diff range, the check commands, the repository at that commit | Nothing in the repository | Reads `state.md` or `known-issues.md`; fixes what it finds |
| `try-it` | Skill, in an interactive session with the human | Accept | `PRD.md`, `PLAN.md`, `state.md`, the entry file's `## Run` | `## Acceptance` and `## Next` in `state.md`; `known-issues.md` for what the human defers; a copy of the reviewed commit, removed at the end | Edits code, tests, `PRD.md`, `PLAN.md`; says for the human whether something works |

Supporting skills, loaded only when used: `handoff` (closing a session into `state.md`),
`diagnose` (a bug whose cause is unknown; used by `builder` and by single sessions),
`project-setup` (creating a project and asking which coding agent it uses, choosing its
archetype once `PRD.md` is approved, copying its rules, skills, scripts and agent definitions
and the tier table, writing the coding agent's files from `hosts/<agent>/`, switching the
project to another coding agent (§10.7), and recording a stack replacement; run by the human
in an interactive session; when no archetype fits, it writes the project's own
`rules/<project>.md` following `project-rule.md`, a file in its own skill folder that is read
only then).

**Small tasks use none of this.** One session does the task and the human reads the diff.

### Why each boundary is where it is

- **Discover is not a subagent** because it is a conversation. Running it in the
  orchestrator's session would fill that session with the interview, so it gets its own
  session, which closes once `PRD.md` is approved.
- **The orchestrator is a skill, not an agent definition**, because it is the only role
  that runs in the main session, and a skill is the mechanism that loads role instructions
  into the main session on demand.
- **Planner is a subagent** because sizing tasks requires reading code, and that reading
  should not land in the orchestrator's context.
- **Debugging is not a separate agent.** A bug fix is already a builder task that starts
  with a reproducing test; `diagnose` is the procedure the builder follows when the cause is
  unknown. A second agent would add an escalation path the three-strikes rule forbids.
- **One reviewer with two modes**, not two agents. The isolation rules, inputs, and verdict
  are identical; only the depth differs. Two files would duplicate the part most likely to
  drift. The acceptance review is the same reviewer in `check` mode with a wider claim.
- **Choosing the archetype is not an agent.** It needs the human's approval in a
  conversation, as Discover does, so it is a skill the human runs in a session of its own.
- **Trying the product is not an agent.** Only the human can say whether the product is
  what they wanted, and a non-developer often learns what they want by using it. That is a
  conversation, so it is a skill in a session of its own, after the machine checks.

---

## 3. Flow of one Standard task

```
human ──▶ [discover session] ──▶ PRD.md ──▶ human approves
                                              │
          ┌───────────────────────────────────┘
          ▼
[project-setup session] ──▶ archetype and modules, or none ──▶ human approves
     │                       ADR in DECISIONS.md; rules, skills, agent definitions and
     │                       the tier table copied; the entry file brings in the rule
          ┌───────────────────────────────────┘
          ▼
[orchestrate] ──spawn──▶ planner ──▶ PLAN.md ──▶ human approves
     │
     ├─ per task, in PLAN.md order (parallel only for tasks that name each other under parallel with):
     │     record task as spawned (branch, copy, base commit) in state.md
     │     make a copy of the repository, on branch task/<id> at the base commit
     │     spawn builder ──▶ commits on task/<id>, returns status
     │     bring the commits back, verify the return against git, record it in state.md
     │     make a review copy at the returned commit
     │     spawn reviewer (mode by task) ──▶ returns verdict
     │     verify nothing outside the review copy changed, record verdict
     │       approved            → human merges task/<id>, then the merge check (below)
     │       changes required    → findings into state.md, spawn a fresh builder
     │       unverified          → human decides
     │
     ├─ builder BLOCKED / STRUCK_OUT → ask the human, record the answer, respawn a builder
     ├─ planner BLOCKED              → ask the human, record the answer, respawn the planner
     │                                 (a NEEDS starting "PRD:" goes back to a discover session)
     │
     └─ every PLAN.md task done ──▶ acceptance review (reviewer, check mode, all of PRD.md)
             approved            → human runs try-it in a new session
             changes required    → fix tasks by plan amendment, then the review again
             unverified          → human decides
          ┌───────────────────────────────────┘
          ▼
[try-it session] ──▶ app run from a copy of the reviewed commit; the human answers each check
             all works, or deferred by the human → passed; a release may be proposed
             app differs from PRD.md             → fix task by plan amendment
             PRD.md is not what the human wants  → discover, then plan amendment
             (after fixes: acceptance review in full, then try-it again)
```

**The archetype is chosen before planning.** `project-setup` runs right after `PRD.md` is
approved, in the same session or a new one, never inside an orchestrator session. It
matches the facts in `PRD.md` against the archetypes and proposes one with its modules, or
none; the human approves; it records the choice as an ADR, copies the files, and adds the
rule to the entry file (§10.2). When none fits, it writes `rules/<project>.md` by
its `project-rule.md`. The orchestrator does not spawn the planner until the entry file brings in an
archetype rule or the project's own rule: subagents receive rules only through the entry file.

**A stack entry that cannot be used.** When a planner or builder finds that a requirement
needs something the archetype rule's stack does not allow, it returns `BLOCKED` naming the
entry and the requirement. The orchestrator stops. The human runs `project-setup` in a
session of its own, which records the replacement as an ADR and lists it in the entry file;
the orchestrator records the human's answer, and the planner or builder is respawned.

**One task, one human checkpoint.** Every task ends with a reviewer verdict and the human
merging its branch. The next task that depends on it starts only after that merge. This is a
chosen cost of the Human-in-the-Loop policy, not a safety requirement of every change.

**Sequential or parallel.** Tasks run one at a time by default. Two tasks MAY run at the same
time only when each names the other under `parallel with` in `PLAN.md`. The planner may pair
two tasks only when neither blocks the other, directly or through other tasks, and their
file scopes share no file — a directory in a scope counts as every file under it. The human
approves this with the plan; the orchestrator never decides it on its own. Both modes use the same procedure —
a copy and a `task/<id>` branch per task — so switching between them changes nothing
else.

**Reviewer mode.** `adversarial` when the task is in the Always-Standard list or changes a
public interface; `check` for every other Standard task. The orchestrator does not read
code, so the planner states each task's mode in `PLAN.md` with a one-line reason, and the
human approves it with the plan. The orchestrator passes it in the spawn prompt; the
reviewer does not choose it.

**Model tiers.** Shared files name a tier, never a model: `light`, `standard`, `deep`. The
planner runs at `deep`. Each builder runs at the `effort` its task states in `PLAN.md`, with
a one-line reason, approved with the plan. A reviewer runs at `deep` in `adversarial` mode
and `standard` in `check` mode, merge checks and the acceptance review included. Which model
a tier means is per machine and per coding agent: `.aigenenv/model-tiers.local.md`, git-ignored,
copied into the project by `project-setup` from `hosts/<agent>/model-tiers.md`. Before each spawn the
orchestrator reads it and passes the alias for the tier, or spawns the definition made for that
tier where the model is in the file (§10.3); with no file or no line it passes
nothing and the subagent runs on the session's model. The tier and what was passed are
recorded in `state.md`. The orchestrator never raises a tier because something failed: a
builder's tier changes only by the human's direction after `STRUCK_OUT`, recorded in
`state.md`, or by a plan amendment.

**A planner question about `PRD.md`.** When the planner returns `BLOCKED` with a `NEEDS`
that starts `PRD:`, the answer belongs in `PRD.md`, which only a discover session writes.
The orchestrator stops; the human answers in a discover session, `PRD.md` is approved again,
and the planner is respawned against the new approval.

**Merge check.** A verdict covers one commit, not the merge. The human merges with a merge
commit (`git merge --no-ff`); fast-forward, squash, and rebase merges are not used, since
the check below needs the merge commit's two parents. After the human merges, the
orchestrator lets the verdict stand only when both hold, with `state.md` and
`known-issues.md` excluded throughout:

1. Every commit on the target branch between `BASE` and the merge commit's first parent
   changes only those two files — no other code arrived while the task was open.
2. `git diff <approved commit> <merge commit> -- . ':(exclude)state.md' ':(exclude)known-issues.md'`
   is empty — the merge brought in exactly the approved tree, with no hand-made conflict
   edits.

If either fails, a `check`-mode reviewer runs on the merge commit before any other task
starts. While any task is `merged` with its check not yet passed, `unverified` after its
merge, or `integration failed`, no new task starts at all: a new task branches from the
target branch, which is not yet known to be sound. In a parallel run every merge after the first fails condition 1, so it is always
re-checked. That is a deliberate policy — two individually correct changes can break
together — not something a smaller change scope could waive.

**Acceptance before release.** Each task review covers one task. When every `PLAN.md` task
is `done`, the orchestrator runs one more `check`-mode review over the whole feature: base
the target branch's HEAD recorded when the plan was first approved, head the target
branch's HEAD now, and as its claim every requirement in `PRD.md` with its Acceptance
examples, limits and errors. When it approves, the human tries the product in a `try-it`
session. The app runs from a copy of the reviewed commit, made with `git archive` in the
worktrees folder, with its home folders moved into the copy so that its own data can be
deleted with it. The human starts it, from the desktop icon "AIGenEnv" (`hosts/menu.py`), which runs `try_app.py`: an app started
inside the fence cannot be used by a person (on Linux no browser outside reaches it, and it
ends with the command that started it, on every system), and after a release it will run
outside the fence anyway. What stays inside is `Setup`, which downloads and runs other
people's code; the script lets `uv` and `pnpm` download nothing outside, and hands the app no
variable that looks like a secret. An Android build is the exception, since its build tool
downloads by itself. What is tried is the source run on the human's PC, not the installer a
release builds, and the record says so. The file of a desktop or mobile release is therefore tried by
CI: a computer that built nothing installs, starts, updates and removes it, and only then is it
published, with no second question to the human (`rules/module-deployment.md` §5.4, skill `ci-setup` §5b). An item that
needs a live service cannot be tried there, since the copy reaches none. Each Acceptance example becomes a
plain-language check, and the human answers works, odd, or could not try. An odd item is
asked once more: the app differs from `PRD.md` (a fix task), `PRD.md` is not what the human
wants (a discover session first), or the human defers it to a later version
(`known-issues.md`). Only the human defers. After fixes, the acceptance review runs again in
full, and `try-it` asks again only the open items and those of the requirements the fixes
touched. A version is proposed only while the acceptance status is `passed`, for that commit
or one after it.

**Approvals.** Every approval is recorded in `state.md` with the path and commit of the
file approved. `PRD.md` is approved in the discover session, which is a single session and
records it itself; `PLAN.md` and later approvals are given in the orchestrator's session and
recorded by the orchestrator. No agent writes `Approved:` into `PRD.md` or
`PLAN.md`. Before acting on an approval, the orchestrator confirms the file is unchanged since that commit; if it changed, or no record
exists, it stops and asks.

**Rework is always a fresh builder.** A builder that received `changes required` does not
continue its old session. A `DONE` return already guarantees a clean copy (§5), so the
new builder starts from the committed HEAD of `task/<id>`. It gets the task, `BASE`, that
HEAD, the first `BASELINE` recorded for the task, and the findings from `state.md` — not the
previous builder's reasoning — and its first step is to read `BASE..HEAD` against the
findings.

**The baseline is measured once per task.** The first builder of a task measures it at
`BASE`, and the orchestrator records it in `state.md`. Every later builder of that task
receives that recorded `BASELINE` in its spawn prompt and does not measure it again. A
builder that receives no `BASELINE` while HEAD is past `BASE` returns `BLOCKED`.

**After STRUCK_OUT or BLOCKED.** The attempts stay in `state.md` under the task and cause,
and the count does not reset with a new session; only a human direction recorded after
them starts a new count. The copy is kept. If it has uncommitted
changes, the human decides whether they are committed or discarded; no agent discards them.
A builder is respawned only with the human's answer or new direction recorded in `state.md`,
and receives that answer, the earlier attempts, and the recorded `BASELINE`.

**Checks have no outside effects, by environment, not by instruction.** The machine agents
run on holds no production credentials at all: production secrets live only in the hosting
platform's and CI's secret stores. Checks run with test configuration and test credentials,
so a mistaken command fails instead of reaching production, real user data, or anything that
costs money or sends messages. Absence cannot be proven by a check the agent runs; the human
confirms it once when setting up the machine, and that confirmation is part of the
precondition at the top of this document. The `try-it` copy runs with the same test
configuration; `.env` is never copied into it.

A check that needs a live external service is listed separately in `PLAN.md`, uses a test or
sandbox account, and runs only with the human's approval for that run, which the orchestrator
records and passes in the spawn prompt. It may read from and
write to that test account only. A check that can cost money or send a message to a real
person is never run by an agent; the human runs it. A live check is never repeated
automatically on resume; the human decides.

### States and transitions

**Persistence.** The orchestrator's checkout always stays on the branch tasks merge into.
At every transition it writes `state.md` and commits it there before acting, so a session
that stops mid-step leaves a committed record of the step it was in. Task branches start
from that branch and never change `state.md`, so a merge always keeps the target branch's
version; there is nothing to reconcile. The orchestrator is the only writer even when tasks
run in parallel — each task has its own section in the one file. A `try-it` session runs
only when no orchestrator does, and writes only `## Acceptance` and `## Next`.

**Ending the session.** When a `PLAN.md` task reaches `done` and no other task started in
this session is still on its way there — `spawned`, `built`, `reviewing`, `approved` or
`merged` — the orchestrator stops and tells the human to end this session. A session thus
takes one task, or one approved parallel pair, to `done`, or runs one acceptance review. The human
starts a new session with `orchestrate`, or with `try-it` when `state.md` says so, which
resumes from `state.md` as described under Resuming. After a `try-it` round that found something,
the same session goes on with `orchestrate` or `discover`, so that the human need not start one. It waits for running tasks because
ending the session would end a subagent still working in it.

**The plan** has its own status in `state.md`, separate from the tasks:

| From | To | When | Human |
|---|---|---|---|
| — | `drafting` | Planner spawned; recorded first | — |
| `drafting` | `awaiting approval` | Planner `DONE`, verified | — |
| `drafting` | `blocked` | Planner `BLOCKED`, or a malformed or unverifiable return | — |
| `blocked` | `drafting` | The human's answer is recorded; planner respawned | Yes |
| `awaiting approval` | `approved` | The human approves; every task in `PLAN.md` becomes `planned` | Yes |
| `awaiting approval` | `drafting` | The human asks for changes | Yes |
| `approved` | `drafting` | A task needs amending (task `blocked` → `planned` below), or fix tasks are added | Yes |

**Each task:**

| From | To | When | Human |
|---|---|---|---|
| `planned` | `spawned` | The plan is `approved`; copy made | — |
| `spawned` | `built` | Builder `DONE`, verified against git | — |
| `spawned` | `blocked` | Builder `BLOCKED`, or a malformed or unverifiable builder return | — |
| `spawned` | `struck out` | Builder `STRUCK_OUT` | — |
| `blocked`, `struck out` | `spawned` | The human's answer is recorded | Yes |
| `blocked` | `planned` | The human decides the task must change; it is `planned` again once the amended plan is `approved` | Yes |
| `built` | `reviewing` | Review copy made | — |
| `reviewing` | `approved` / `changes required` / `unverified` | Reviewer verdict, verified | — |
| `changes required` | `spawned` | Fresh builder for rework | — |
| `unverified` | `reviewing` or `blocked` | The human decides: review again, or treat as blocked | Yes |
| `approved` | `merged` | The human merges | Yes |
| `merged` | `done` | Merge check: verdict stands, or the merge-commit review approves | — |
| `merged` | `unverified` | The merge-commit review returns `unverified` | — |
| `merged` | `integration failed` | The merge-commit review returns `changes required` | — |
| `integration failed` | `done` | A fix task added by the human is merged, and the check-mode review of that merge commit approves | Yes |

**Acceptance**, one status for the whole of `PRD.md`:

| From | To | When | Human |
|---|---|---|---|
| — | `pending` | The plan is first approved; `Base` recorded | — |
| `pending` | `reviewing` | Every `PLAN.md` task `done`; acceptance review copy made | — |
| `reviewing` | `review approved` / `changes required` / `unverified` | Reviewer verdict, verified | — |
| `changes required`, `unverified` | `pending` | Fix tasks added by an approved plan amendment | Yes |
| `unverified` | `reviewing` | The human decides to review again | Yes |
| `review approved` | `trying` | A `try-it` session starts at the reviewed commit | Yes |
| `trying` | `passed` | Every item works, or the human deferred it | Yes |
| `trying` | `pending` | An odd item goes to a fix task or to a `PRD.md` revision | Yes |
| `passed`, `review approved` | `pending` | An approved plan amendment adds a task | Yes |

No other transition exists. Nothing returns to `approved` or `passed` except through a new
review, and nothing is reverted automatically: undoing a merge is the human's action.

**Resuming.** A new orchestrator session compares `state.md` with git before spawning
anything. For a task left `spawned` or `reviewing`, it inspects both the branch and the
copy. No commits past the last recorded one and a clean copy: the step is redone.
Anything else — new commits, or uncommitted changes — goes to the human, who decides what is
kept. No agent resets, discards, or force-removes to make resuming possible. A `try-it`
session left `trying` continues from the items not yet answered.

---

## 4. File ownership

One writer per file at any moment. This is what makes parallel builders mergeable.

| File | Writer | Notes |
|---|---|---|
| `PRD.md` | `discover` session | Committed before the human is asked to approve it |
| `PLAN.md` | `planner` | Each task names: its requirement (identifier, or heading verbatim), what blocks it, file scope, files to delete, seams under test, done condition, review mode with its reason, effort with its reason, `parallel with`. Live checks sit in their own section, each marked `human-run` when it can cost money or message a real person. The planner has no `Bash`; the orchestrator commits the file before asking the human to approve it |
| Code, tests | `builder`, on `task/<id>` only | |
| `DECISIONS.md`, `README.md`, `.env.example` | `builder`, in the commit that caused the change, when the task's file scope includes the file | See "Shared records" below |
| The entry file; the copied rules, skills, scripts (`.aigenenv/scripts/`) and agent definitions; `rules/<project>.md`; the coding agent's settings and plugin files (§10); `.aigenenv/project.json`; `.aigenenv/entry.md` | `project-setup`: the human runs `set_up_project.py` for the files, the session writes the choices into `.aigenenv/entry.md` | Also writes the ADR for the archetype choice or a stack replacement. No subagent and no orchestrator changes these files, and the protection settings (§10.5) stop a shell command from doing so |
| `.aigenenv/model-tiers.local.md` | `project-setup` session copies it; the human edits it | Git-ignored, never committed: the mapping is per machine. Read only by the orchestrator |
| `incidents.md` | The session or builder that ran `diagnose`, appending one line (§8 diagnose) | Exists only when `PRD.md`'s Constraints record both `Security level: production` and `institution adoption is possible`. A builder writes it only when its task's file scope includes it |
| `state.md` | `orchestrate`; when no orchestrator is running, the single session that is — including the `discover` session recording the PRD approval and the `try-it` session recording `## Acceptance` | Committed only on the branch tasks merge into, at every transition. Task branches never change it |
| `known-issues.md` | `orchestrate` or the `try-it` session, after the human decides to defer | Same branch as `state.md`. A subagent proposes — a builder in `NOTES`, a reviewer in `FINDINGS` — never writes |
| Review verdict | Nobody writes a file | The orchestrator records it in `state.md`; the approved verdict line goes into the merge commit message the human makes |

**A file outside scope.** A builder that needs to change a file outside its task's scope —
shared test setup, project metadata — returns `BLOCKED` naming the file. The orchestrator
does not widen scope; the plan is amended. Pairing two tasks under `parallel with` does not
grant either of them the shared file. Before each commit the builder runs `check_scope.py`, which compares every
changed, new and deleted file with the scope, so a stray edit is caught by the builder and not first by the reviewer.

**Shared records.** `README.md`, `.env.example`, and `DECISIONS.md` are in a task's file
scope only when the planner expects that task to change them — a new setup step, a new
environment variable, a decision needing a record. They are not added to every task: each
is one shared file, and two tasks holding the same one are never paired under
`parallel with`.

**Deletions are named at Plan.** A task that removes files lists each one by path. The
human's approval of the plan is the explicit approval for deleting exactly those files.
Any other deletion is still a Blocking action, and the builder returns `BLOCKED`. The
`try-it` copy is not a repository file: the session that made it removes it, after
telling the human and getting their yes.

**Done conditions are checkable as written.** Each states the command to run, the
environment it needs, and the expected result. What no command can check states what to
observe and what counts as passing.

**Seams are agreed at Plan.** A builder cannot ask the human which interface to test, so the
planner proposes the seams for each task in `PLAN.md` and the human approves them with the
plan. A builder that finds a seam unworkable returns `BLOCKED` with the seam it proposes
instead and why; the planner amends that task and the human approves the amendment. A seam
that does not exist yet is built by the same task or by a task it is blocked by.

**Amendments stay inside the named tasks.** The planner edits `PLAN.md` in place and changes
only the tasks the prompt names, adding new ones when the prompt asks for fix tasks. When
the change makes another task's `blocked by` or `parallel with` wrong, it returns `BLOCKED`
naming those task ids instead of editing them.

---

## 5. Spawn prompt and return message

**Spawn prompt** (orchestrator → subagent) contains only the items below, each taken from
`PLAN.md`, `state.md`, or git. Never a summary of earlier sessions. The model is passed with
the spawn, not in the prompt (§3 Model tiers).

| Role | Always | When it applies |
|---|---|---|
| `planner` | — (`PRD.md` is read from the repository root) | Amending: the task ids to amend and the reason. Fix tasks for acceptance: each item's requirement id and what was seen. Respawn after `BLOCKED`: the human's recorded answer |
| `builder` | The task text from `PLAN.md`, the requirement it traces to, the file scope, the copy's absolute path, the check commands, `BASE` | Rework: the HEAD of `task/<id>` to start from and the reviewer's findings. Any respawn: the first recorded `BASELINE`. Respawn after `BLOCKED` or `STRUCK_OUT`: the human's recorded answer and every earlier attempt |
| `reviewer` | The task text, the base and head commits, the mode, the check commands, the review copy's absolute path | Acceptance review: that it is one, and `PRD.md`'s whole `## Requirements` section quoted as written in place of the task text |

Any role that runs checks also receives the live checks the human approved for this run.
A live check not named there is `not run`. The check commands are the ones the project's
entry file lists.

**Return message** (subagent → orchestrator). One schema per role; nothing else in the
message.

`planner`
```
STATUS:   DONE | BLOCKED
NEEDS:    <the decisions required, numbered; one about PRD.md starts "PRD:">   required when BLOCKED
```

`builder`
```
STATUS:   DONE | BLOCKED | STRUCK_OUT
TASK:     <PLAN.md task id>
BASE:     <full SHA the branch started from>
COMMIT:   <full SHA of task/<id> HEAD, or none>
BASELINE: <command → exit code for each check failing at BASE, or none>   on a respawn, the received value unchanged
CHECKS:   <command> → exit <code> | n/a | not run (<reason>)   one line per configured check
NOT REACHED: <paths the checks did not cover, or none>
NOTES:    <notify-tier changes, unrelated problems noticed, known-issues proposals, or none>
NEEDS:    <the decision required>                       required when BLOCKED; with STRUCK_OUT, questions of fact for the human, or none
ATTEMPTS: <cause / change / observation>                required when STRUCK_OUT, one per attempt
```

`reviewer`
```
VERDICT:  approved | changes required | unverified
TASK:     <PLAN.md task id, or acceptance>
COMMIT:   <SHA at start> <SHA at end>
TREE:     clean | dirty (<changed paths>)               review copy at the end
CHECKS:   <command> → exit <code> | n/a | not run (<reason>)
NOT REACHED: <paths neither the checks nor the reproduction covered, or none>
FINDINGS: <severity> <file:line> <what, how reproduced> <smallest fix> [pre-existing], or none
```

**Malformed or unverifiable returns are never filled in.** A builder or planner message
missing a required field is `BLOCKED`. A reviewer message missing a field is `unverified`.

**The orchestrator checks every return against git before recording it.** Builder: its commits
are brought back first (§7), `COMMIT` is then the HEAD of `task/<id>`, `BASE` matches the recorded base, on a respawn
`BASELINE` matches the recorded one, and on `DONE` the task copy is clean. Reviewer: both
commits equal the one it was given and `TREE` is clean. Planner: `PLAN.md` is the only
changed file in the checkout. After a reviewer or planner returns, the main checkout and
every other copy have the HEAD and status they had before the spawn. Any mismatch makes
the return `unverified` (reviewer) or `BLOCKED` (others) and goes to the human.

This check detects changes to files inside the repository and its copies. It does not see
files outside the repository or effects on external systems; those are controlled by the
check-environment rule in §3, not detected.

---

## 6. Agent definition files

| Item | Decision |
|---|---|
| Location in this repository | `agents/<name>.md` |
| Location in a project | Converted by `project-setup` into the coding agent's own location and format (§10.3) and committed. Under Claude Code the canonical file is copied unchanged to `.claude/agents/<name>.md` |
| Language | English |
| Frontmatter | `name`, `description`, `tools` — nothing else in the canonical file. A converted file adds only what §10.3 lists for its coding agent |
| Length | SHOULD stay under 120 lines. Every spawn pays for the whole file. A safety rule is never dropped to meet it |
| Content | The role's §8 behaviour, §5 return schema, and inputs. The reasons in §2 and the rejected patterns stay in this document |

Body sections, in this order: **Role** (one paragraph) / **Inputs** / **Outputs** /
**MUST NOT** / **Procedure** (role-specific steps; shared procedures by skill name only) /
**Return** (the §5 schema).

| Choice | Status |
|---|---|
| Frontmatter limited to `name`, `description`, `tools` | Default |
| A coding-agent-specific file generated from the canonical file by `project-setup` (§10.3) | Default for every coding agent other than Claude Code |
| Editing a generated file by hand | Prohibited — the next generation overwrites it; change `agents/<name>.md` or `hosts/<agent>/` instead |
| `model` in a committed definition | Prohibited — pins a vendor and a price into a shared file; the orchestrator passes a tier's model per spawn from the machine's tier table. Where a coding agent cannot take a model per spawn, §10.3 says how the tier reaches it |
| A tier table committed to the repository, or a model named in `PLAN.md` or `state.md` instructions | Prohibited — the mapping is per machine; a committed one pins a vendor into every clone |
| `skills:` preloading, `memory:`, `color`, `maxTurns` | Prohibited — tool-specific, and preloading is how plugin bundles occupy context |
| `isolation: worktree` | Prohibited — the orchestrator makes the copies (§7), the same way under every coding agent |
| Restating `GLOBAL_RULES.md` or archetype rules in a definition | Prohibited — they arrive via the entry file; a copy drifts |
| Citing section numbers of other documents | Prohibited — section numbers change in step 3 |

**What `tools` enforces and what it does not.** `reviewer` gets no `Edit` or `Write`, but it
needs `Bash` to run checks, and `Bash` can write anywhere. `planner` gets `Write` and `Edit`
for `PLAN.md` — `Edit` so an amendment changes only the named tasks — and no `Bash`, but both
take any path. Neither is read-only by
configuration. What holds instead: the reviewer works in a disposable copy that is never
merged, and the orchestrator's after-return check in §5 detects repository changes outside
it and any planner write other than `PLAN.md`, within the limits stated there.

`builder` lists `Skill`: a subagent whose `tools` omit it cannot load any skill, and the
builder follows `diagnose` and `adr`. `planner` and `reviewer` follow no skill and do not list
it.

Converting the file format is not enough to support a coding agent. Its tool restriction,
isolation, rule delivery and model selection must give the same guarantees, shown by the
tests, and its model names go into its own tier table template (`hosts/<agent>/model-tiers.md`).
Where a coding agent's tool restriction is weaker than `tools` above, §10.3 says what holds
instead.

---

## 7. Task copies

Each builder and reviewer works in a **copy**: a whole repository of its own, with its own
commit history, beside the main checkout in `../<repo>.worktrees/`. A git worktree was the
first choice and does not work everywhere: its commits are written into the main repository's
`.git/worktrees`, which Claude Code's Linux sandbox keeps read-only. One way for every coding
agent also keeps a switch (§10.7) free of surprises.

| Step | What `copy_repo.py` does |
|---|---|
| `make` | Creates the copy at a commit: on a new branch `task/<id>` for a builder, on no branch for a reviewer. The repository's own git settings and hooks go with it; remotes do not, so nothing can be pushed from a copy |
| `list` | Name, branch, commit, and clean or dirty, for every copy |
| `bring` | Takes the commits of `task/<id>` into the main repository, right after the builder returns. It only adds: a copy whose history lost the base or an earlier commit is refused |
| `remove` | Deletes a copy that is clean and whose commits are all in the main repository. Anything else is refused |

- The orchestrator is the only one that runs it. A path, a branch or a copy that `state.md`
  does not record is the human's to decide.
- A builder works only in its copy. A reviewer never enters the builder's copy.
- **What the fence does not cover.** It keeps commands from changing the main repository's
  `.git/config` and hooks, but a copy's are writable, and either can start a program when git
  runs there. `list`, `bring` and `remove` first compare both with the main repository's,
  reading them as plain files, and stop on any difference before git runs in the copy. Only
  commits cross over; settings and hooks never do.
- Commits travel in a bundle file, not by a fetch from the folder: on Windows the fence is
  another account, and git refuses to read a repository that another account owns.
- The orchestrator never resets, or deletes a branch or a copy, to clear a failure; it records
  the state and hands it to the human.
- The `try-it` copy, `try-<12 characters of the SHA>` in the same folder, is a different thing: plain files
  from `git archive`, with no `.git`, made by `try_app.py`, which its session removes, with the human's yes,
  when it ends.
- Procedure: skill `orchestrate`.

---

## 8. Behaviour each definition must carry

What makes each role work, stated as behaviour. Definitions and skills are written from this
section, never by editing someone else's text.

**planner**
- Writes no code, and proposes no plan content before it has read `PRD.md` in full.
- Slices work vertically: each task delivers one thin end-to-end behaviour that can be
  verified on its own, not one layer of many features.
- Each task states what blocks it, the files it may touch, the files it deletes, the seams
  its tests use, and a done condition a fresh session can check — command, environment,
  expected result.
- Puts `README.md`, `.env.example`, or `DECISIONS.md` in a task's scope only when that task
  is expected to change it.
- States each task's review mode and why, and pairs tasks under `parallel with` only under
  the rule in §3.
- States each task's effort and why: `light` when the change follows a pattern already in
  the code; `deep` when the design is not settled by the requirement and the code, or a
  mistake could lose data or open a security hole; `standard` otherwise. Names no model.
- Turns each acceptance item it is given into a task naming the item's requirement; an item
  the requirement's text does not cover is a `PRD:` question, not a task.
- Asks nothing it can look up in the code. A question only the human can answer goes into
  its return as `BLOCKED`; one whose answer belongs in `PRD.md` starts `PRD:`.
- On `BLOCKED`, leaves `PLAN.md` exactly as it found it — absent or unchanged — so no
  half-written plan is left uncommitted in the checkout.
- Opens `PLAN.md` with `## Terms`, giving each `PRD.md` term the name code uses; new seams and
  concepts take those names, and an amendment never renames one.
- When `PRD.md`'s Constraints record both `Security level: production` and `institution
  adoption is possible`, puts `incidents.md` in the file scope of every task that fixes a
  bug, so the fix can record it (diagnose below).

**builder**
- Baseline, once per task, before the first change: the first builder runs the configured
  checks at `BASE` and reports what already fails, so failures it did not cause are known.
  A respawned builder uses the `BASELINE` in its prompt and does not measure it again.
- Then, for a behaviour change: write one failing test, the least code that passes it,
  repeat. Never write all the new tests before any code.
- Every test it writes or changes names the requirement it checks — the task's `PRD.md` id
  (`R3`) in the test's name or a marker beside it — so a requirement can be traced to its
  tests without reading git history. A test that checks no requirement of the task is not
  written.
- Tests go through the agreed seam and assert behaviour, never internals. An expected value
  comes from the requirement or a worked example, never recomputed the way the code does.
  The input limits, error conditions, and boundaries the requirement states are tested; ones
  it does not state are not invented. A new test fails by its assertion; an import, fixture,
  or environment error is not the failure the requirement describes.
- Rework starts by reproducing each finding, as a failing test where it is behavioural.
- Checks run only with the setup the project documents. A check that would need the
  environment or project files changed to run is `not run`, with the reason.
- Refactoring changes no behaviour, and afterwards every check that passed before it still
  passes; checks that already failed at `BASE` stay recorded, not counted against it. It is
  never mixed into the commit of a behaviour change.
- Stages paths by name, never everything at once, and before each commit reads the staged
  diff and runs `check_scope.py` (every changed file is inside the file scope) and
  `check_repo.py` (no personal data, no settings that run by themselves). It commits only when
  both print `OK`. Synthetic data that must look real is `BLOCKED` once: the human confirms that
  it is synthetic, and the next builder lists the file in `.aigenenv/allowed-data.txt`. Its own stray edit is undone; a file the task truly needs, or a finding that
  was there at `BASE`, is `BLOCKED`.
- Deletes only the files the task names for deletion.
- Returns `DONE` only with every change committed and the copy clean, and with `CHECKS`
  run at that committed HEAD.
- Earlier attempts count toward three strikes only when they were at the same cause, and
  until a human direction recorded after them.
- A bug starts with a test that fails for the stated reason; when the cause is unknown, it
  follows `diagnose`.
- A change that makes a decision needing a record adds it to `DECISIONS.md` in the same
  commit, following `adr`.
- What the rules say to report rather than ask about — a notify-tier change, an unrelated
  problem it noticed, something that may belong in `known-issues.md` — goes in `NOTES`.

**reviewer**
- Its job is to break the claim, not to confirm it. The builder's account is one of the
  things under test, and the reviewer never receives it.
- Reproduces the central claim by running it — a guard in the application is verified by
  making it fire. Reading alone never approves runtime behaviour. The central checks are the
  done condition and the requirement's behaviour. When the agreed seam cannot show that
  behaviour, the reviewer verifies it another way within the requirement and reports the
  seam as a finding.
- In an acceptance review the claim is every requirement in `PRD.md`: each Acceptance
  example and each stated limit and error is run at head; file scope is not judged.
- Records the commit at start and end; if it moved, the verdict is `unverified`. Evidence
  produced at another commit cannot support `approved`.
- Lists in its findings every place in the range where an existing test was deleted, made to
  skip, or had its expected value changed. When the task text does not require that change,
  the finding is `high` and the verdict is `changes required`.
- Never edits, formats, or fixes, inside or outside the reviewed tree; scratch work goes to a
  temporary directory. `git status` is clean before it returns. If it is not, the reviewer
  reports `TREE: dirty` with the changed paths and the verdict `unverified`, and does not
  clean it.
- A failure that shows the product is wrong is a finding. A failure that prevents
  verifying — a check that errors before it tests anything, a timeout, a missing tool, an
  unrun central check — is `unverified`, never `approved`.
- Verdict precedence: HEAD moved or tree dirty → `unverified`; otherwise a reproduced
  critical or high finding the range introduced → `changes required`; otherwise a central check not verified →
  `unverified`; otherwise `approved`.
- Names the paths neither the checks nor its reproduction reached, in `NOT REACHED`, and
  marks a finding pre-existing only when the faulty lines are unchanged in the reviewed diff
  and the reproduction does not pass through changed code, saying both in the finding.
- Severity: **critical** — data loss, a security breach, or a wrong result reaching users with
  no workaround; **high** — a requirement of the task not met, or a defect a user hits in
  normal use; **medium** — a defect only in an edge case; **low** — anything else.
- Any critical or high finding the range introduced is `changes required`. With only medium
  or low findings, or `pre-existing` ones, the verdict is `approved` and the findings are
  listed; the orchestrator records them and the
  human decides at merge whether each becomes a new task or goes to `known-issues.md`.
- Both modes run the checks the project configures, in this order where present — type
  check, lint, build, test — read the diff against the task, and reproduce the central claim
  by running the done condition and the requirement's behaviour through the agreed seam. A
  check the project does not configure is `n/a`; one that could not run is `not run` with
  the reason.
- Both modes report, as `low`, added or changed lines that work but serve nothing the task
  asks: an abstraction with one use and no stated reason, a comment that restates its
  code, code nothing calls. Unchanged code is not searched for these.
- `check` mode reports a defect it comes across but does not search past the task and its
  diff.
- `adversarial` mode adds a counter-example search in the order security, data integrity,
  correctness, performance, over the changed code, what it calls, and the callers whose
  behaviour it changes. A change to stored data is run against existing test data, not
  only an empty store. Each suspected defect is reproduced before it is reported.

**discover**
- One question at a time; facts it can look up are not asked.
- Ends only when every open question is answered. Unanswered becomes out of scope, written
  as such, never deferred silently.
- Asks for the facts that decide the archetype: whether the product is installed on a PC,
  opened in a browser, used on a phone, or installed into an AI coding tool; who uses it and
  whether they share data; whether it must work without a network; which files it reads or
  writes; which of four uses it has (personal, free public, work, revenue). It writes them into `PRD.md` and names no
  archetype, framework, or library there.
- Asks the security level apart from the use and records it as `Security level:
  verification` (the human and a few people around them, no real work data or personal data,
  not run as a service) or `Security level: production` (a real service on an internal
  server, a public service real users use, or real work data or personal data); rules read
  that line. It asks the `Security` area — admin functions, critical functions,
  file upload and download, and whether the product will be audited or security-tested by
  an institution — and records the answers under `## Constraints`.
- When the product has an AI feature, asks what the AI does, its autonomy (drafts only /
  answers directly / acts on the user's behalf), which actions need a person's approval,
  the harm when it is wrong, where the model runs (this PC / an outside service / an
  institution's server) and the cost limit, and records them in `PRD.md`.
- When the use is work or free public, asks whether the product may later be adopted onto a
  public institution's official servers; when it is work, also whether real work documents or personal data will be
  used while building or trying it; each choice says in one line what it changes. Yes or
  don't know is recorded as `institution adoption is possible`. Possible
  adoption with real personal data opens the impact-assessment questions (number of data
  subjects, sensitive or unique identifying data, links to other systems); a size that meets
  the legal threshold is recorded under `## Constraints`.
- On a change from verification to production: stops while a recorded impact-assessment
  threshold is unresolved, showing which answer met which threshold and the three ways out;
  with possible adoption, makes sure the usage-metrics requirement exists for a web app with
  a server, records the pilot start date under `## Constraints`, and tells the human that the
  pilot log and the incident ledger now fill themselves.

**try-it**
- Starts only when the acceptance review approved a commit and nothing but `state.md` and
  `known-issues.md` changed after it, and no `.env` file is committed at that commit.
- Runs the app from a copy of that commit, never from the main checkout or a task copy, with
  the test configuration the project documents and its home folders inside the copy. The
  agent makes the copy and installs its libraries inside the fence; the human starts and
  stops the app from the desktop icon "AIGenEnv", which runs `try_app.py`; the agent reads the log.
  Every way the session ends — finished, failed start, stopped early — asks the human to stop
  the app and removes the copy, with the human's yes; what cannot be removed is recorded.
- Says what was tried: the source on the human's PC, not the installer a release builds,
  which CI installs and starts before it is published (skill `ci-setup` §5b).
- An item that needs a service in `PLAN.md`'s live checks is not tried; the human decides
  what happens to it.
- Reports an error in the app's log to the human as a fact, without judging the item.
- Turns each Acceptance example and each stated limit and error into one check in the
  human's language: what to do, with the example's values, and what they should see.
- Shows the checks of one requirement together and records each answer separately — works,
  odd, or not tried, with the human's words — committing after each requirement.
- Asks once more about an odd item, quoting the requirement's sentence beside the human's
  words: the app differs from `PRD.md`, `PRD.md` is not what they want, or next version.
  Only the human defers; an item not tried and not deferred keeps the round open.
- When the app does not start, asks whether the run instructions, the computer, or the app
  is at fault, suggesting what the log points to; only an app fault becomes a fix task.
- Fixes nothing and judges nothing for the human.

**diagnose**
- Reproduce, narrow, form one hypothesis, test it. No fix before a failing test shows the
  cause.
- An attempt is a wrong guess or a failed fix at one place. After three, narrow further
  without guessing; a different place is a new cause.
- Escalation goes to the human when nothing narrows further, with questions of fact a
  non-developer can answer, never to another agent with wider authority.
- When `PRD.md`'s Constraints record both `Security level: production` and
  `institution adoption is possible`, ends — with a fix or a stop — by appending one line to
  `incidents.md`: date, symptom, cause, and the fix commit or the stop. It only appends;
  earlier lines are never changed.

**handoff**
- Writes `state.md` with the next action first and the history after it.
- Facts come from `git` and the files, not from what the session remembers.
- Writes a minimal valid `state.md` before anything else, so a session that runs out of room
  still leaves one.

### Rejected patterns

| Pattern | Why not |
|---|---|
| Installing a ready-made bundle of agents, skills, or hooks | It occupies context at every session start, and its parts assume each other |
| A definition that preloads skills | The same cost, paid on every spawn |
| A verifier that fixes simple errors itself | It is then the author of what it approves |
| A checkpoint stash in the author's working tree | Touches work the agent did not create |
| An escalation chain of increasingly powerful agents, or a model raised automatically after a failure | Three failures mean the model of the problem is wrong; a stronger agent repeats it faster |
| A coverage percentage as a done condition | Met by tests that assert nothing |
| Work tracked in an external issue tracker | Files in the repository are the only interface |
| Agents that message each other | Same reason |
| Compressing a session to continue it | The session closes; `state.md` carries what matters |
| Releasing first and trying the product afterwards | A desktop or mobile release cannot be changed once published, and a web release meets real users first; trying a local copy costs minutes |
---

## 9. Changes this design requires elsewhere

`GLOBAL_RULES.md` (step 3, done):

- Orchestration: "does not edit files" becomes "edits only `state.md` and `known-issues.md`".
  Tracking state is impossible otherwise.
- Scope: "updating `state.md` is always inside scope" holds only when no orchestrator is
  running; in an orchestrated run, subagents report and the orchestrator writes.
- Phases: every phase approval is recorded in `state.md` with the path and commit of the
  approved file, instead of an `Approved:` line in the file itself.

`GLOBAL_RULES.md` (step 7-2, done):

- Session start: in an orchestrated run, a subagent reads what its spawn prompt names
  instead of `state.md`; only the orchestrator reads and reconciles it. The `state.md` in a
  task copy is the one at `BASE` and is stale by construction.

`rules/module-deployment.md` (done with the acceptance step): a version is proposed only
while `state.md`'s `## Acceptance` is `passed`, for its `Try-it` commit or one after it.

Entry file template (`hosts/entry.md`): one text for every coding agent, copied to
`.aigenenv/entry.md`, which is the file that is edited. `.aigenenv/scripts/build_entry.py`
makes the entry file from it and the rule files, in the form the coding agent needs (§10.2).
The result MUST bring `GLOBAL_RULES.md` and the archetype rule — or the project's own
`rules/<project>.md` — and any module rules into context, because that is the only way
subagents receive them. `.aigenenv/entry.md` lists the project's check commands, which the
orchestrator passes to builders and reviewers, each stack replacement with its ADR number, and
a `## Run` section for `try-it`: `Setup` (install from the lockfiles, with test
configuration), `Start` (start the app), `Open` (a local URL, or "a window opens"). A switch
(§10.7) does not touch it. The AIGenEnv commit that the rules, skills and scripts were copied
from is in `.aigenenv/project.json`.

Skills to draft (step 7): `orchestrate`, `discover`, `handoff` (including the `state.md`
template), `diagnose`, `adr`, `lockfile-conflict`, `try-it`. An agent definition that names a skill is not deployed until that
skill exists.

Skill for setting up a project (step 9-1): `project-setup`, with `project-rule.md` in its
folder. It has two halves. The skill decides with the human: coding agent, archetype,
modules, hosting, and what to do when a stack entry does not fit. `hosts/set_up_project.py`
writes the files. The human runs it in a terminal, because it writes the settings that hold
the fence up; it shows every change, asks once, and does the same job for a new project, a
chosen archetype, a switch and an update. The script:

- writes the chosen coding agent's files for this OS (§10.1);
- copies `hosts/<agent>/model-tiers.md` into the project as
  `.aigenenv/model-tiers.local.md` and adds that path to `.gitignore`;
- adds the archetype's package registries and runtime download hosts to the isolation's
  network allowlist, so that `Setup` and the builders' checks can install inside it;
- copies `scripts/` to `.aigenenv/scripts/` (§13);
- writes the commit author into `.git/config` (§10.5);
- puts every rule, `TECH_STACK.md` and `project-rule.md` in `.aigenenv/cache/reference/`
  (git-ignored) while the project has no archetype: a fenced session cannot read AIGenEnv's
  own folder, and writing a project's own rule needs them;
- switches the project to another coding agent (§10.7).

Its re-test in the test project adds: dependencies install in a task copy with that
allowlist while a host not on it is still refused; a `try-it` copy can be written to and
removed from the worktrees folder; with `HOME` and the `XDG_*` folders (on Windows
`USERPROFILE`, `APPDATA` and `LOCALAPPDATA`) moved into the copy, `Setup` installs; the human's
line starts the app and it can be opened, as a window or a local URL; the model passed with a spawn
is the one the subagent runs on. Any of these failing changes this design before the files
derived from it are deployed.

Tools manual (step 8): editing `.aigenenv/model-tiers.local.md` and the template;
`CLAUDE_CODE_SUBAGENT_MODEL_FORCE` overriding every passed model.

Skills already written that this revision changed (step 9-2, done): `orchestrate` and `try-it`
read the tier table, the checks and `## Run` from the new places (`.aigenenv/model-tiers.local.md`,
`.aigenenv/entry.md`), and `orchestrate` finds the definition files and passes the model as each
coding agent needs (§10.3). `try-it` no longer checks isolation settings: the app runs outside
the fence, started by the human.

---

## 10. Coding agents

### 10.1 What differs per coding agent, and where it lives

Rules, skills, scripts and the role definitions in `agents/` are one set. Only what the
coding agent itself reads differs, and it lives in `hosts/<agent>/` in this repository:

```
hosts/
  set_up_project.py   makes a project, switches its coding agent, updates its rules
  open_project.py     what the shortcut runs: opens the project where the human chose
  start.py            the coding agent's own window: checks the fence, then starts the coding agent
  window.py           VS Code: gives its panel the fence, then opens the project
  pc.py fence.py definitions.py shortcut.py entry.md     shared by the two
  <agent>/host.py     this coding agent's files, settings, protection and start command, for
                      every OS and for non-isolated mode (§10.3–§10.6, §10.8)
  <agent>/model-tiers.md     tier → this coding agent's model names
  <agent>/…           files copied as they are: a hook, a plugin, a managed settings file
  windows-shell/      source of the Windows shell wrapper shared by Claude Code and OpenCode (§11)
```

`set_up_project.py` writes these into the project; the human writes none of them. One coding
agent at a time: the project holds only the current coding agent's files, never every
coding agent's — Copilot reads both `CLAUDE.md` and `AGENTS.md`, so two entry files would
load the rules twice.

| Kind | Where | Committed |
|---|---|---|
| The choices: coding agent, archetype, modules, AIGenEnv commit, and the SHA-256 of each copied file, which shows a later hand edit | `.aigenenv/project.json` | Yes |
| Rules, skills, scripts, role definitions without a model name, the entry file and its source | The project | Yes |
| Settings that hold this PC's paths, per-tier definitions, the tier table, the set-up command and the command that installs more tools | The project, git-ignored | No: `set_up_project.py` writes them again on each PC |
| Fence settings no command may read | `~/.aigenenv/projects/<key>/` | — |
| What a coding agent reads only from the user's own settings | The user's settings file, merged; the first version is kept as `<file>.before-aigenenv` | — |

### 10.2 Rule delivery

| Coding agent | Entry file | How the rules arrive | Test before support |
|---|---|---|---|
| Claude Code | `CLAUDE.md` | `@GLOBAL_RULES.md`, `@rules/<archetype>.md` (and module rules) lines | Verified on 2.1.332 |
| Copilot | `AGENTS.md`; no `CLAUDE.md` is written | The same `@` lines in `AGENTS.md`; every agent definition has `include-custom-instructions: true`, without which a Copilot subagent gets no repository instructions | Rule marker reaches a subagent; rules not loaded twice |
| OpenCode | `AGENTS.md` | `opencode.json` `"instructions": ["GLOBAL_RULES.md", "rules/<archetype>.md", …]`; OpenCode has no `@` | Rule marker reaches a subagent |
| Codex | `AGENTS.md`, generated | `build_entry.py` writes `AGENTS.md` as the project part followed by the full text of `GLOBAL_RULES.md`, the archetype rule and module rules, and sets `project_doc_max_bytes` in the project's `.codex/config.toml` above the file's size. Codex has no `@`, and its default limit (32 KiB) would cut the rules: `GLOBAL_RULES.md` alone is about 31 KB. The file is regenerated whenever a rule file is updated, and never edited by hand | The raised limit is read from the project config; rule marker at the end of the archetype rule reaches a subagent |
| Antigravity | `AGENTS.md`, with a list of the rule files to read | `build_entry.py` writes `GLOBAL_RULES.md` (3 parts) and the archetype rule (2 parts) to `.agents/rules/`, each with `trigger: always_on` in its frontmatter: without a trigger Antigravity leaves the file out and says nothing, and it cuts a file at 24 KB. It loads about 20,000 tokens of rules, the largest files left out first, so `GLOBAL_RULES.md` always arrives, a long archetype rule partly, and modules are not placed there. `AGENTS.md` and every agent definition therefore tell the agent to read each rule file to its end before other work. Every agent definition also lists the parts in `rules:` (`"//.agents/rules/<file>.md"`), without which a subagent gets none | Rule marker reaches a subagent and the main session: all of `GLOBAL_RULES.md`, and the list (passed) |

Subagents are spawned from the main session, whose working folder is the main checkout, so
they receive the rules from the main checkout's entry file — not from the one in a task
copy, which is the one at `BASE`. The rule-delivery test spawns the subagent into a
task copy to show this; if a coding agent reads that one instead, a switch with a
task in flight (§10.7) needs another step, decided then.

Restating the rules in an agent definition stays prohibited (§6) under every coding agent.

### 10.3 Agent definition conversion

| Coding agent | Location | Tools | Model per tier | What holds where `tools` is weaker |
|---|---|---|---|---|
| Claude Code | `.claude/agents/<name>.md`, unchanged | `tools` as written | Passed with the spawn | — |
| Copilot | `.github/agents/<name>.agent.md` | Mapped to `read`, `edit`, `search`, `execute`, `agent`; `[]` for none. Adds `include-custom-instructions: true` | `model` is a definition field: `project-setup` writes one file per role and tier the role uses (`builder-light`, `builder-standard`, `builder-deep`, …), git-ignored, from the local tier table; the orchestrator spawns by name | — |
| OpenCode | `.opencode/agents/<name>.md`, `mode: subagent` | `permissions` list mapped from `tools` (`shell`, `edit`, `subagent` …: allow or deny) | As Copilot | — |
| Codex | `.codex/agents/<name>.toml` (`name`, `description`, `developer_instructions` = the body) | No tool allowlist, and no file-reading tool apart from the shell: `planner` and `reviewer` both keep the shell, and neither can have file edits taken away | `model` in the file, file value wins: per-tier files as Copilot | The §5 after-return check, as for `reviewer` under Claude Code |
| Antigravity | `.agents/agents/<name>/agent.md` | `tools` list, always written out: without it the subagent has no write or command tool. Mapped to `read_file`, `edit_file`, `write_file`, `run_command`, `send_message`; a wrong name can stop the subagent | Only `inherit`, `flash`, `pro` | — |

Per-tier generated files hold a model name, so they are git-ignored like the tier table; the
committed canonical file holds none. Which coding agents really need per-tier files, and
whether a spawn can name a model instead, is a test item; if a spawn can, the files are
dropped.

### 10.4 Isolation per coding agent

The fence holds in AIGenEnv projects only. In any other folder a coding agent works by its own
settings, as on a PC without AIGenEnv, except: Codex cannot
turn its sandbox off for a whole session (a single command the human approves still runs outside
it), and Copilot cannot skip every approval (`--yolo`), because each reads that only from settings
that apply to every folder.

**Where the agents work is the human's choice.** The install script asks it for all five agents, after
telling that Claude Code needs a paid account and what the difference is. An administrator's file (`scope.txt` in AIGenEnv's
programs folder) holds the answer. Running the install script again, with or without
`-Scope` / `--scope projects|everywhere`, changes it; `hosts/scope.py` then brings the user's settings
and every project on the PC in line.

| | Only in AIGenEnv projects (`projects`) | Projects and other folders (`everywhere`) |
|---|---|---|
| Another folder | A hook refuses every command and file tool of all five agents | As before AIGenEnv, with the exceptions above; not protected |
| Copilot, Antigravity in a project | The fence is on for the whole PC. Copilot's panel works in the project's own window (below) | The fence comes with the start command or the project's own window; opened any other way, a hook lets nothing run |
| VS Code's own chat in a project | Off, except in the own window of a Copilot project | The same |

- Copilot and Antigravity read their sandbox settings from the user's own settings, not from the
  project, and their VS Code panels take none from a project either. Copilot's panel does not even read Copilot's
  own settings: VS Code gives it VS Code's `chat.agent.sandbox.*` instead.
- A project has one desktop icon. It opens the coding agent in its own window or in VS Code, as the human chose
  (`--place`, remembered on this PC). Before that `hosts/project_screen.py` shows the last settings: Enter opens the
  project as it was, `1` asks step by step for the coding agent, the AI model, the account and the window, Enter keeping
  each. A step that does not apply is skipped with its reason. Nothing changes before the last Enter. What starts
  `hosts/start.py` itself is asked nothing. The account is the agent's own sign-in (`hosts/account.py`), for the whole PC. When the agent's own
  record of its last answer says that a usage limit was reached (`hosts/limit.py`, not Antigravity), the screen says so.
  The AIGenEnv icon (`hosts/menu.py`) has only what is not about one project: a new project, installing, a new version, trying an app. For VS Code it runs `hosts/window.py`. For these two agents
  that gives VS Code a settings folder of its own (`--user-data-dir`), the start command's environment, and the
  fence in VS Code's words. In that window VS Code's `Local`, Claude and Codex modes are off.
  For the other agents it opens VS Code as usual.
- Which model answers (`--use company|pc|only`, `--pc-model <name>`, remembered on this PC, a company's unless the human
  chooses): OpenCode, Copilot, Codex and Claude Code can use an open model of Ollama's on this PC. `hosts/local_model.py`
  holds the address and the checks. Every change goes one way, for every agent: the window closed, the project's icon,
  `1: 설정 바꾸기`. The choice goes along to another agent; Antigravity has only a company's, and the screen says so.
  - `pc`: the agent is otherwise as usual, and OpenCode's `/models` and Copilot's `/model` may turn to a company's model
    for the session. When Ollama is off, the start asks whether to go back to a company's.
  - `only`: each host also turns off its agent's web tools, usage data, plugin lists and update checks. Full install only:
    without the fence a command reaches any site. The start refuses when Ollama or the model is missing, and when
    OpenCode still lists a company's model, because the human's own OpenCode settings win over a project's in that.
    What stays: the package sites of the fence, a push to GitHub, MCP servers and plugins the human added, and one
    download of a public announcement file by Codex's window.
  - Copilot and Codex take a provider only from the start command, so such a project opens in the agent's window and not
    in VS Code's panels. The agent changes none of this when asked in the chat: it points to the project's icon.
- The hook of the first choice is one program, `hosts/only_projects/only-projects.mjs`: it looks for
  `.aigenenv/project.json` in the folder or above it. Claude Code, Codex and Copilot run it from
  settings only an administrator can change, OpenCode from a PC-wide plugin folder. Antigravity has no such place,
  so there it is in the user's own `~/.gemini/config/hooks.json` and the user could delete it.
- An agent that does not get the hook's answer in time may go on, so the hook is no fence. In a project the fence is.
- VS Code's own chat has a `Local` mode that runs no administrator's hook. It is turned off with
  `chat.disableAIFeatures: true` in the project's `.vscode/settings.json`, which also stops Copilot's code
  suggestions there; the Claude Code and Codex panels stay.

The role split is the same everywhere: the coding agent's own process stays outside the
fence, only its shell commands run inside, and its file tools are limited by permission
settings. The fences differ; the blocking tests they must pass are one set.

| Coding agent | Linux · macOS | Windows |
|---|---|---|
| Claude Code | Own sandbox: `sandbox.enabled`, `failIfUnavailable: true`, `allowUnsandboxedCommands: false`, auto mode disabled, `autoAllowBashIfSandboxed: true`; the allowed domains and `strictAllowlist` go in the user settings (verified on Linux) | No own sandbox: the shell wrapper (§11) at `CLAUDE_CODE_GIT_BASH_PATH`, PowerShell tool off with `CLAUDE_CODE_USE_POWERSHELL_TOOL=0`, both in the start environment and the user settings' `env`: in the project settings they apply only after the folder is trusted, and commands before that would run without the fence; `permissions.allow: ["Bash"]`, auto mode disabled |
| OpenCode | The plugin (below) wraps every shell command with `srt` | The plugin sets the shell to the Windows shell wrapper (§11), and `opencode.json` names the same wrapper in `shell`; without it the model writes PowerShell commands, which are refused |
| Codex | Own sandbox with the permission profile `aigenenv`, which holds the folders and the allowed sites | Own MXC: `windows.sandbox = "mxc"`, which fails instead of running unisolated when MXC cannot start |
| Copilot | Own sandbox, turned on by the start command or for the whole PC (below); the start command passes `--allow-tool=shell`, `--allow-tool=write` and `--deny-tool` for the paths in §10.5 | Own MXC, same start command |
| Antigravity | Own sandbox, off by default, turned on by the start command or for the whole PC, plus the project hook (below) | The same |

**Codex approval policy.** `approval_policy = { granular = { sandbox_approval = false, … } }`:
a command that fails inside the sandbox is never offered for a re-run outside it, so no one
is asked to approve an unisolated run. Other prompt categories stay as Codex sets them.
`approvals_reviewer = "user"`, so no model approves for the human. The managed requirements
file allows two permission profiles, `aigenenv` and `elsewhere`, and makes `aigenenv` the
default. A project's settings select `aigenenv`. `elsewhere` extends Codex's `:workspace`; the
user's own settings select it, so folders that are no AIGenEnv project keep Codex's usual
limits. Codex's own modes are refused, `danger-full-access` (`--yolo`), `:workspace` and
`:read-only` alike: they let shell commands read the user folder, and the VS Code extension
starts in one of them even in a project. The file applies to the whole PC, so the user's
settings also define both profiles; without them Codex does not start in other folders. Codex
ignores the settings of a folder it does not trust, so `set_up_project.py` enters the project as
trusted. A task copy (§7) is not: opened by hand as a project of its own, it gets `elsewhere`,
where commands can read outside the folder but not write there or reach the network. On Windows the
install script makes the folder of the policy the administrators' own, because in `ProgramData`
any account may create one and keeps the right to change it. On Linux, where Codex starts even when its sandbox cannot, the shortcut's start
command checks the sandbox first (§10.8).

**Copilot.** Where other folders are used too, three things together hold the fence:

- The start command gives Copilot its own folder for projects (`COPILOT_HOME`, `~/.aigenenv/copilot`)
  whose settings have `sandbox.enabled`, `failIfUnavailable: true` and `allowBypass: false`, so a stopped
  command stays stopped and nobody is asked. Sign-in and the human's MCP servers are copied there
  the first time. Nothing is written to `~/.copilot`.
- The `preToolUse` hook in that folder (`hosts/copilot/approve-fenced.js`) refuses shell commands
  after the human turns the sandbox off with `/sandbox disable`.
- An administrator's `preToolUse` hook (`hosts/copilot/keep-projects-fenced.json`) refuses every tool
  in a folder under a `.aigenenv/project.json` when the start command was not used.

Where the agents work only in projects, the managed settings force the sandbox on, `~/.copilot` holds
its folders and hosts, and the start command refuses to start when they are missing.

**Antigravity.** Its sandbox is off by default and it starts in auto mode, in which a model
decides which commands run outside the sandbox. No setting removes auto mode from the
terminal on a personal account. Two things together hold the fence:

- The settings: `enableTerminalSandbox: true`, `agentMode: "accept-edits"`,
  `toolPermission: "proceed-in-sandbox"`, `allowNonWorkspaceAccess: false`, and deny rules for
  the paths in §10.5. The repository and its worktrees folder are named as writable, because
  the sandbox lets commands write to no folder that is not named. The start command passes them with `--settings`, together with
  `--sandbox` and `--no-server` (a server left running may hold older settings).
- The project hook, `.agents/hooks.json` and `.agents/fence.mjs`: a `PreToolUse` hook that
  refuses, in every mode, a command that asks to leave the sandbox and a file tool used outside
  the repository and its worktrees folder, and everything when the start command was not used, unless the
  agents work only in projects. When it has no objection it returns no decision, so
  the settings still apply; `allow` would skip them.

Where other folders are used too, nothing is written to the user's own settings. Where the agents work
only in projects, the sandbox settings go there as well, for the VS Code panel and a plain `agy`. Such a
session does not get the start command's environment, so `pyproject.toml` names uv's cache in the project. On Ubuntu the install script
adds an AppArmor rule for `agy`, without which its sandbox does not start.

The hook needs Node and does nothing when Node or its file is missing, so the start command
checks both (§10.8). A project opened without the start command on a PC without Node is
therefore not protected. The hook cannot tell that the sandbox itself is off.
Tests: with auto mode on, a command that asks to leave the sandbox is refused; `uv sync` and a
commit work in a project; a plain `agy` in a project and in another folder does what the human's choice says.

**OpenCode plugin.** `hosts/opencode/fence.js` is copied to `.opencode/plugins/`, which
OpenCode loads at start.

- `ctx.shell.hook("create.before")` rewrites every shell command to run inside the fence:
  through `srt` on Linux and macOS, through the shell wrapper on Windows. If the fence cannot
  start, the command fails; it never runs unwrapped.
- Fail-safe when the plugin is not loaded: the project's `opencode.json` sets the shell
  permission to `ask`. The plugin's `ctx.permission.hook("evaluate")` turns that into `allow`
  only after it has confirmed at start that the fence runs. Without the plugin, every
  command waits for the human, never a silent unwrapped run.
- `external_directory` is denied except for the worktrees folder, and the credential database (`opencode.db`) is outside the
  fence's readable paths.
- Tests: the hook reaches the built-in shell tool; with the plugin removed, a command asks;
  with the fence unavailable, a command fails; the background service obeys the same.

**Approval prompts inside the fence.** Where the fence already decides, the human is not asked.
Claude Code on Windows gets a `PermissionRequest` hook and Copilot a `preToolUse` hook that
approve a shell command running inside the fence; Copilot's also approves file tools in the
worktrees folder. Both stay silent, so the prompt appears, for a command that removes files and
when the fence is not there.

### 10.5 Protection settings

Nothing an agent runs may weaken its own fence. For every coding agent, the file-tool
permissions deny writes, and the fence denies shell writes, to:

- the coding agent's project settings files (`.claude/settings.json`,
  `.claude/settings.local.json`, `.claude/agents/`, `.claude/skills/`, `opencode.json`, `.codex/`,
  `.github/agents/`, `.agents/agents/`, `.agents/hooks.json`, `.agents/fence.mjs`) and
  `.opencode/plugins/`. `.claude/` as a whole is not denied: `srt` on Linux then fails to start;
- AIGenEnv's own rules (`GLOBAL_RULES.md`, the archetype and module rules), `.aigenenv/scripts/`,
  `.aigenenv/institution/`, `SECURE_CODING.md` and `.aigenenv/project.json`: the checks and documents depend on them. The project's own rule and
  `.aigenenv/entry.md` stay open. In the copy of a task they can change; the icon tells of it after the merge (§10.6);
- the shell wrapper and the isolation's own settings;
- `.git/hooks/` and `.git/config` (a hook or a config entry runs code outside the fence on the
  human's next git command).

**Commit author.** A fenced command may be unable to read the human's own git settings
(`srt` on Windows runs as a separate account that cannot open the user folder, so
`~/.gitconfig` is out of reach), and a commit made inside the fence would lack the author or
fail. `project-setup`, run outside the fence, copies `user.name` and `user.email` from the
human's git settings into the repository's `.git/config`, which the
fence keeps read-only and which every task copy gets. It does so under every coding agent and OS, so commits look
the same everywhere, and asks for the two values when the human has none.

Codex on Windows runs commands as the human's own account, so git looks for `~/.gitconfig`,
may not open it, and stops. Its settings point `GIT_CONFIG_GLOBAL` at a small file of ours
that the fence can read. The human's other global git settings do not apply inside the fence.

Claude Code on Windows also keeps the PowerShell tool off: the setting sits in the protected
settings file. Only `project-setup`, run by the human, changes these files, and it shows the
change before making it. A switch or an update that needs them runs as the human's command,
outside the fence.

### 10.6 Non-isolated mode

When the fence cannot be installed or cannot start — no administrator rights or secondary
logon for `srt`, Windows too old for MXC, Home edition where it fails — `project-setup` does not
stop. It says why and what `--not-isolated` means; with that option it writes the settings for
non-isolated mode:

- AIGenEnv adds its rules, skills and agent roles, and nothing that decides what a command may do. Approvals,
  limits and automatic updates are the coding agent's own, as the human has set them: this is developing with that
  agent as before, with the rules and skills added. AIGenEnv does not ask more often, and refuses one thing only;
- that one thing is a change of AIGenEnv's own files: the rules, skills, roles and scripts it put in the project,
  without which the results the README describes do not come out. The human's own skills, roles and files are not
  covered. Claude Code, OpenCode, Copilot and Antigravity run `.aigenenv/scripts/keep_files.py` before each command, by
  a hook or plugin in the project, so however they are started there. It refuses a command whose words name one of
  these files and which may write; reading, committing and running the scripts stay allowed. Their file tools are
  refused by the agent's own settings or the same hook. In Codex the same hook is in `.codex/config.toml` and covers its
  patches too, also with full access, once the human answered yes to Codex's question about the project's hook, asked
  at the first start. Until then the same file adds the rules and scripts to what Codex's usual sandbox already keeps
  read-only (`.agents`, `.codex`), and Codex asks before a change; this part is left out where the human set limits of
  their own in Codex;
- the settings that carry this refusal are kept the same way where only AIGenEnv writes them: `opencode.json` and its
  plugin, `.codex/config.toml`, `.github/hooks/aigenenv.json`, and the record `.aigenenv/project.json`. Claude Code's
  `.claude/settings.local.json` and Antigravity's `.agents/hooks.json` also hold the human's own settings, so a change is
  not refused. The icon notices when AIGenEnv's part is gone from any of them and puts back that part only;
- not covered: a program that builds the path by itself, and a folder the human did not trust, whose hooks no agent runs.
  So with every agent, fenced or not, the icon compares these files, when the project opens and when the agent closes, with
  `.aigenenv/project.json` (`hosts/changed.py`). It lists what changed and asks once for each change: open as it is, which is the
  human's right, or put the files back from the commit of the last set-up;
- the few settings it writes only make the rules, the task copies and the project's caches work: OpenCode's list
  of rule files, Codex's limit on their length, the folder of the task copies, environment variables;
- the project opens with the icon, by typing the agent's name in the project folder, or in VS Code;
- the set-up says it in one line: `격리 없음: 룰과 스킬만 넣고, 승인과 차단은 이 에이전트의 내 설정을 따름`, and which
  agents could be isolated on this PC.

  The list comes from what `project-setup` found: without administrator rights, Codex and
  Copilot can still be isolated by MXC when Windows is new enough.
- When the fence becomes possible, running `project-setup` again offers isolated mode, shows
  the settings it will change, and switches after the human's yes.

### 10.7 Switching coding agents

The human closes the previous coding agent and runs the set-up line with `--agent <name>` in a
terminal. The line is in `.aigenenv/setup-command.local.md`, so any session can show it.
`set_up_project.py` then:

1. Checks that the new coding agent's fence works on this PC; if not, it says what is missing,
   names the coding agents that would work, and changes nothing.
2. Stops if a file it manages has an uncommitted change.
3. Shows one table of what it will change, reminds the human to close the previous coding
   agent, because two of them in one project touch the same files, and asks once.
4. Writes the new files, removes the previous coding agent's, commits with a message naming
   both, and remakes the shortcut.

The human opens the project with the shortcut and says "이어서 하자". The new session continues
from `state.md`'s `## Next` with the resume rules every session already uses (handoff "when
state.md and git disagree", orchestrate Recovery). Those rules compare git with `state.md` and
do not care why the last session ended.

What a switch in the middle of work meets, and what happens:

- **Discover:** an uncommitted `PRD.md` is the human's to keep or drop, as after any session
  that ended without handoff; kept, discover continues from the draft's `## Open questions`.
- **Builder:** the subagent ended with the window. New commits or uncommitted changes in the
  copy go to the human, who decides what is kept; the tier recorded in `state.md` stays,
  and the new coding agent's tier table supplies the model.
- **Reviewer:** a reviewer writes nothing, so the review is redone; a verdict already recorded
  is not recorded twice.
- **Try-it:** continues from the items not yet answered. A leftover `try-<short SHA>` copy is
  removed with the human's yes before a new one is made.

A pair of coding agents is called switchable only after the switch tests pass for it.

### 10.8 Start

The shortcut on the desktop runs `hosts/open_project.py`, which hands over to `hosts/window.py` where the human chose
VS Code (§10.4), and otherwise to `hosts/start.py`: with a fence it checks that it runs, refuses to start when a protection file of the project is not what
AIGenEnv makes (a program outside a fence can change it, and after an update of AIGenEnv the
project is set up again), sets the environment the fence needs, and starts the coding agent
by its `.cmd` or executable on Windows — scripts npm creates (`.ps1`) are blocked by the
execution policy. A coding agent started by hand in the VS Code terminal skips this check;
the settings in §10.4 are what still hold there.

Inside the session, `uv run .aigenenv/scripts/check_fence.py` tries what the fence must refuse
(reading the private records, writing outside the project, changing the protected files,
reaching a site that is not allowed) and what work needs, and prints `OK` or each difference.
It is the same check under every coding agent. Codex ends the whole command when it refuses a
site, so there that part runs as a second command, `check_fence.py --site`.

GitHub's Windows, Ubuntu and macOS machines run the install scripts and this check in Claude
Code, OpenCode, Codex and Copilot after every change (`.github/workflows/pc.yml`,
`tests/pc/`): the real agents with a made-up model that asks for fixed commands, so no login is
needed. What only a person can see stays in `test/installed.md`.

For Antigravity the check also confirms that Node runs.

---

## 11. Windows shell wrapper

A small program, used by Claude Code (as its Git Bash) and by OpenCode (as its shell), that
runs each shell command inside `srt`. Source in `hosts/windows-shell/`; the install script
compiles it with PowerShell `Add-Type` into a PC-wide folder, so no outside build tool is
needed.

| Item | Behaviour |
|---|---|
| Arguments | Accepts the forms Claude Code uses — `-c <cmd>`, `-lc <cmd>`, `-c -l <cmd>` — and OpenCode's; the last argument is the whole command, with newlines, quotes, `>` and `&&` |
| Hand-over | Writes the command to a file in the allowed temporary folder and runs `bash <file>` inside `srt`, because `srt` on Windows runs through `cmd` and re-quotes arguments with special characters. The file is deleted afterwards |
| Output and exit code | Standard output, standard error and the exit code are passed back unchanged |
| Fence fails | If `srt` cannot start, it prints the reason and exits non-zero. It never runs the command without the fence |
| Allowed writes | The project, its worktrees folder, the temporary folder (`CLAUDE_CODE_TMPDIR`), the uv cache (§13), and Claude Code's `shell-snapshots` |
| Denied reads | The coding agent's settings folder except `shell-snapshots` (credentials), the command log folder (§12) |
| Denied writes | §10.5 |
| Environment | Variables whose names contain `TOKEN`, `SECRET`, `PASSWORD`, `KEY` or `CREDENTIAL` are not passed inside. `srt` builds a new environment, so the wrapper passes on the variables a command needs (the `UV_` ones of §13 among them) and puts Git's `bin` first in `PATH`. |
| Processes | The command runs in a Windows Job Object; when it ends or is interrupted (Esc), every process it started ends too |
| Which project | The fence settings are found from the folder the command starts in, going up until one has settings under `~/.aigenenv/projects/`; a task folder belongs to the project beside it. The user settings that name the wrapper apply to every folder. So where no project is found it runs the real Git Bash, unless `AIGENENV_AGENT` is set: that marks a project's session, whose command is refused outside the project's folders |
| Log | One line per command (§12) |
| Interactive programs | Not wrapped: `srt` on Windows attaches no console |

Tests: antivirus, each denied write, PowerShell tool cannot be turned back on, subagents use
the wrapper too, the log, refusal when `srt` cannot start, special characters, multiple lines
and Korean text in a command, background commands, leftover processes after Esc and after a
command ends, secret-named variables not passed.

---

## 12. Logs and install notices

Three records, each with one job:

| Record | Where | Written by | Format |
|---|---|---|---|
| Install log | `~/.aigenenv/install-<YYYY-MM-DD>.log` (Windows `%USERPROFILE%\.aigenenv\`) | The install script, `project-setup`, and a dependency install by an agent | The before-table, the after-table and each command's output, in that order; plain text the human can attach to a GitHub issue |
| Command log | `~/.aigenenv/logs/commands-<YYYY-MM-DD>.jsonl` | The Windows shell wrapper and the OpenCode plugin — the places AIGenEnv runs the fence itself | One JSON object per line: `time`, `agent`, `cwd`, `command`, `exit`, `ms`, `isolated` (true, or false in non-isolated mode). Outside every fence's readable paths, so a command cannot read or rewrite it |
| Step log | `state.md`, git history, `## Acceptance` | The roles in §2 | As they already are |

**Install notice.** The install script, `project-setup` and an agent adding a dependency all
use the same two tables, in the human's language.

Before, one approval for the whole table. A terminal window is too narrow for six columns, so
the install scripts print each row as a short block with the same six facts:

| 무엇을 | 버전 | 왜 | 실행할 명령 | 관리자 권한 | 주의 |
|---|---|---|---|---|---|

After, warnings first in their own block, then:

| 무엇을 | 결과(설치함 · 이미 있음 · 실패) | 실패하면 볼 매뉴얼 |
|---|---|---|

Even when the human approved everything at once, the after-table shows everything that was
installed. Both tables go into the install log.

---

## 13. Commands in skills, rules and definitions

A command written in a skill, a rule, an agent definition or a line the human is told to
type takes one of two forms, so that Git Bash and PowerShell run it the same way:

1. One call of `git`, `gh`, `uv`, `uvx`, `pnpm` or `node` with its arguments, with no `|`,
   `&&`, `||`, `>`, `2>/dev/null`, `$( )` or environment-variable syntax. An argument that
   the two shells read differently (`^{}`, `$`) is quoted with single quotes.
2. `uv run .aigenenv/scripts/<name>.py <arguments>`.

Anything that chains commands — a check, a preparation — is a script. A `run:` line inside
GitHub Actions is outside this rule: it runs on GitHub's Ubuntu. A model translating bash
into PowerShell is not relied on: a check translated wrongly can pass when it should fail.

| Item | Decision |
|---|---|
| Location | `scripts/<name>.py` in this repository; `.aigenenv/scripts/<name>.py` in a project, the same path under every coding agent and OS (skill folders differ per coding agent) |
| Copy | `project-setup` copies them with the skills and records the source commit in `.aigenenv/project.json`; an update shows the diff and waits for approval |
| Name | Lowercase words joined by `_`, verb first (`check_scope.py`), so a test can import it |
| Code | Standard library only, no network of its own, Python as `uv` provides it |
| Output | `OK`, or one `DIFF: <what differs>` line for each difference, or `ERROR: <why it could not check>`, and the exit code: 0 for OK, 1 for a difference, 2 for an error |
| For the human | A script a person runs in their own terminal (`try_app.py run`, `back_up.py`, `run_with_secret.py`) asks for a secret without showing it, and never takes one as an argument |
| Tests | Each script has tests run by GitHub Actions on Windows, Ubuntu and macOS in this repository |

**Python and the uv cache under the fence** (default until the test that checks it):

- Python is installed outside the fence, PC-wide, by the install script
  (`UV_PYTHON_INSTALL_DIR` set to a folder under the PC-wide install location), and a command
  inside the fence never downloads one (`UV_PYTHON_DOWNLOADS=never`).
- The uv cache is `.aigenenv/cache/uv` in the repository (`UV_CACHE_DIR`, git-ignored), a path
  every fence already lets commands write; task copies point at the main checkout's.
- Both variables are set in the coding agent's settings `env` or the start command. If the
  test shows that a fenced `uv run` still cannot work this way, this section changes before
  9-1 ships.
