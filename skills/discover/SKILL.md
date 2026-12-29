---
name: discover
description: Run the Discover phase — interview the human one question at a time and write PRD.md until it has no open question, then get it approved. Use when the human starts a new Standard feature or project and no approved PRD.md covers it; when the human asks to write, revise or reopen PRD.md; when state.md's Plan shows a planner question starting "PRD:"; or when a change would add scope that PRD.md does not contain. Not for Small tasks, and never inside an orchestrator session.
---

# discover

Discover is a conversation, so it runs in its own session with the human and ends when
`PRD.md` is approved. Its output is `PRD.md` and the approval line in `state.md`. A builder
later writes tests from what this file says, so every requirement has to be checkable
without asking anyone.

## 1. What this session touches

- Reads: the human's request, the existing `PRD.md`, `state.md`, and code only to answer a
  factual question.
- Writes: `PRD.md`, and `state.md` through skill `handoff`.
- Never writes code, tests, `PLAN.md` or a prototype, and never names an archetype,
  framework, library or design as a requirement. A constraint the human states — "must run
  with no network", "Windows PCs only" — is recorded as a constraint.

## 2. Start

1. Run skill `handoff` §7 if `state.md` exists.
2. Find the reason this session exists:
   - **New work:** the human's request.
   - **Reopened by the planner:** the `PRD:` items under `state.md` `## Plan` → `Needs`.
     Only those questions are reopened.
   - **Revision asked by the human:** the change they described.
3. Read `PRD.md` if it exists. `git status --porcelain PRD.md` must be empty: changes this
   session did not make are the human's — stop and ask. If `PRD.md` is approved, from the
   first edit here the approval no longer covers it, and it needs a new approval (§5).
4. Look up every fact the code or the files can answer — what exists, what it is called,
   what it does now — before forming any question.

## 3. PRD.md

```markdown
# PRD: <name>

## Problem
<what is wrong or missing today, for whom, and what they do instead now>

## Users
- <who uses it, how often, on what device or setting>

## Terms
- <term the human uses> — <what it means in this project> | none

## Requirements
### R1: <one behaviour, as the user sees it>
- Acceptance: <input or situation> → <expected result>; at least one worked example
- Limits and errors: <input limits, error cases and what the user sees | none>

## Constraints
- <stated by the human: where it runs, network, data it keeps, use, code visibility, deadlines | none>
- Security level: verification | production
- Security: <admin functions; critical functions; file upload and download; institution security testing or audit — each, or none>
- AI: <what the AI does; autonomy: drafts only | answers directly | acts for the user; actions that need a person's approval; harm when it is wrong; where the model runs: this PC | outside service | institution server; cost limit> | no AI feature
- institution adoption is possible   ← only when §4 step 7 says so
- Personal information impact assessment: <threshold met, and which answer met it> | <date the institution completed it>   ← only when §4 step 7 says so
- Pilot started: YYYY-MM-DD   ← only after §4 step 8

## Out of scope
- <item> — not wanted | later | unanswered, YYYY-MM-DD

## Open questions
- <question>
```

- `PRD.md` is written in the language the human uses, so they approve what they can read.
  Headings and requirement ids stay as in the template.
- Requirement ids (`R1`, `R2`, …) are never reused or renumbered; the planner and every
  commit trace to them. A dropped requirement moves to `## Out of scope`.
- Acceptance examples use concrete values. They are the source of the builder's expected
  results, so "works correctly" is not an example.
- `## Terms` lists the words this project gives a specific meaning: one meaning per term,
  one term per meaning. Requirements use the listed term, never a synonym. Code names are
  not given here; the planner sets them.
- The `Security level`, `institution adoption is possible`, impact-assessment and `Pilot
  started` lines are written exactly as in the template, in English, whatever language the
  rest is in: the project rules read them.
- A quality the human wants — fast, easy, secure, reliable — becomes a requirement only in
  a checkable form the human agrees to: a number ("results within 2 seconds for 10,000
  rows"), an example ("a first-time user finds the export button without help"), or a rule
  that must always hold with how to check it ("one user never sees another's records:
  signed in as A, asking for B's record is refused"). A wish in none of these forms stays in
  `## Problem` as context, not as a requirement.
- `## Out of scope` holds three different things: `not wanted` is a decision; `later` is
  wanted but not now; `unanswered` is undecided (§4 step 4). A `later` or `unanswered` item
  returns only through a new discover session.
- `## Open questions` exists only while drafting. The file is not offered for approval
  until that section is gone.

## 4. Interview

1. Write the draft from the request, putting every unknown under `## Open questions`. An
   unknown is never filled with a plausible guess. Go through the areas below. Ask about an
   area only when its answer could change a requirement, an acceptance example, a constraint
   or a risk, and neither the request, the existing `PRD.md` nor the code already settles
   it. A small change to an existing product usually touches two or three areas, not all:

   | Area | What has to be known |
   |---|---|
   | Problem | What goes wrong today, and what the user does instead |
   | Users | Who, how many, how often, on what device; whether they sign in; whether they see each other's data, and who may change or delete what |
   | Core actions | What the user does, step by step, and what they get back |
   | Data | What is entered, shown and kept; which existing files it reads or writes; for how long; whether it must survive a reinstall; what deleting it removes; whether it can be exported or restored; whether any of it is sensitive personal data |
   | Where it runs | Installed on a PC, opened in a browser, used on a phone, or installed into an AI coding tool; with or without a network; who installs it |
   | Use | Which of four uses it has. What it is used for decides, not who asked for it: **personal** — only the human and people close to them, for no job, organization or income; **free public** — made by an individual, anyone may use it, no income of any kind, and it handles only material anyone may see, such as a search of statutes or published regulations; **work** — any one of: its main use is getting an organization's work done; it takes in an organization's unpublished material; an organization ordered it, runs it or puts its name on it. It is work even when it is free and nobody asked for it, such as a budget calculator that reads an office's spreadsheet; **revenue** — it is sold, charges for use, shows advertising, takes donations, or is run for a business |
   | Security level | Asked apart from the use: **verification** — only the human and a few people around them, no real work data or real personal data, not run as a service on an internal server or in public; **production** — a real service on an internal server, a public service real users use, or real work data or personal data. A personal project is usually verification. Free public use is always production: strangers use it. Say so instead of asking |
   | Security | Whether there are admin functions; which functions are critical — changing a password or e-mail, changing permissions, deleting, admin actions; whether files are uploaded or downloaded; whether an institution will test it for security weaknesses or audit it |
   | AI | Only when the product has an AI feature: what the AI does; its autonomy — drafts only, answers directly, or acts on the user's behalf; which actions need a person's approval; the harm when it is wrong; where the model runs — this PC, an outside service, or an institution's server; the cost limit |
   | Public institution | Only when the use is work or free public: step 7 |
   | Code visibility | Whether the source code may be public on GitHub, or must stay private |
   | Outside services | Anything it sends to or receives from another system; any cost or message it can cause; what the user sees when the call fails or its result is unknown |
   | Errors and edges | Empty input, wrong input, too much input, no network; the same action twice or at once; dates and times — whose time zone; a step that fails halfway — what is kept and whether it can be run again |
   | Look | Existing screens, mockups or examples to follow, or none |
   | Model answers | Only when the product answers with a model: how a right answer is judged, with example questions and expected answers |
   | Not wanted | What it must not do, and what can wait |

   For a new project, Users, Where it runs, Use, Security level and Code
   visibility are always settled unless the request already does so: after approval, `project-setup` chooses the
   project's archetype and its hosting from them, and cannot choose without them. Their
   answers go under `## Users` and `## Constraints`. The Use question gives the four uses
   with their meanings and examples as its choices, opens with "누가 시켰는지가 아니라 무엇에
   쓰이는지로 고르세요", and says that a tool for the human's own job is work, not personal:
   some free hosting forbids work use, and a project recorded as personal or free public may
   be placed on it. When the human is unsure, recommend work, the stricter one. Material that
   is not published never goes into a free public project: name that when they choose it.
   Say too: "나중에 기관이 이 앱을 가져가 기관 서버에 설치하면, 기관에 설치한 것만 업무용입니다.
   밖에서 직접 운영하던 것은 계속 무료 공개용으로 둘 수 있습니다."
   Before the first question, tell the human in a few plain sentences: this step decides what
   to build and nothing is built yet; they answer with a letter or in their own words, and
   "모르겠어요" is an answer too; the topics still to settle, by name; and that it ends with a
   document they approve. Later, when a topic is settled, name the topics that are left.
   Never promise a number of questions, and never leave out a question that matters to keep
   the list short: a first-time user may need more of them.
2. Ask one question at a time, from the open questions whose answer does not depend on
   another open one. Among those, ask first about data, sensitive personal data, and
   anything with an effect outside the product; then the rest. A question that depends on
   an unanswered one waits, and each answer can open new questions — add them to the list.
   Never ask what §2 step 4 could look up. Where the question has real alternatives, give
   the human choices to pick from; otherwise ask it plainly:

   ```
   <question> — <why it matters, one line>
   A. <option> — <what it changes>
   B. <option> — <what it changes>
   C. Something else
   Suggested: B, because <reason>.
   ```

   A free answer is accepted as well; the choices only make answering easier. A suggestion
   is given only when it rests on something stated — the code, the project rules, an earlier
   answer — and says what. A question only the human can know the answer to — who the users
   are, what they do today, what they want — gets choices but no suggestion.

   A detail whose answer follows from an earlier one, or that has only one sensible answer —
   an empty file counts as 0, cancelling a file choice changes nothing — is not a question.
   Write it into `PRD.md`, and tell the human with the next question: "이렇게 정했습니다.
   다르면 말씀해 주세요."
3. Write each answer into `PRD.md` as soon as it is given, and remove the question. The
   session may end at any point.
4. When the human cannot or will not answer, the item goes to `## Out of scope` marked
   `unanswered` with the date — and so does every requirement that cannot be written
   without that answer. Say which requirements go with it before moving them. If nothing
   is left that can be built, say so: discover cannot finish until the human answers.
   Never leave the item in the file as deferred.
5. Collecting, storing or sending sensitive personal data — national ID numbers, health,
   biometric or financial account data — is the human's decision, asked as its own
   question. If they say yes, ask in turn: why it is needed, the least that will do, where it
   is kept, who may see it, how long it is kept and how it is deleted, and whether it ever
   leaves the product. Each answer becomes a requirement or a constraint; an unanswered one
   follows step 4. The task that builds it writes the ADR.
6. A product with an AI feature has the AI row asked in full: a requirement about the AI
   cannot be planned without it. Each answer goes on the `AI:` line; an unanswered one follows
   step 4.
7. **Public institution.** When the use is free public, ask only the first question below.
   When the use is work, ask in turn, each with its choices and one line on what each changes:
   - "나중에 소속 공공기관의 정식 서버에 들일 수도 있나요?" — A. 예 B. 모름 C. 아니요. For A
     or B, write `institution adoption is possible`: the permission structure is left open and
     the records the institution's deliverables need are kept, at almost the same speed. A
     company's work or the human's own work tool, not a public institution's, is C.
   - "만들거나 써 보는 동안 실제 업무 문서나 개인정보를 넣게 되나요?" — the answer sets the
     security level (yes is production).
   - With `institution adoption is possible` and real personal data: the number of data
     subjects (roughly), whether sensitive data or unique identifiers (such as resident
     registration numbers) are kept, and whether it links with other systems. When an answer
     meets a threshold of the Personal Information Protection Act Enforcement Decree, Article
     35 — sensitive or unique identifying data of 50,000 people or more; 500,000 or more after
     linking; 1,000,000 or more — write the impact-assessment line with the threshold and
     the answer that met it, and tell the human: development goes on with synthetic data, and
     the change to production stops until it is resolved (step 8).
8. **Change to production.** When this session changes `Security level: verification` to
   `Security level: production`:
   - If an impact-assessment line records a threshold, stop. Show which answer met which
     threshold, and the three ways out: the answer was wrong and is corrected; the institution
     completed the assessment (write its date on the line); or the scale is reduced below the
     threshold. Running discover again re-checks that line first and, once resolved, goes on
     without asking the rest again.
   - With `institution adoption is possible` and a web app with a server: confirm from the
     code or `PRD.md` that a requirement exists for the admin page showing unique visitors,
     page views, sessions and views per page; if not, add it as a requirement. Write
     `Pilot started:` with today's date, and tell the human that from now the pilot log and
     the incident ledger (`incidents.md`) are kept automatically.
9. **Change of use.** When the use changes, such as free public to revenue because
   advertising is added, write the new use, go through step 7 if it now applies, and tell the
   human that the hosting and any part whose licence depends on the use are decided again
   before the next release.
   When an institution installs a free public product on its own server, there are now two
   services. The institution's one is work: it gets a repository of its own with its own
   `PRD.md`; run discover there, record use work and `Security level: production`, and go
   through step 8. The one the human runs outside does not have to stop or be deleted: it
   stays free public, with its own `PRD.md`, as long as no unpublished material of the
   institution goes into it. If the institution takes over the outside service itself, there
   is one service, and it becomes work.
10. Whenever the session stops before approval — the human pauses, the session is running
   out of room, or anything else — run skill `handoff` with
   `## Next`: `Continue discover: <the next open question>`.

## 5. Finish

1. Check `PRD.md`:
   - `## Open questions` is gone.
   - Every requirement has an acceptance example with concrete values, and none of them
     depends on an item marked `unanswered`.
   - Every requirement's `Limits and errors` says what happens, or `none` after the
     relevant areas were considered.
   - `## Out of scope` is present, even if it holds only `none`.
   - No requirement names an archetype, framework, library or design.
   - For a new project, `## Users` and `## Constraints` say who uses it and whether they
     share data, where it runs, whether it needs a network, its use — personal, free
     public, work or revenue — its security level, and whether its code may be public.
   - When the use is work or free public, step 7's first question is answered.
   - When the product has an AI feature, the `AI:` line has every item.
   - `## Terms` is present, even if it holds only `none`.
2. Commit it alone. `git diff --cached --name-only` must print nothing before you start; if
   it lists files, stop and ask, since they are not this session's. Then `git add PRD.md`,
   confirm the same command now prints only `PRD.md`, and
   `git commit -m "docs(prd): <what this version settles>"`.
3. Ask the human to approve `PRD.md` as committed, naming the short SHA: the approval is
   for the whole file at that commit. Approval is the human saying so without conditions;
   silence, "looks fine so far" or "approved, but …" is not. An unclear reply — "nice",
   "should be fine" — is answered by asking once whether that is approval.
4. When they approve, record it with skill `handoff` §5, on the branch tasks will merge
   into, and set `## Next`:
   - `Run project-setup to choose the archetype` when `rules` in `.aigenenv/project.json` names
     no archetype rule and no `rules/<project>.md`, or when this version changed who uses it, where it
     runs, its network need, its use, its code visibility or `institution adoption is
     possible`;
   - otherwise `Start orchestrate in a new session`.

   If this session was reopened by the planner, set the plan `Status` to `blocked` with
   `Needs: none — PRD re-approved, respawn the planner`.
5. Tell the human the next step as `## Next` states it: `project-setup`, in this session
   or a new one, or `orchestrate` in a new session, now or whenever they are ready.

A change to `PRD.md` after approval goes through §4 and §5 again. The new commit is made
first, then the new approval is recorded in `state.md` (skill `handoff` §5), which keeps the
earlier approval line there marked superseded.
