# rules/module-institution.md

A finished app that an institution takes over: its staff install it on the institution's server, review it, and
run it without its author.

`GLOBAL_RULES.md` → `rules/<archetype>.md`, the other module rules and this file → `CLAUDE.md` → current task. The
archetype rule says how the app is built; this file adds what a hand-over needs and the archetype rule leaves open.
Where they speak together, the stricter applies. **Default** = use it; **Alternative** = allowed with an ADR;
**Prohibited** = never chosen or proposed by the agent on its own.

**Applies from** the day skill `institution-prep` starts. It does not apply while the app is only planned to be
handed over one day: `PRD.md` Constraints "institution adoption is possible" already makes the archetype rule keep
what cannot be added later.

---

## 1. Stack

| Category | Default | Alternative | Prohibited |
|---|---|---|---|
| Documents | Tables written by `institution_docs.py` from code, git and test reports; sentences by the agent | — | A table of facts typed by the agent; a document that says "no problem" about something nobody checked |
| Attack check | ZAP and `institution_run.py`, against an app started for the check with made-up data | — | Any attack check against a server in use, or against an address that is not this computer |
| Load check | Locust through `institution_run.py` | — | A load check against a hosting service: it breaks its terms and costs money |
| Where the checks run | Private repository: GitHub Actions, started by hand. Public repository: Docker on the human's computer | Podman, where Docker's licence or the workplace's policy blocks it | Findings of the attack check in a public repository, its Actions logs or a release |

---

## 2. Prerequisites

| Item | Scope |
|---|---|
| A released version tag | Every document and result names it |
| `PRD.md` Constraints: security level `production` | Changed through skill `discover` first; the archetype's production values then apply |
| `SECURE_CODING.md` in the project | Copied with the skill. It lists what is checked and on which date the lists were read |
| `adoption/` in `.gitignore` | It holds weaknesses found and facts about the institution's network |

---

## 3. Layout

```
adoption/                  gitignored; handed over as files, never committed
├── 상태.md                 tag, finished steps, dates
├── 점검.toml               what the check tools need: address, pages, made-up account, limits
├── 기관-입력.toml           the institution's values; empty is allowed
├── 근거/                   확인.csv (agent), 이력/, 원본/ (tool output), *.csv (scripts only)
└── 1-요구분석/ … 9-도입판단/
```

`근거/*.csv` other than `확인.csv` are written by scripts only. An agent that edits one invents a result.

---

## 4. Runtime

### 4.1 Settings

- Everything that differs between two servers comes from the environment: database address, public address, listening
  address and port, data folder, log level, session limits, outside services. A test starts the app with a second,
  different set and finds no value of the first in a response or a log.
- `.env.example` lists every variable with one line of explanation. A test compares it with what `config.py` reads.

### 4.2 Contact with the outside

- The app reaches only the addresses named in its settings. No page loads a script, style, font or picture from
  another host. One test reads every page and fails on an outside address; one runs the whole test suite with
  sockets limited to this computer.
- The app starts and works with no internet at all, unless `PRD.md` names an outside service. A feature that needs
  one says so on the screen and leaves the rest working.

### 4.3 Accounts

- Archetypes that hold passwords: a password has at least 9 characters with letters, digits **and** symbols, in
  addition to the archetype's own checks. The example in the Korean RFP template asks for this. A stricter
  institution standard replaces it by ADR. Tests: 8 characters of all three kinds refused, 9 accepted, each kind
  left out once refused.
- Existing accounts with a weaker password choose a new one at the next sign-in. A test covers it.
- No account comes with the package. The first administrator is made by a command the operator runs, which asks for
  the password. A search of the package for a default account or password is part of the review.
- Who signs in is decided behind one port, so an institution's single sign-on can replace the password form without
  touching a use case. The port is made only when it is missing; no sign-on product is added before the institution
  names one.

### 4.4 Data

- SQL that only one database accepts is in `adapters/`, and `institution-prep` lists it. Code outside `adapters/`
  holds none.
- Every table and column has its Korean name, explanation and three marks (archetype rule §4.3). An app begun without
  them gets them now, as its own task.
- Real data never enters the repository, `adoption/`, a prompt or a report. A script that reads the database in use
  is started by the human and prints counts only.

### 4.5 Operation

- The health address of the archetype rule answers without signing in and tells no version of a library, path or
  address.
- Stopping the process finishes requests in progress; starting it twice does no harm. Backup and restore are each one
  command, and the restore was done once on this tag.

---

## 5. Build and package

- The package is made from the tag by `institution_package.py`, never from a working folder. It holds everything the
  server needs: Python, the app, its libraries, the service file, the web server settings and a check to run after
  installing. The server is assumed to have no internet.
- The app listens on the server itself only, behind the institution's web server. Only when the web server is another
  machine does it listen on the network, and then the firewall admits that machine alone.
- The web server settings keep five things, whatever product the institution uses: HTTPS only, administrator pages for
  named addresses only, a limit on repeated requests, a limit on body size, and the visitor's address passed on.
- Tables are made from the generated DDL. Data is moved by `institution_move.py`, which refuses tables that are not
  empty, undoes everything when one step fails, and compares both sides without showing a value.
- An app that is not Python (`web-ts`) hands over its container image instead (archetype rule §5.4). The scripts do
  not package it.

---

## 6. Testing

- Every item of `SECURE_CODING.md` marked `시험` that applies to the app has a test with the requirement or item in
  its name. An item without a test is written, not explained away.
- Tests against the rule's own numbers: exactly at the limit, and one beyond.
- The checks run on the tag being handed over. A change of code after them makes the results void, and the scripts
  say so.

---

## 7. Where agents go wrong

1. Marking an item `해당 없음` because the tool found nothing. The tools do not see permissions, forged requests or
   business rules.
2. Naming a test in `확인.csv` that passes but checks something else. Read the test before naming it.
3. Repairing a finding by hiding the page from the scanner.
4. Filling the institution's blanks with likely values: a server size, a department, a date.
5. Writing that the app "complies with" a law or guideline. Write what was checked, with which tool, on which day.
6. Making a sign-on, a message queue or a second server because "institutions need it".

---

## 8. Definition of Done — additions

- [ ] `institution_results.py` and `institution_docs.py check` end with 0
- [ ] No row says `취약` or `부적합`, or the human accepted it and `known-issues.md` says why
- [ ] Every `확인 안 됨` left is in the list shown to the human
- [ ] No address, name, password or real figure of the institution in the repository
