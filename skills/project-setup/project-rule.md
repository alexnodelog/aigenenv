# project-rule

Part of the `project-setup` skill, in the same folder. `project-setup` reads this file only
when no archetype fits the approved `PRD.md`, when a rule written by it is to be checked, or
when a project with no archetype needs a new stack entry. It is never copied into a project.

A project with no archetype gets its own rule, `rules/<project>.md`, written at setup. No one
will update it from AIGenEnv later, so it MUST hold everything an agent needs, with no
reference to files the project does not have.

## 1. Before writing

1. The project's `PRD.md` is approved, and the ADR draft (skill `adr`) states why no
   archetype fits. Skills `adr` and `handoff` are present in the project. If any is missing,
   stop.
2. Web search must be available: every fact in the rule is checked at its source. If it is
   not, tell the human that nothing in the rule can be checked, and ask whether to write it
   with every fact marked unverified in the ADR, or to stop. Never state a fact from memory
   without saying so.
3. **Structure:** `rules/pc-app-python.md` in the AIGenEnv repository. Every archetype rule
   has its section structure; it alone decides numbers, titles and order.
4. **Content examples:** the one archetype rule nearest to the project — first the same way
   of being used (installed on a PC, opened in a browser, used on a phone, installed into an
   AI coding tool), then the same language. If two are equally near, read both. Their
   content shows the depth expected; it is not copied.
5. From `TECH_STACK.md`: the selection requirement (free, commercial use allowed, installable
   on a company PC, maintained), the Common Stack rows that apply, and every Prohibited row in
   any section that names something this project might use.

## 2. The rule

Path: `rules/<project>.md`, `<project>` being the repository name. English. Every section of
the structure is present; a section with nothing to say keeps its heading and one line
saying why.

The header is the archetype header: this project's one-line description, the precedence
line, the Default / Alternative / Prohibited definitions as the example states them, and a
"Wrong archetype if" line naming the archetype the project should move to if its PRD
changes.

| Section | Answer for this project |
|---|---|
| 1. Stack | One row per category the project has, from: language and its version record, packaging and lockfile, framework or UI, persistence, migrations, paths, settings, credentials, background work, lint and format, type check, tests, build, package, hosting. Each row fills Default, Alternative and Prohibited; a cell with nothing is `—`. A category the project does not have gets no row |
| 2. Prerequisites | What must exist on the machine that the lockfile neither installs nor reveals, each marked system, account, or one OS only |
| 3. Layout | The directory tree; where the logic that decides what the product does lives, and what it may not import; the test that proves that boundary |
| 4. Runtime | Where data lives and how a write stays safe if the product stops halfway; where credentials go; what the user sees on an error, and where logs go; what reaches the network |
| 5. Build and package | How the toolchain is locked; the build command; the self-check — a command that starts the built product, confirms it is ready, and exits; how CI packages and releases it; the walking skeleton built, packaged and released before any feature |
| 6. Testing | Which layers are tested with which tool, and which run offline by default |
| 7. Where agents go wrong | Older syntax of the chosen tools that an agent trained on earlier versions would write; a similarly named project it might install instead; ways it might get around a Prohibited entry when something fails |
| 8. Definition of Done — additions | Checks every task here adds beyond GLOBAL_RULES §13 |

Writing rules:

- MUST / MUST NOT / SHOULD / MAY. "It is better to" is not a rule.
- What GLOBAL_RULES already says is not repeated. §1 Prohibited entries are the exception:
  they are always written, even where a GLOBAL_RULES rule covers the same ground in general.
- Every `TECH_STACK.md` Prohibited row that names something in this project becomes a
  Prohibited entry, in the rule's own words.
- Other Prohibited entries are limited to what was found while checking a chosen tool: a
  licence or terms that forbid this use, an abandoned or broken release, a similarly named
  project, a major version with a different syntax. No search for every possible wrong answer.
- Each Default meets the selection requirement, checked at the source.
- A statement that depends on a tool's version names the major version it was checked
  against. GLOBAL_RULES §4 then makes an agent stop when the installed major differs.
- References only to `GLOBAL_RULES.md`, skills present in this project, and files in this
  repository. Nothing in AIGenEnv, and never `TECH_STACK.md`.
- A procedure — commands in order, configuration to paste — does not go in the rule. If it
  is needed, it goes to the human as a note for the project's `README.md`.
- Sources go in the ADR, not in the rule. For each Default, each fact-based Prohibited entry,
  and each version-dependent statement: the URL, the date it was read, the version or
  release it describes, and the claim it supports.

Commit the rule and the ADR together, then hand over to §3.

## 3. Check in a fresh session

The session that wrote the rule does not check it. Set `state.md` `## Next` to
`Check rules/<project>.md (project-setup, project-rule.md §3) in a new session at <SHA>`
with skill `handoff`, and tell the human to start a new session with `project-setup`.

The checking session reads the rule and the ADR at that commit, not the conversation that
produced them. It edits nothing, and checks:

1. Every Default and every fact-based Prohibited entry against its source.
2. Every command, configuration key, file name, version constraint and platform statement in
   the rule, against its source or by running it where that has no effect outside the
   repository.
3. Every §7 item against the tool's release notes or changelog.
4. Every reference resolves inside the project. Any reference to AIGenEnv or
   `TECH_STACK.md` is a defect.
5. No two entries contradict each other — the same tool both Default and Prohibited, a
   runtime rule the build cannot satisfy, a layout the tests cannot reach.
6. Every section of the structure is present, in order, empty ones with a reason.

It reports one row per entry checked:

| Entry | Verdict | Source or check run | What differs |
|---|---|---|---|
| `<section and entry>` | confirmed · wrong · not checked | `<URL, or command and result>` | `<for wrong: rule says / source says; for not checked: why>` |

A verdict covers the commit it read. Corrections are made in a new commit by a session
following §2, and every changed entry is checked again at that commit.

## 4. Approval

1. Show the human, in their language, what an archetype would have given this project that
   it does not have — list only what is actually missing, such as an install manual, a
   release skill, or rules proven in earlier projects — and every entry the check left
   `not checked`.
2. The human approves the rule and the ADR at the checked commit, naming its short SHA.
   Record the approval with skill `handoff`. A change after that commit needs a new check
   and a new approval.
3. Then `project-setup` adds `@rules/<project>.md` to `CLAUDE.md`.

## 5. A new entry later

A project with no archetype that needs a new or changed stack entry follows §2 for that row
only, then §3 for that row, then the ADR and §4. A change that alters no entry — wording or a
typo — needs only the human reading the diff.
