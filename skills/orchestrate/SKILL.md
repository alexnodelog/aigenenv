---
name: orchestrate
description: Run Standard work from Plan through the acceptance review in the main session — spawn the planner, builders and reviewers, check every return against git, and keep state.md. Use when state.md's Next says to start or continue orchestrate; when PRD.md is approved and PLAN.md is missing or not approved; when a task in state.md is planned, spawned, built, reviewing, approved, merged, blocked, struck out, unverified or integration failed; when every PLAN.md task is done and state.md's Acceptance is pending, reviewing, changes required or unverified; when try-it recorded odd items that no task covers yet; or when the human says they merged a task branch. Not for Small tasks, and never inside a subagent.
---

# orchestrate

The orchestrator is the main session. It is the only role that spawns, the only writer of
`state.md` and `known-issues.md` while it runs, and it edits nothing else: no code, tests,
`PRD.md` or `PLAN.md`, and it never merges. It reads `PRD.md`, `PLAN.md`, `state.md`,
`.aigenenv/model-tiers.local.md` and the subagents' return messages; it does not read code.
The one exception: answers a module rule wants before the plan (`rag-setup` §11, `docgen-setup` §1) go into `DECISIONS.md`, committed alone.
`state.md` is written with skill `handoff`, at every transition, and committed before the
step it records is taken.

Each command is one line that runs the same in Git Bash and in PowerShell. The checkout stays
on the target branch — the branch tasks merge into — for the whole session.

Every builder and reviewer works in a **copy**: a whole repository of its own in
`../<repo>.worktrees/`, so a commit there writes nothing in the main checkout. Copies are made,
listed, brought back and removed only with `.aigenenv/scripts/copy_repo.py`, run from the main
checkout, never with `git clone`, `git worktree` or a delete command. It prints `OK`,
`DIFF: <what differs>` or `ERROR: <why>`. A `DIFF` about git settings or hooks means something
in the copy could start a program when git runs there: run no git command in that copy, and
take it to the human. "Clean" means `git status --porcelain` is empty.

Each subagent's return schema is the Return section of its definition file, which depends on
`agent` in `.aigenenv/project.json`:

| `agent` | Definition file | Model of a spawn |
|---|---|---|
| `claude` | `.claude/agents/<name>.md` | passed with the spawn |
| `antigravity` | `.agents/agents/<name>/agent.md` | always the session's |
| `opencode` | `.opencode/agents/<name>.md` | in a definition of its own, `<name>-<tier>` |
| `codex` | `.codex/agents/<name>.toml` | the same |
| `copilot` | `.github/agents/<name>.agent.md` | the same |

An agent is "still running" when it was spawned in this session and its return message has
not arrived.

## 1. Start of a session

1. Run skill `handoff` §7. Any difference between `state.md` and git goes to the human
   before anything else.
2. If `## Plan` records a `Target`, the checkout is on it (`git rev-parse --abbrev-ref HEAD`).
   Otherwise stop and ask.
3. Read the check commands from `## Checks` of `.aigenenv/entry.md`. If it lists none and no task is `done`, go on: the first task sets up the tools
   of the archetype rule's §1 and writes the commands down. If it lists none later, stop and ask. Confirm
   the definition files of `planner`, `builder` and `reviewer` exist, each with a Return
   section; if not, stop: nothing can be spawned. Confirm that `rules` in
   `.aigenenv/project.json` names an archetype rule or the project's own
   `rules/<project>.md`, and that `uv run .aigenenv/scripts/build_entry.py --check` prints
   `OK`. No such rule → stop: `project-setup` comes first. `DIFF` → run it without
   `--check` and commit what it wrote: subagents receive the rules only through those files.
4. `PRD.md` has an approval line, and `git diff --quiet <SHA> -- PRD.md` exits 0. Otherwise
   stop: discover comes first.
5. Continue from `state.md`: no `PLAN.md` or plan `drafting` → §2; plan `blocked` → §11;
   `awaiting approval` → §2 step 7; `approved` → confirm `git diff --quiet <SHA> -- PLAN.md`,
   then §11 for every task not `planned` or `done`, then:
   - `## Acceptance` `pending` with `Items` marked `fix task` or `PRD` that no `fix:` entry
     under its `Human` covers → §2, amending, with those items as the reason. If any is
     marked `PRD` and `PRD.md` is unchanged since the round
     (`git diff --quiet <Try-it SHA> HEAD -- PRD.md` exits 0), stop: `PRD.md` is revised
     in a discover session first;
   - `trying` or `review approved` → tell the human the next step is `try-it` in a new
     session, and stop;
   - `reviewing` → §11;
   - `changes required`, or `unverified`, with no decision of the human's recorded after
     the verdict → put §9 step 7's choice for that verdict to the human (§12);
   - otherwise §3.

## 2. Plan

1. Record plan `drafting` and `Target` = the current branch; commit.
2. `git status --porcelain` must be empty. Otherwise stop and ask: the planner works in this
   checkout.
3. Snapshot and model (§4), then spawn the `planner`. Prompt: nothing for a first plan;
   when amending, the task ids and the reason, and for each amended task that already has a
   branch, the files it has changed (`git diff --name-only <Base> task/<id>`) — the amended
   task keeps each in its file scope, or lists one this task created under files to delete;
   for acceptance fixes, each item as recorded under `## Acceptance` — requirement id, what
   the human or the reviewer saw — and that each new task names that requirement; after
   `BLOCKED`, the human's recorded answer.
4. Check the return (§4).
5. `BLOCKED` → plan `blocked`, `Needs` = its items, commit, and put them to the human (§12).
   - An item starting `PRD:` belongs in `PRD.md`: tell the human to answer it in a discover
     session, and stop this session.
   - Otherwise record the answer under the plan, set `drafting`, and go to step 3.
6. `DONE` → `PLAN.md` has at least one task; every task id matches `^[a-z0-9][a-z0-9-]*$`
   and appears once; every task states `effort` as `light`, `standard` or `deep`; every path
   under file scope and files to delete is relative to the repository root, with no `..`
   component. If not, do not commit `PLAN.md`; respawn the planner with that as the reason.
   Then commit `PLAN.md` alone (`git add PLAN.md`,
   `git commit -m "docs(plan): <what this version plans>"`), set `awaiting approval`,
   commit `state.md`, and ask the human to approve `PLAN.md` at that short SHA. Point them
   to what they approve: tasks and order, file scopes, files to delete, review modes,
   efforts, `parallel with` pairs, live checks.
7. An unconditional yes → record it (handoff §5), plan `approved`, commit. On the first
   approval every task becomes `planned`, and `## Acceptance` is written with
   `Status: pending` and `Base` = `git rev-parse HEAD` before that commit. On an amended plan
   only new and amended tasks become `planned`; every other task keeps its state; if the
   amendment adds a task, `## Acceptance` becomes `pending` (handoff §3 folds a finished
   round first), and the new tasks made for acceptance items are recorded under its `Human`
   as `fix: <ids> for <requirement ids>`. A conditional or partial yes ("except task 4",
   "but keep that file") is a request for changes: `drafting`, and step 3 with it as the
   reason.

An approved plan that needs amending goes back to step 1 with the task ids. An amended task
that already has a branch keeps it: once `planned` again it continues there through
§3 Respawn, not as a new task.

## 3. Build

No new task starts while any task is `merged` with its check not yet passed, `unverified`
after its merge, or `integration failed` — except the fix tasks recorded for that
integration failure (§8). Otherwise take the next `planned` task whose `blocked by` tasks are all
`done` and whose live checks the human has reported as passed (recorded under the task they check). If every `PLAN.md` task is `done`, go to §9. If it and another such task name each
other under `parallel with`, confirm from
`PLAN.md` that neither blocks the other, directly or through other tasks, and that their file
scopes share no path (a directory covers every path under it). If so, start both — each
through this section — before waiting on either; if not, run them one at a time and tell the
human. Nothing else allows two at once.

Never spawn an agent for a task while another agent for that task may still be running. A
spawn that errors or returns nothing usable has an unknown outcome: go to §11, not to a
second spawn.

**New task** (`planned`):

1. Ask the human about this task's live checks, one decision per check. Record the ones
   approved for this run. A `human-run` check is never approved for an agent.
2. Record `spawned`, branch `task/<id>`, copy `../<repo>.worktrees/<id>`,
   `Base` = `git rev-parse HEAD`, `Effort` from `PLAN.md`. Commit `state.md`.
3. `git rev-parse --verify --quiet refs/heads/task/<id>` must fail and the path must not
   exist. If `state.md` records that branch for this task — an amended task — use Respawn
   below instead; any other existing branch or path → §11. Then
   `uv run .aigenenv/scripts/copy_repo.py make <id> --at <Base> --task`. It starts the branch
   `task/<id>` at `Base` in the copy and here, and prints the copy's absolute path. Anything
   but `OK` → §11.
4. Spawn the builder (below).

**Respawn** (`changes required`; `blocked` / `struck out` with the human's answer recorded;
an amended task that has a branch):

1. `uv run .aigenenv/scripts/copy_repo.py list` shows the copy on branch `task/<id>`, at the
   recorded `Last commit` (or `Base` if none), `clean`. Anything else → §11.
2. Ask about live checks again for the new run, as above.
3. Record `spawned`, commit. Spawn the builder (below).

**Spawning the builder.** Snapshot and model (§4), then spawn the `builder`. Prompt:

- always: the task text from `PLAN.md`, its requirement from `PRD.md` quoted as written,
  the file scope, the absolute path of the copy, the check commands, `Base`;
- rework: the HEAD of `task/<id>` and the reviewer's findings from `state.md`;
- any respawn: the recorded `Baseline`;
- after `BLOCKED` or `STRUCK_OUT`: every `Human` entry and every attempt;
- an amended task: the HEAD of `task/<id>`, and that the commits after `Base` were made for
  the earlier version of this task — keep what the amended task needs, change what it does
  not;
- the live checks approved for this run.

Never the previous builder's message or a summary of earlier sessions.

## 4. Snapshot, model and return check

**Before every spawn**, note HEAD and `git status --porcelain` of the main checkout, and what
`uv run .aigenenv/scripts/copy_repo.py list` prints for the copies. The snapshot lives only
in this session, for the return check. If the session ends before the return, §11 applies.

**Then choose the model:**

1. The tier: planner `deep`. Builder: the task's `Effort` in `state.md` — taken from
   `PLAN.md`, or from a `Human` entry `effort: <tier>` recorded in answer to `STRUCK_OUT`.
   Reviewer: `deep` in `adversarial` mode, `standard` in `check` mode, which includes merge
   checks and the acceptance review.
2. Read `.aigenenv/model-tiers.local.md` if it exists, and take its line `<tier>: <value>`.
   No file, or no line for the tier → spawn `<name>` and pass no model: the subagent runs on
   the session's model. Otherwise, by the table above:
   - `claude`: pass the value as the spawn's model, only when it is one lowercase word
     (`^[a-z]+$`), an alias. A full model id, or anything else, is not passed; tell the
     human that line is malformed.
   - `opencode`, `codex`, `copilot`: spawn `<name>-<tier>` instead of `<name>`; its file holds
     the model. If that file does not exist, spawn `<name>`, and tell the human that the
     set-up command in `.aigenenv/setup-command.local.md` has to run again.
   - `antigravity`: as with no line.
3. Record it with the spawn: `Model: <role> <tier> → <value | session>` on the task, or under
   `## Acceptance`.

Never raise a tier because a spawn, a check or a review failed. A builder's tier changes only
when the human, answering a `STRUCK_OUT`, says so — recorded under `Human` as
`effort: <tier>` and copied to `Effort` — or by a plan amendment.

**After every return**, before recording anything:

1. The message has every field its schema requires and nothing else.
2. Role checks:

   | Role | Must hold |
   |---|---|
   | planner | `git status --porcelain` in the main checkout lists `PLAN.md` and nothing else — staged, unstaged and untracked alike |
   | builder | First, whatever the status, `uv run .aigenenv/scripts/copy_repo.py bring <id> --base <Base>` prints `OK <SHA>`: the copy is on `task/<id>`, its history still holds `Base` and every commit brought before, and `task/<id>` here is now that SHA. `COMMIT` equals that SHA — `none` is accepted only with `BLOCKED`, and then the branch must still be at the recorded `Last commit` (or `Base`); `BASE` equals the recorded `Base`; on a respawn `BASELINE` equals the recorded one; on `DONE`, `list` shows the copy `clean` |
   | reviewer | `TASK` is the task id, or `acceptance` for the acceptance review; both `COMMIT` SHAs equal the head it was given; `TREE: clean`; `list` shows the review copy at that head, `clean`; an `approved` lists no critical or high finding unless it is marked `pre-existing` |

3. Every other copy, and the main checkout, matches its snapshot — except the copies of
   agents still running in a parallel pair, which are not compared, and
   `PLAN.md` for the planner.

Any failure: reviewer → `unverified`; planner or builder → `BLOCKED`. Record what failed and
take it to the human. Never fill in a missing field or fix the tree.

## 5. Builder return

- `DONE` → record `Last commit`, `Baseline` (first builder only), checks, `NOT REACHED`;
  task `built`; commit. Then §6.
- `BLOCKED` → task `blocked`, record `NEEDS`, commit, take it to the human. If the answer
  changes the task's requirement, file scope, files to delete, seams under test, done condition or
  `blocked by`, the plan is amended (§2) and the task is `planned` again when that is
  approved. If it only changes how the task is done, record it under `Human` and respawn
  (§3).
  When the builder needs test data that `check_repo.py` takes for real, ask the human whether
  the data is synthetic, naming the file and the kind of data. Yes → record
  `allowed data: <path> — <reason>` under `Human` and respawn; this needs no plan amendment.
  No, or not sure → the file is not committed, and the builder makes other data.
- `STRUCK_OUT` → task `struck out`, record every attempt and `NEEDS`, commit, take them to
  the human. One of the options put to them may be a higher effort for the next builder;
  it is theirs to choose. Respawn (§3) only with their direction recorded.
- `NOTES` → put each item to the human (§12) with what it affects and a suggestion: a
  Notify-tier change (`GLOBAL_RULES.md` §4) is reported; an unrelated problem or a known-issues proposal becomes a
  new task (plan amendment), a line in `known-issues.md`, or nothing. Record the decision.

The copy of a blocked or struck-out task is kept. Uncommitted changes in it are the
human's to commit or discard. If the human commits there and says to keep the commit, bring it
(§4) and record it as `Last commit` with a `Human` entry; the next builder starts from it.

## 6. Review

The range under review is base `Base`, head `Last commit`, in the mode from `PLAN.md`. For a
merge check (§8 step 4) it is base `<merge>^1`, head `<merge>`, in `check` mode, and the
task stays `merged` until the verdict.

1. Except for a merge check, record task `reviewing`, commit.
2. If `../<repo>.worktrees/review-<id>-<short SHA of head>` is left from an earlier review:
   `uv run .aigenenv/scripts/copy_repo.py remove <its name>`; anything but `OK` → stop, the
   human clears it. Then `uv run .aigenenv/scripts/copy_repo.py make <its name> --at <head>`.
3. Snapshot and model (§4), then spawn the `reviewer`. Prompt: the task text, base and head,
   the mode, the check commands, the review copy's absolute path, every `allowed data:` entry
   under this task's `Human`, the live checks approved for this run. Never the builder's message.
4. Check the return (§4). Remove the review copy with
   `uv run .aigenenv/scripts/copy_repo.py remove <its name>`. It refuses a copy that is not clean;
   never delete one another way.

## 7. Verdict

Record the verdict with its commit and mode, `NOT REACHED`, and every finding; commit.

- `changes required` → task `changes required`; respawn (§3) as rework.
- `unverified` → put the reason to the human: review again (§6; a merge check again when
  `Merged` is recorded) or treat as `blocked` (§5).
- `approved` → for each finding — medium, low, or `pre-existing` of any severity — the
  human decides: a new task (plan amendment) or a line in `known-issues.md`. Record each
  decision. Then §8.

`known-issues.md` lines: `- YYYY-MM-DD <issue> — <why deferred> (task <id>, <severity>)`.

## 8. Merge

**Before handing over the merge:**

1. The checkout is on `Target`, and `git rev-parse -q --verify MERGE_HEAD` fails (no merge
   in progress).
2. `git rev-parse task/<id>` equals the approved commit. If the branch has moved, stop:
   report the commits after the approved one. The verdict covers only that commit; the
   human decides.
3. Give the human the command. The first `-m` is theirs to word; `--no-ff` and the
   `Reviewed:` line are required:

   ```
   git merge --no-ff task/<id> -m "merge: task <id> <title>" -m "Reviewed: approved @ <approved commit> (<mode>)"
   ```

**If the merge stops on a conflict** — the human says so, or `MERGE_HEAD` exists: touch
nothing. The task stays `approved`. The human either resolves and commits the merge (the
merge check then finds the hand edits and §8 step 4 reviews them), or runs
`git merge --abort`. Continue when they say which.

**When they say it is merged:**

1. The checkout is on `Target`. Find the merge: the lines of
   `git rev-list --first-parent --merges --parents <Base>..HEAD` (merge, first parent,
   second parent) whose second parent is the approved commit. Later commits on `Target` do
   not hide it. Exactly one → that is `<merge>`. None or more than one → stop: the merge
   check cannot run, and the human decides.
2. Record task `merged`, `Merged: <merge>`, commit.
3. Merge check, with `state.md` and `known-issues.md` excluded. First
   `git merge-base --is-ancestor <Base> <merge>^1` must succeed; if it does not, the target
   branch was rewritten — the verdict cannot stand on its own, so go to step 4's re-review.
   - Condition 1: `git log --format= --name-only <Base>..<merge>^1` lists no path other
     than those two.
   - Condition 2: `git diff --quiet <approved> <merge> -- . ':(exclude)state.md' ':(exclude)known-issues.md'`
     exits 0.

   For the second task of a parallel pair, condition 1 fails because the first task is
   already on `Target`. That is expected: the check-mode review below is the pair's
   integration review.
4. Both hold → `check: verdict stands`, task `done`. Either fails → record which, and spawn
   a `check`-mode reviewer on the merge commit (§6, base `<merge>^1`, head `<merge>`). Its
   verdict: `approved` → `done`; `unverified` → task `unverified`; `changes required` →
   `integration failed`. The human adds one or more fix tasks by plan amendment (§2); record
   their ids under this task's `Human` as `fix: <ids>`, each a task in the approved
   `PLAN.md`. Only they may start (§3). When every
   recorded fix task is `done`, this task is `done`.
5. On `done`: `uv run .aigenenv/scripts/copy_repo.py remove <id>`. It refuses when the copy
   has uncommitted changes, or commits that this repository does not have; then the human
   decides. Branches are never deleted by an agent. Fold the task with skill `handoff`.

## 9. Acceptance review

Each task review covered one task. This review covers the whole of `PRD.md` at once, before
the human tries the product (skill `try-it`) and before any release.

1. The plan is `approved`, every `PLAN.md` task is `done`, and `## Acceptance` is `pending`,
   or `unverified` with the human's "review again" recorded. Otherwise do not start.
2. Ask the human about the live checks for this run, as in §3.
3. Head = `git rev-parse HEAD`, taken before the next commit. Record `## Acceptance`
   `reviewing` with that head; commit. The commit adds only `state.md`, so head still
   holds every line of code under review.
4. Copy `../<repo>.worktrees/review-acceptance-<short SHA of head>`, created and cleared
   as in §6 step 2.
5. Snapshot and model (§4), then spawn the `reviewer`. Prompt: that this is an acceptance
   review; in place of a task text, the whole `## Requirements` section of `PRD.md` quoted
   as written; base = `## Acceptance` `Base`, head; mode `check`; the check commands; the
   review copy's absolute path; the live checks approved for this run. Never a builder's
   message or anything from `state.md`.
6. Check the return (§4). Remove the review copy as in §6 step 4.
7. Record the verdict, `NOT REACHED` and every finding under `## Acceptance`; commit.
   - `approved` → `review approved`. For each finding, the human decides: a new task (plan
     amendment, §2) or a line in `known-issues.md`. If none becomes a task, set `## Next`
     to `Run try-it in a new session` and go to §10.
   - `changes required` → `changes required`. Put the findings to the human (§12); the fix
     tasks are added by plan amendment (§2), each naming the requirement its finding
     concerns. When that amendment is approved, `## Acceptance` is `pending` again (§2
     step 7), and this review runs again in full once every task is `done`.
   - `unverified` → `unverified`. Put the reason to the human: review again (step 1), or
     fix tasks as for `changes required`.

## 10. Ending the session

One session takes one task — or one parallel pair — to `done`, or runs one acceptance
review. When a task reaches `done` and every other task started in this session is `done`,
`integration failed` (its fix tasks start in a later session), or `blocked`, `struck out` or
`unverified` with the human's decision not yet recorded — or when the acceptance verdict and
the human's decisions on it are recorded — set `## Next` to the next action, commit, and
tell the human to end this session and start a new one with `orchestrate`, or with `try-it`
when `## Next` says so. Never end it while a subagent is still running.

## 11. Recovery

Recovery goes by what git shows, never by what `state.md` says should have happened. Before
redoing a spawn, establish that no agent for that task is still running — the session that
spawned it has ended, or the human confirms it. An operation whose outcome is unknown is
never simply repeated.

| Recorded state | Check | Allowed next step |
|---|---|---|
| `spawned`, no branch or copy | `task/<id>` and the path are both absent | New task, §3 step 3 |
| `spawned` | `list` shows the copy on `task/<id>`, at `Last commit` (or `Base`), clean | Respawn with the same prompt |
| `spawned` | The copy is past `Last commit` (or `Base`) | Commits the record does not have: report them as below. Bring them (§4) only if the human keeps them |
| `built` | Branch HEAD equals `Last commit` | §6 |
| `reviewing` | Branch HEAD equals `Last commit`; a leftover review copy is clean | Remove it if clean, then §6 again — a reviewer writes nothing, so a review can be redone |
| `approved` | §8 "When they say it is merged" step 1 finds exactly one merge | The merge happened: continue there |
| `approved` | `MERGE_HEAD` exists | §8 conflict |
| `approved` | Neither | Hand over the merge again (§8) |
| `merged` | — | Run the merge check again; it only reads |
| plan `blocked` | The human's answer to `Needs` is recorded after the block | §2 step 3 (or discover, for a `PRD:` item) |
| plan `blocked` | No answer recorded | Put `Needs` to the human (§12) |
| `changes required` | As for Respawn (§3) | Respawn as rework |
| `blocked`, `struck out` | The human's answer is recorded after the stop | §5 for that answer: respawn, or plan amendment |
| `blocked`, `struck out` | No answer recorded | Put `NEEDS` or the attempts to the human (§12) |
| `unverified` | — | Ask the human: review again (§6) or treat as `blocked` |
| `integration failed` | The fix tasks recorded under `Human` | Continue them; if none is recorded, ask the human to add one |
| Acceptance `reviewing` | A leftover acceptance review copy is clean | Remove it if clean, then §9 from step 2 |
| Acceptance `changes required` or `unverified` | No decision of the human's recorded after the verdict | Put §9 step 7's choice to the human (§12) |
| Acceptance `review approved` or `trying` | — | Tell the human to run `try-it` in a new session |

Anything else — new commits, uncommitted changes, a branch or path `state.md` does not
record — is reported exactly as found, and the human decides what is kept. Never reset,
discard, stash, force-remove or delete to make recovery possible. A live check is never
repeated without the human's approval for the new run.

## 12. Putting a decision to the human

Each decision is one question, in the human's language:

```
<what is undecided, in one line> — <why it needs them>
A. <option> — <what happens next>
B. <option> — <what happens next>
Suggested: <A or B>, because <reason>   (only when it rests on something stated)
```

Name the task id and, where it helps, the file or finding. Do not paste return messages
or logs; quote only the line that matters. Record the answer under `Human` with the date
before acting on it.
