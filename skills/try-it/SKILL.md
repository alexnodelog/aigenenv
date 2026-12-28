---
name: try-it
description: Let the human try the product before a version is proposed — run the app from a copy of the reviewed commit, turn each PRD.md Acceptance example into a plain-language check, and record what the human finds in state.md. Use when state.md's Next says to run or continue try-it; when state.md's Acceptance is review approved or trying; or when the human asks to try, use or check the app after the acceptance review and before a release. Not inside an orchestrator session, never in a subagent, and not for Small tasks.
---

# try-it

Only the human says whether the product is what they wanted. This session runs the app,
asks, and records; it fixes nothing and judges nothing for the human.

What is tried is the source at the reviewed commit, on the human's own computer, with test
configuration. The installer a release builds is not tried here, and every record says so: CI installs it before it is published.

The human starts the app, from the "AIGenEnv" desktop icon. An app the coding agent
starts runs inside the fence: on Linux no browser outside reaches it, and it ends with the
command that started it. So the app runs as the human, outside the fence, as it will after a
release. What stays inside is installing its libraries, which runs other people's code.
`.aigenenv/scripts/try_app.py` does both halves the same way on every system. It gives the app
home folders inside the copy, passes on no variable that looks like a secret, and lets
`uv` and `pnpm` download nothing outside the fence. A `mobile` app is the exception: `Start`
builds it, and Android's build tool downloads and runs its own libraries on the computer.

## 1. What this session touches

- Reads: `PRD.md`, `PLAN.md` (fix tasks' requirements, live checks), `state.md`,
  the `## Run` section of `.aigenenv/entry.md`, and git.
- Writes: `state.md` through skill `handoff` — `## Acceptance` and `## Next` only — and
  `known-issues.md` for items the human defers. One copy of the code at
  `../<repo>.worktrees/try-<12 characters of the SHA>/`, removed at the end with the human's yes.
- Never edits code, tests, `PRD.md` or `PLAN.md`, never commits anything but `state.md` and
  `known-issues.md`, and never copies `.env` or any secret into the copy.

## 2. Start

1. Run skill `handoff` §7.
2. The checkout is on the `Target` recorded in `## Plan`, and `git status --porcelain` is
   empty. Otherwise stop and ask: uncommitted changes are the human's.
3. `## Acceptance` is `review approved`, or `trying` (a round left unfinished: continue it,
   after §4 step 4). Otherwise stop: `orchestrate` comes first.
4. R = the `Review` SHA. `## Run` in `.aigenenv/entry.md` has `Setup` (the commands that install
   from the lockfiles), `Start` (the one command that starts the app) and `Open` (a local URL,
   or "a window opens"). If any is `not decided`, stop and ask: the human adds it with
   `project-setup`. If `Start` needs a value that exists only in `.env`, stop and ask.
5. Record `trying` and `Try-it: R`; commit (handoff §6).

## 3. The checklist

- **First round** (no `Items` yet): every `Acceptance` example, and every case under
  `Limits and errors`, of every requirement in `PRD.md` `## Requirements`.
- **Later round** (the previous round did not pass): the checks whose line is `odd` or
  `not tried` and not decided `next version`, plus every item of each requirement a fix task traces to — the `fix:` entries
  under `## Acceptance` `Human`, and each task's requirement in `PLAN.md`. Items that were
  `works` and whose requirement no fix touched are not asked again.

An item that can only be tried through a service listed in `PLAN.md`'s live checks is
recorded at once as `not tried — needs <service>`: the copy gets no secret, so it reaches no
live service. §5 asks the human what to do with it.

Each item becomes one check, in the language the human uses in this session, with no code
or technical terms:

```
[R2-1] <what to do, step by step, with the example's concrete values>
You should see: <the result the example states>
```

## 4. Run the app

1. `uv run .aigenenv/scripts/try_app.py prepare <R>`. It stops when anything but `state.md` and
   `known-issues.md` changed after R, or when an `.env` file is committed at R; otherwise it
   makes the copy and runs `Setup` in it. The last line is `OK <path of the copy>`.
   - `ERROR: changed since …` → `orchestrate` reviews again; stop.
   - `ERROR: committed, and may hold a secret: …` → tell the human which files: they decide
     what to do before anything runs; stop.
   - `ERROR: already there: …` → a copy left by an earlier try-it. In a round left unfinished,
     keep it and go to step 2. Otherwise say so and ask the human before removing it (§6).
   - Anything else → step 5.
2. Tell the human to open the "AIGenEnv" icon on their desktop and pick `만든 앱 써 보기`: a
   window opens and the app starts. Only when they have no such icon, give them this line
   instead, with the repository's absolute path, and say where to paste it: a new terminal
   window (PowerShell on Windows, Terminal elsewhere), not this chat.

   ```
   uv run "<repository>/.aigenenv/scripts/try_app.py" run <12 characters of R>
   ```

   Then what they will see: the app's messages in that window, and the app itself at `Open`.
   Ctrl+C in that window, or closing it, stops the app. The same way starts it again.
3. Tell them to type only made-up data. What the app keeps in the copy is deleted at the end.
   A desktop app on Windows or macOS may also write to its usual data folder: name that folder
   from the code at R, so that they can empty it before they use the released app.
4. Ask whether the app appeared. On resuming a round, ask whether it is still running; if not,
   the same way starts it.
5. If it did not start, read the end of `<copy>/.try-it/log.txt` and what the human saw, quote
   the one line that matters, and ask (§5 format), suggesting the option the line points to:
   - A. The run instructions are wrong (`## Run` in `.aigenenv/entry.md`) — the human fixes
     them with `project-setup`, then try-it starts again.
   - B. This computer is missing something, or another program holds the port — the human fixes
     it, then starts the app again.
   - C. The app itself fails to start — record the first item of the round as
     `odd: the app does not start (<that line>) → fix task`, every other item as
     `not tried — the app did not start → pending`, and go to §6.

An `agent-plugin` project has no app of its own: after step 1 the human runs the `Start` command
themselves, in the copy, instead of the line in step 2.

## 5. Ask

Show the human all checks of one requirement together, then record each answer separately
under `Items`, one line per check id, with the tokens of the `state.md` template: the
human's "works" → `works`, "odd" → `odd: <their words>`, "could not try" →
`not tried — <their words>`. A check asked again in a later round gets its line rewritten,
not a second one. An answer
that does not say which check it covers is asked again for that check. Commit (handoff §6)
after each requirement, so a session that ends keeps every answer given so far.

While asking, read `<copy>/.try-it/log.txt`. If an error appears there, tell the human what it
says, as a fact, without judging the item for them.

**Odd** — ask once more, per item:

```
[R3-1] <what the human saw, in their words>
PRD.md says: <the requirement's sentence, quoted>
A. The app does not do what PRD.md says — a fix task
B. PRD.md says this, but it is not what I want — PRD.md is revised first (discover)
C. Next version — release as it is, recorded in known-issues.md
```

Add `Suggested: A` only when the human's words contradict the quoted sentence; never
suggest C. Record `fix task`, `PRD` or `next version`.

**Not tried** — ask: A. next version, recorded in `known-issues.md`; B. leave it open —
the round cannot pass until it is tried. Record `next version` or `pending`.

Only the human's choice defers an item. An unclear reply is asked once more.

## 6. Finish

Steps 1 and 2 are also how every stop ends — a failed start, the human ending early, or a
leftover found on resuming — so no app or copy is left behind unrecorded.

1. **Stop the app.** Ask the human to close it, or to press Ctrl+C in its window, and to say
   when that is done.
2. **Remove the copy.** Tell the human the copy and everything they typed into it will be
   deleted; once they agree, `uv run .aigenenv/scripts/try_app.py remove <R>`. If it prints an
   error, a file still in use or one this session may not delete, give the human the same line
   for their terminal window. If they say no, leave it and record its path under `Uncommitted`.
3. Every item `works` or `next version` → `## Acceptance` `passed`. Record under its
   `Human`: `tried: source at <short R> on <Windows | Linux | macOS>; installer not tried`.
   Add one `known-issues.md` line per deferred item:
   `- YYYY-MM-DD <requirement id> <what the human saw> — deferred at try-it (acceptance, <short R>)`.
   `## Next`: `A version may be proposed for <short R> or a later commit`.
4. Any item `fix task` or `PRD` → `## Acceptance` `pending`; deferred items are written to
   `known-issues.md` as in step 3. `## Next`:
   - any `PRD` item → `Revise PRD.md with discover: <requirement ids and what the human saw>`;
     the plan is amended afterwards for those and for any `fix task` items;
   - otherwise → `Start orchestrate in a new session: amend the plan for <requirement ids>`.
5. Otherwise — no `fix task` or `PRD` item, but some `not tried → pending` → stay `trying`; `## Next`:
   `Continue try-it: <requirement ids>`.
6. Commit `state.md` and `known-issues.md` (handoff §6), and tell the human the next step as
   `## Next` states it. When it is `discover` or `orchestrate`, do not send the human away: say
   in one sentence that what they found is now being fixed, and go on with that skill in this
   session. It asks for the approvals it needs. After the fixes and the review, try-it runs
   again and asks only about what changed.
