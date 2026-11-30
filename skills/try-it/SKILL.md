---
name: try-it
description: Let the human try the product before a version is proposed — run the app from a copy of the reviewed commit, turn each PRD.md Acceptance example into a plain-language check, and record what the human finds in state.md. Use when state.md's Next says to run or continue try-it; when state.md's Acceptance is review approved or trying; or when the human asks to try, use or check the app after the acceptance review and before a release. Not inside an orchestrator session, never in a subagent, and not for Small tasks.
---

# try-it

The machine checks have passed; this session asks the one thing they cannot: is the
product what the human wanted? It runs in a session of its own with the human, because it
is a conversation. Only the human says whether something works. This session runs the app,
asks, and records; it fixes nothing.

What it shows is the source at the reviewed commit, run in WSL2 with test configuration —
not the installer a release builds, and not the app on native Windows. The release
workflow's own checks cover the built files; every record and message here says which of
the two was tried.

Commands are for bash; on Windows they run in WSL2. The session is started like every other
(`claude --add-dir ../<repo>.worktrees`), so the copy below sits in a folder it may write.

## 1. What this session touches

- Reads: `PRD.md`, `PLAN.md` (fix tasks' requirements, live checks), `state.md`, the
  `## Run` section of `CLAUDE.md`, and git.
- Writes: `state.md` through skill `handoff` — `## Acceptance` and `## Next` only — and
  `known-issues.md` for items the human defers. One copy of the code at
  `../<repo>.worktrees/try-<short SHA>/`, removed at the end with the human's approval.
- Never edits code, tests, `PRD.md` or `PLAN.md`, never commits anything but `state.md` and
  `known-issues.md`, and never copies `.env` or any secret into the copy.

## 2. Start

1. Run skill `handoff` §7.
2. The checkout is on the `Target` recorded in `## Plan`, and `git status --porcelain` is
   empty. Otherwise stop and ask: uncommitted changes are the human's.
3. `## Acceptance` is `review approved`, or `trying` (a round left unfinished: continue it,
   and first check §4 step 7 for a leftover app). Otherwise stop: `orchestrate` comes first.
4. R = the `Review` SHA. `git diff --quiet R HEAD -- . ':(exclude)state.md' ':(exclude)known-issues.md'`
   exits 0. Otherwise stop: code changed after the review, and `orchestrate` reviews again.
5. Read `## Run` in `CLAUDE.md`: `Setup` (commands that install from the lockfiles), `Start`
   (the command that starts the app), `Open` (a local URL, or "a window opens"). If any is
   missing, stop and ask: the human adds it with `project-setup`. If `Start` needs a value
   that exists only in `.env`, stop and ask.
6. Record `trying` and `Try-it: R`; commit (handoff §6).

## 3. The checklist

Which items:

- **First round** (no `Items` yet): every `Acceptance` example, and every case under
  `Limits and errors`, of every requirement in `PRD.md` `## Requirements`.
- **Later round** (the previous round did not pass): the items left `odd`, `not tried` or
  `pending`, plus every item of each requirement a fix task traces to — the `fix:` entries
  under `## Acceptance` `Human`, and each task's requirement in `PLAN.md`. Items that were
  `works` and whose requirement no fix touched are not asked again.

An item that can only be tried through a service listed in `PLAN.md`'s live checks is
recorded at once as `not tried — needs <service>`: the copy runs inside the sandbox with
test configuration, which reaches no live service. §5 asks the human what to do with it.

Each item becomes one check, in the language the human uses in this session, with no code
or technical terms:

```
[R2] <what to do, step by step, with the example's concrete values>
You should see: <the result the example states>
```

## 4. Run the app

1. P = `realpath -m -- ../<repo>.worktrees/try-<short R>`. Go on only if P lies under the
   worktrees folder's `realpath`, its name starts with `try-`, and it is not a symbolic
   link. If P exists, it is a copy left by an earlier try-it: say what is in it and ask the
   human before removing it (`rm -rf -- "$P"`).
2. `mkdir -p "$P/.home"`, then `git archive -o "$P.tar" R && tar -x -f "$P.tar" -C "$P" && rm -- "$P.tar"`.
   Two steps, so a failed `git archive` cannot leave a partial copy that looks complete.
3. Every command below runs with the app's home moved into the copy, so nothing it writes
   lands in the human's real folders and nothing from an earlier round is read:
   `HOME="$P/.home" XDG_CONFIG_HOME="$P/.home/.config" XDG_DATA_HOME="$P/.home/.local/share" XDG_STATE_HOME="$P/.home/.local/state" XDG_CACHE_HOME="$P/.home/.cache"`.
4. In P, run each `Setup` command. Then start the app in its own process group, in the
   background, and keep its group id: `setsid <Start> > "$P/.try-it.log" 2>&1 & echo $! > "$P/.try-it.pid"`.
5. Confirm it started: the process group is alive, and for a URL `curl -sf <URL>` answers.
   A window cannot be checked from here: ask the human whether it appeared.
6. If `Setup` or `Start` fails, or the app does not appear, quote the one line of the log
   that matters and ask (§5 format), suggesting the option the log points to:
   - A. The run instructions are wrong (`## Run` in `CLAUDE.md`) — the human fixes them
     with `project-setup`, then try-it starts again.
   - B. This computer is missing something — the human fixes it, then try-it starts again
     from step 4.
   - C. The app itself fails to start — record the first item of the round as
     `odd: the app does not start (<that line>) → fix task`, every other item as `pending`,
     and go to §6.
7. On resuming, if `$P/.try-it.pid` exists and that group is still alive, it is this
   round's app: keep it. If the port in `Open` is taken by anything else, stop and tell the
   human.
8. Tell the human where to open it (`Open`), and to type only made-up data: the copy is
   deleted at the end.

## 5. Ask

Put the checks of one requirement to the human, one at a time, and wait for each answer:
works / odd / could not try. Record each in the human's words under `Items`. After the
last check of that requirement, commit (handoff §6), so a session that ends keeps every
answer given so far.

While asking, read `$P/.try-it.log`. If an error appears there, tell the human what it
says, as a fact, without judging the item for them.

**Odd** — ask once more:

```
[R3] <what the human saw, in their words>
PRD.md says: <the requirement's sentence, quoted>
A. The app does not do what PRD.md says — a fix task
B. PRD.md says this, but it is not what I want — PRD.md is revised first (discover)
C. Next version — release as it is, recorded in known-issues.md
```

Add `Suggested: A` only when the human's words contradict the quoted sentence; never
suggest C. Record `fix task`, `PRD` or `next version`.

**Could not try** — ask: A. next version, recorded in `known-issues.md`; B. leave it open —
the round cannot pass until it is tried. Record `next version` or `pending`.

Only the human's choice defers an item. An unclear reply is asked once more.

## 6. Finish

1. Stop the app: `kill -- -$(cat "$P/.try-it.pid")`, and confirm the group is gone. Tell
   the human the copy and everything they typed into it will be deleted, and remove P as
   in §4 step 1 once they agree. If they say no, leave it and record its path under
   `Uncommitted`.
2. Every item `works` or `next version` → `## Acceptance` `passed`. Record under its
   `Human`: `tried: source in WSL2 at <short R>; installer and native Windows not tried`.
   Add one `known-issues.md` line per deferred item:
   `- YYYY-MM-DD <requirement id> <what the human saw> — deferred at try-it (acceptance, <short R>)`.
   `## Next`: `A version may be proposed for <short R> or a later commit`.
3. Any item `fix task` or `PRD` → `## Acceptance` `pending`; deferred items are written to
   `known-issues.md` as in step 2. `## Next`:
   - any `PRD` item → `Revise PRD.md with discover: <requirement ids and what the human saw>`;
     the plan is amended afterwards for those and for any `fix task` items;
   - otherwise → `Start orchestrate in a new session: amend the plan for <requirement ids>`.
4. Otherwise — no `fix task` or `PRD` item, but some still `pending` → stay `trying`; `## Next`:
   `Continue try-it: <requirement ids>`.
5. Commit `state.md` and `known-issues.md` (handoff §6), and tell the human the next step as
   `## Next` states it.
