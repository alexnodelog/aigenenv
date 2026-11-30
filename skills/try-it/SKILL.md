---
name: try-it
description: Let the human try the product before a release — run the app from a copy of the reviewed commit, turn each PRD.md Acceptance example into a plain-language check, and record what the human finds in state.md. Use when state.md's Next says to run or continue try-it; when state.md's Acceptance is review approved or trying; or when the human asks to try, use or check the app after the acceptance review and before proposing a version. Not inside an orchestrator session, never in a subagent, and not for Small tasks.
---

# try-it

The machine checks have passed; this session asks the one thing they cannot: is the
product what the human wanted? It runs in a session of its own with the human, because it
is a conversation. Only the human says whether something works. This session runs the app,
asks, and records; it fixes nothing.

Commands are for bash; on Windows they run in WSL2. The session is started like every other
(`claude --add-dir ../<repo>.worktrees`), so the copy below sits in a folder it may write.

## 1. What this session touches

- Reads: `PRD.md`, `PLAN.md` (requirement ids of fix tasks), `state.md`, the `## Run`
  section of `CLAUDE.md`, and git.
- Writes: `state.md` through skill `handoff` — `## Acceptance` and `## Next` only — and
  `known-issues.md` for items the human defers. One copy of the code at
  `../<repo>.worktrees/try-<short SHA>/`, removed at the end.
- Never edits code, tests, `PRD.md` or `PLAN.md`, never commits anything but `state.md` and
  `known-issues.md`, and never copies `.env` or any secret into the copy.

## 2. Start

1. Run skill `handoff` §7.
2. `## Acceptance` is `review approved`, or `trying` (a round left unfinished: continue it).
   Otherwise stop: `orchestrate` comes first.
3. R = the `Review` SHA. `git diff --quiet R HEAD -- . ':(exclude)state.md' ':(exclude)known-issues.md'`
   exits 0. Otherwise stop: code changed after the review, and `orchestrate` reviews again.
4. Read `## Run` in `CLAUDE.md`: `Setup` (commands that install from the lockfiles), `Start`
   (the command that starts the app), `Open` (a local URL, or "a window opens"). If any is
   missing, stop and ask: the human adds it with `project-setup`. Setup uses only the test
   configuration the project documents; if `Start` needs a value that exists only in `.env`,
   stop and ask.
5. Record `trying` and `Try-it: R`; commit (handoff §6).

## 3. The checklist

Which items:

- **First round** (no `Items` yet): every `Acceptance` example, and every case under
  `Limits and errors`, of every requirement in `PRD.md` `## Requirements`.
- **Later round** (the previous round did not pass): the items left `odd`, `not tried` or
  `pending`, plus every item of each requirement a fix task traces to — the `fix:` entries
  under `## Acceptance` `Human`, and each task's requirement in `PLAN.md`. Items that were
  `works` and whose requirement no fix touched are not asked again.

Each item becomes one check, in the human's language, written for someone who has not read
the code:

```
[R2] <what to do, step by step, with the example's concrete values>
You should see: <the result the example states>
```

Nothing about how the code works. Never tell the human what the answer should be beyond the
expected result.

## 4. Run the app

1. P = the absolute path of `../<repo>.worktrees/try-<short R>`. If P exists, it is a copy
   left by an earlier try-it: tell the human, then remove it (`rm -rf -- P`, after confirming
   P is under `../<repo>.worktrees/` and its name starts with `try-`).
2. `mkdir -p P && git archive R | tar -x -C P`. The copy has no `.git` and no ignored
   files: it is the reviewed commit and nothing else, as a user would receive it.
3. In P, run each `Setup` command. Then run `Start` in the background, with its output in
   `P/.try-it.log`.
4. Confirm it started: the process is still running, and for a URL `curl -sf <URL>`
   answers. A window cannot be checked from here: ask the human whether it appeared.
5. If `Setup` or `Start` fails, or the app does not appear, quote the one line of the log
   that matters and ask (§5 format): A. the app is at fault — record the item
   `start → odd: <that line> → fix task`, and go to §6; B. this machine is missing something
   — the human fixes the machine, and try-it starts again from §4.
6. Tell the human where to open it (`Open`), and that the app holds only test data, which
   is deleted at the end.

## 5. Ask, one item at a time

Put each check to the human and wait. The answers are: works / odd / could not try. Record
each answer under `Items` in the human's words, and commit (handoff §6) before the next
item, so a session that ends leaves every answer given so far.

**Odd** — ask once more, in the human's language:

```
[R3] <what the human saw, in their words>
A. The app does not do what PRD.md says — a fix task
B. PRD.md says this, but it is not what I want — PRD.md is revised first (discover)
C. Next version — release as it is, recorded in known-issues.md
```

Add `Suggested: A` only when the human's words contradict the requirement's text; never
suggest C. Record `fix task`, `PRD` or `next version`.

**Could not try** — ask: A. next version, recorded in `known-issues.md`; B. leave it open —
the round cannot pass until it is tried. Record `next version` or `pending`.

Only the human's choice defers an item. An unclear reply is asked once more.

## 6. Finish

1. Stop the app this session started. Tell the human the test data in the copy is about to
   be deleted, then remove P as in §4 step 1.
2. Every item `works` or `next version` → `## Acceptance` `passed`. Add one
   `known-issues.md` line per deferred item:
   `- YYYY-MM-DD <requirement id> <what the human saw> — deferred at try-it (acceptance, <short R>)`.
   `## Next`: `A release may be proposed for <short R>`, or `none` when the project is not
   released.
3. Any item `fix task` or `PRD` → `## Acceptance` `pending`; deferred items are written to
   `known-issues.md` as in step 2. `## Next`:
   - any `PRD` item → `Revise PRD.md with discover: <requirement ids and what the human saw>`;
     the plan is amended afterwards for those and for any `fix task` items;
   - otherwise → `Start orchestrate in a new session: amend the plan for <requirement ids>`.
4. Otherwise — no `fix task` or `PRD` item, but some still `pending` → stay `trying`; `## Next`:
   `Continue try-it: <requirement ids>`.
5. Commit `state.md` and `known-issues.md` (handoff §6), and tell the human the next step as
   `## Next` states it.
