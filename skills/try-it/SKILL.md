---
name: try-it
description: Let the human try the product before a version is proposed — run the app from a copy of the reviewed commit, turn each PRD.md Acceptance example into a plain-language check, and record what the human finds in state.md. Use when state.md's Next says to run or continue try-it; when state.md's Acceptance is review approved or trying; or when the human asks to try, use or check the app after the acceptance review and before a release. Not inside an orchestrator session, never in a subagent, and not for Small tasks.
---

# try-it

Only the human says whether the product is what they wanted. This session runs the app,
asks, and records; it fixes nothing and judges nothing for the human.

What is tried is the source at the reviewed commit, run in WSL2 with test configuration.
The installer and the app on native Windows are not tried here, and every record says so.

Commands are for bash; on Windows they run in WSL2. The session is started like every other
(`claude --add-dir ../<repo>.worktrees`), so the copy below sits in a folder it may write.
Isolation comes from the agent's OS sandbox, which also confines the app this session
starts; §2 confirms it is on. Moving the app's home into the copy only keeps the app's own
data where it can be deleted.

## 1. What this session touches

- Reads: `PRD.md`, `PLAN.md` (fix tasks' requirements, live checks), `state.md`,
  `.claude/settings.json`, the `## Run` section of `CLAUDE.md`, and git.
- Writes: `state.md` through skill `handoff` — `## Acceptance` and `## Next` only — and
  `known-issues.md` for items the human defers. One copy of the code at
  `../<repo>.worktrees/try-<short SHA>/`, removed at the end with the human's yes.
- Never edits code, tests, `PRD.md` or `PLAN.md`, never commits anything but `state.md` and
  `known-issues.md`, and never copies `.env` or any secret into the copy.

## 2. Start

1. Run skill `handoff` §7.
2. The checkout is on the `Target` recorded in `## Plan`, and `git status --porcelain` is
   empty. Otherwise stop and ask: uncommitted changes are the human's.
3. `.claude/settings.json` sets `sandbox.enabled`, `sandbox.failIfUnavailable` true and
   `sandbox.allowUnsandboxedCommands` false. Otherwise stop: the app would run without
   isolation, and `project-setup` fixes the settings.
4. `## Acceptance` is `review approved`, or `trying` (a round left unfinished: continue it,
   after §4 step 8). Otherwise stop: `orchestrate` comes first.
5. R = the `Review` SHA. `git diff --quiet R HEAD -- . ':(exclude)state.md' ':(exclude)known-issues.md'`
   exits 0. Otherwise stop: code changed after the review, and `orchestrate` reviews again.
6. `git ls-tree -r --name-only R | grep -E '(^|/)\.env(\..+)?$' | grep -v '\.env\.example$'`
   prints nothing. Otherwise stop and tell the human those files are committed: a secret
   may be in the repository, and they decide what to do before anything runs.
7. Read `## Run` in `CLAUDE.md`: `Setup` (commands that install from the lockfiles), `Start`
   (the command that starts the app), `Open` (a local URL, or "a window opens"). If any is
   missing, stop and ask: the human adds it with `project-setup`. If `Start` needs a value
   that exists only in `.env`, stop and ask.
8. Record `trying` and `Try-it: R`; commit (handoff §6).

## 3. The checklist

- **First round** (no `Items` yet): every `Acceptance` example, and every case under
  `Limits and errors`, of every requirement in `PRD.md` `## Requirements`.
- **Later round** (the previous round did not pass): the checks whose line is `odd` or
  `not tried` and not decided `next version`, plus every item of each requirement a fix task traces to — the `fix:` entries
  under `## Acceptance` `Human`, and each task's requirement in `PLAN.md`. Items that were
  `works` and whose requirement no fix touched are not asked again.

An item that can only be tried through a service listed in `PLAN.md`'s live checks is
recorded at once as `not tried — needs <service>`: the sandbox lets the copy reach no live
service. §5 asks the human what to do with it.

Each item becomes one check, in the language the human uses in this session, with no code
or technical terms:

```
[R2-1] <what to do, step by step, with the example's concrete values>
You should see: <the result the example states>
```

## 4. Run the app

1. W = `realpath -- ../<repo>.worktrees`. The path `../<repo>.worktrees/try-<short R>` is
   not a symbolic link (`test ! -L`); then P = its `realpath -m`. Go on only if P's parent
   is W and P's name starts with `try-`. If P exists, it is a copy left by an earlier
   try-it: say what is in it and ask the human before removing it (§6).
2. `mkdir -p "$P/.home"`, then `git archive -o "$P.tar" R && tar -x -f "$P.tar" -C "$P" && rm -- "$P.tar"`.
   Two steps, not a pipe: a failed `git archive` must not leave a partial copy.
3. Write the app's environment once, so every command gets the same one:
   `printf 'export HOME="%s/.home" XDG_CONFIG_HOME="%s/.home/.config" XDG_DATA_HOME="%s/.home/.local/share" XDG_STATE_HOME="%s/.home/.local/state" XDG_CACHE_HOME="%s/.home/.cache"\n' "$P" "$P" "$P" "$P" "$P" > "$P/.try-it-env"`
4. Each `Setup` command runs as `(cd "$P" && . ./.try-it-env && <command>)`.
5. If `Open` is a URL and `curl -sf <URL>` already answers, stop: something else holds that
   port, and its answer would be mistaken for the app's. Tell the human what answers.
6. Start the app in a session of its own, which writes its own group id:
   `setsid sh -c 'cd "$1" && . ./.try-it-env && echo $$ > .try-it.pgid && exec sh -c "$2"' sh "$P" '<Start>' > "$P/.try-it.log" 2>&1 &`
   G = the number in `$P/.try-it.pgid`.
7. Confirm it started: `kill -0 -- -$G` succeeds, and for a URL `curl -sf <URL>` now answers.
   A window cannot be checked from here: ask the human whether it appeared.
8. On resuming: if `$P/.try-it.pgid` exists, `kill -0 -- -$G` succeeds and
   `readlink /proc/$G/cwd` is P, the app is this round's: keep it. If the group is alive
   but its folder is not P, the number was reused: leave that process alone and start again
   from step 5.
9. If any step from 4 fails, or the app does not appear, stop the app (§6 step 1), quote the
   one line of the log that matters, and ask (§5 format), suggesting the option the log
   points to:
   - A. The run instructions are wrong (`## Run` in `CLAUDE.md`) — the human fixes them
     with `project-setup`, then try-it starts again.
   - B. This computer is missing something — the human fixes it, then try-it starts again
     from step 4.
   - C. The app itself fails to start — record the first item of the round as
     `odd: the app does not start (<that line>) → fix task`, every other item as
     `not tried — the app did not start → pending`, and go to §6.
10. Tell the human where to open it (`Open`), and to type only made-up data: the copy is
    deleted at the end.

## 5. Ask

Show the human all checks of one requirement together, then record each answer separately
under `Items`, one line per check id, with the tokens of the `state.md` template: the
human's "works" → `works`, "odd" → `odd: <their words>`, "could not try" →
`not tried — <their words>`. A check asked again in a later round gets its line rewritten,
not a second one. An answer
that does not say which check it covers is asked again for that check. Commit (handoff §6)
after each requirement, so a session that ends keeps every answer given so far.

While asking, read `$P/.try-it.log`. If an error appears there, tell the human what it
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

1. **Stop the app.** `kill -- -$G`; wait up to 10 seconds for `kill -0 -- -$G` to fail;
   if it does not, `kill -KILL -- -$G` and check again. Signal only a group whose folder is
   P (§4 step 8). If it is still alive, tell the human its number and record it under
   `Uncommitted`.
2. **Remove the copy.** Tell the human the copy and everything they typed into it will be
   deleted; once they agree, `rm -rf -- "$P"`, after the checks of §4 step 1. If they say
   no, leave it and record its path under `Uncommitted`.
3. Every item `works` or `next version` → `## Acceptance` `passed`. Record under its
   `Human`: `tried: source in WSL2 at <short R>; installer and native Windows not tried`.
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
   `## Next` states it.
