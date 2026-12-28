---
name: institution-prep
description: Prepare a finished app for hand-over to a public institution's server — run the attack, web quality, accessibility and load checks on the released tag, build the offline install package, the DDL and the data move for the institution's database, fill the 65 document templates in adoption/ from code, git and results, write their sentences, and export them as Hangul, Word and Excel files. Use only when the human asks for it ("기관 도입 준비", "기관 도입 준비 이어서", "산출물 만들어 줘") after a version was released, or when adoption/상태.md exists and the human wants to continue. Never on its own, not for a project without a release, and not for writing an app that makes documents (rules/module-docgen.md).
---

# institution-prep

Procedure for `rules/module-institution.md`. The scripts write every fact; the agent writes sentences and repairs
what is found. The human starts the checks, because Docker is outside the fence.

All commands run in the project folder. `T` is the released tag.

## 1. Start or continue

1. `adoption/상태.md` exists: read it. Its tag equals the newest released tag → go on after the last finished step.
   A newer tag → start at step 3 for the new tag; written sentences stay, tables are made again.
2. Otherwise check, and stop with one plain sentence if one fails: `PRD.md` is approved; a released tag exists;
   `.aigenenv/institution/`, `rules/module-institution.md` and `SECURE_CODING.md` are in the project (missing: the
   human asks for them through `project-setup`).
3. Tell the human in their language, before any work: what will be made, that nothing leaves the computer, about how
   many documents (§5 shows the number), and which values the institution will be asked for later. Those are the
   names in `.aigenenv/institution/data/기관-입력.toml`; nothing is needed now.
4. Add `adoption/` to `.gitignore` and write `adoption/상태.md`: tag, date, steps below with `todo` / `done`.

## 2. Bring the app up to the rule

1. `PRD.md` security level is not `production`: run skill `discover` for that one change.
2. Add `rules/module-institution.md` to the entry file.
3. Compare the code with the rule's §4 and §6. Each gap becomes a normal task (planner → builder → reviewer). When
   there were any, release a new version first: the documents describe a tag, not a branch.

## 3. Checks

1. **The project's own checks** on `T`, each through `check_results.py run`, reports in `results/`, then
   `uv run .aigenenv/scripts/check_results.py collect results --out adoption/근거/원본`.
2. **Results of earlier releases**: `gh release download <tag> --pattern check-results.json --output adoption/근거/이력/<tag>.json`
   for each release. A release without the file has no line; do not make one.
3. **Copy `.aigenenv/institution/data/점검.toml` to `adoption/`** and fill it: every main page, one address with a
   value that does not exist for each kind of address, the greatest number of people at once and the limits from
   `PRD.md`. No number of people in `PRD.md`: ask. The account is made up and is an ordinary user, never an
   administrator. Made-up data comes from the project's own seed command; when there is none, write one.
4. **Run them.** Ask where, once, and record it in `상태.md`:

   | Repository | Where | Why |
   |---|---|---|
   | Private | GitHub Actions, §8 | Nothing to install |
   | Public | The human's computer, with Docker | Actions logs and files of a public repository can be read by anyone |

   On the human's computer, two terminal windows, both lines given ready to paste:

   ```
   uv run .aigenenv/scripts/try_app.py run <T>
   uv run .aigenenv/scripts/institution_run.py adoption
   ```

   Say before: it really attacks the app, so only this copy with made-up data; the first run needs about 8 GB of free disk; it
   takes up to 25 minutes for the attack part and about 3 for the rest. Docker Desktop costs money for government
   bodies and larger companies: Docker Engine on Linux, Podman or Rancher Desktop do not.
5. **`adoption/근거/확인.csv`**, header `표,항목,방법,어디`, for what no tool sees. `표` is `web_vulnerabilities`
   (`SECURE_CODING.md` §6), `secure_impl` (§1) or `secure_design` (§2). One line per item that applies:

   ```
   web_vulnerabilities,IN,시험,test_R3_other_person_cannot_delete
   secure_impl,21,코드,src/app/adapters/passwords.py:14
   web_vulnerabilities,FU,해당 없음,업로드 기능이 없음
   ```

   `시험` first; read the test and be sure that it fails when the protection is removed. `코드` only for what cannot be
   tested, and the line named is the protection itself. Items marked `사람` get no line.
6. `uv run .aigenenv/scripts/institution_results.py adoption`. It names every line it refused and every result that
   is older than the code. Repeat until it ends with 0.
7. **Findings.** Each `취약`, `부적합` or refused limit: skill `diagnose`, a test that fails first, repair, new
   release, then §3 again for that tag. Something the human decides to live with goes to `known-issues.md` with the
   reason and the date. Never change a CSV.

## 4. Values in the database (only with a database in use)

The agent cannot reach it and must not. Give the human the line and explain that it counts and shows no value:

```
uv run .aigenenv/scripts/institution_values.py adoption --models <module>:Base
```

`DATABASE_URL` is set by the human in that window, never written in the chat. Not run: the document says so.

## 5. Documents

1. ```
   uv run .aigenenv/scripts/institution_docs.py fill adoption --stage 1 --models <module>:Base --app <module>:app --archetype <archetype> --db "<product and version>"
   ```
   Leave out `--models` without a database and `--app` when the app is not FastAPI. `--also` for each that is true:
   `external`, `open_data`, `local_model`, `rag`. It can be run again at any time: sentences stay.
2. Replace every `<!-- 씀: … -->`. The comment says what to write and how long. Use only `PRD.md`, `PLAN.md`,
   `DECISIONS.md`, `known-issues.md`, git, the code and `근거/`. Rules of the sentences:
   - Korean that a person outside IT understands; no file path or rule number unless the reader needs it.
   - What was checked, by what, when. Not "안전하다", "준수한다", "문제없다".
   - What is not known is written `확인 안 됨` or left as `[기관: …]`. Nothing is estimated.
   - One folder at a time; `상태.md` is updated after each, so that a new session can go on.
3. Pictures of screens are in `근거/원본/shots/` (`<page number>-chromium-PC.png`). Open each before using it.
4. `uv run .aigenenv/scripts/institution_docs.py check adoption` ends with 0.
5. A second reading by a fresh `reviewer`: ten statements chosen across the folders, each traced to its source. One
   wrong statement → read that whole folder again.

## 6. Hand over

1. `uv run .aigenenv/scripts/institution_export.py adoption`: tables become Excel files, the rest Word and Hangul.
2. `uv run .aigenenv/scripts/institution_docs.py bundle adoption`: the list of files with their SHA-256.
3. Tell the human, in this order: findings still open; every `확인 안 됨` (table in `완료보고서`); what only the
   institution can fill; where the folder is. Ask them to open one Hangul and one Excel file.
4. `상태.md`: step 1 done. Nothing is sent anywhere by the agent.

## 7. Step 2: the institution's values

Starts when step 1 is done and the human says that the institution answered, wholly or in part. Every blank may stay
blank: the documents then say `[기관 확인 필요]`, and this step can be run again.

1. **Kind of set-up first**, with one plain sentence each: one server holding everything; web server, app and database
   on separate servers; the institution's shared database, where this app gets a space of its own; linked with another
   system. "Built into an existing system's menu" is not supported: it means writing the app again on the
   institution's framework. Say so and stop there.
2. Ask only for the values of `adoption/기관-입력.toml` that this kind needs; the human may also type them into the file.
   Never an IP address or a password: network addresses are protected information.
3. **Database.** Product supported by SQLAlchemy: PostgreSQL, MySQL, MariaDB, Oracle, SQL Server; CUBRID and Tibero
   have separate packages that nobody tested here. The driver becomes a dependency of the project through a normal
   task with an ADR, with the adapter tests run against that database in CI, and a new release.

   ```
   uv run .aigenenv/scripts/institution_move.py ddl adoption --models <module>:Base --to <kind>
   ```

   Read the made file and `근거/type_mapping.csv`. A type that lost something (time zone, length, exactness) is told to
   the human. Times go into a database without time zones as UTC, so the adapter must read them as UTC.
4. **Package**, from the tag:

   ```
   uv run .aigenenv/scripts/institution_package.py adoption --tag <T> --name <name> --app <module>:create_app --factory --before <package>.adapters.migrate
   ```

   Leave out `--before` when the institution's staff run the DDL themselves and the app has no migration. `--add
   <folder>` for a built screen folder that is not in git (`web-api`). `--web-apart` when the web server is another
   machine. It downloads from PyPI and python-build-standalone, so the human runs it when the fence blocks that. It is
   for Linux x86_64 with systemd and glibc 2.28 or newer (Rocky/RHEL 8, Ubuntu 20.04 and later). Another server:
   tell the human that the package is not made, and hand over the container image.
5. **Rehearsal.** The move is tried once with made-up data into an empty database of the same product before the real
   day. The human runs it, with both addresses set in that window only:

   ```
   uv run .aigenenv/scripts/institution_move.py copy adoption --models <module>:Base
   ```
   `DATABASE_URL` is the database in use, `TARGET_URL` the institution's. Exit code 0 means both sides are equal.
6. Documents again with `--stage 2`, then §5 steps 2 to 5 for the new ones and §6. `[기관 기록]` stays empty: the
   institution writes there what happened.
7. `상태.md`: step 2 done, with the blanks still open.

## 8. The checks in GitHub Actions (private repository only)

`.github/workflows/adoption-check.yml`. Actions pinned by commit as in skill `ci-setup`. First make sure that the
repository is private: `gh api repos/{owner}/{repo} --jq .private` says `true`. The job checks it again.

```yaml
name: adoption-check
on:
  workflow_dispatch:
permissions: {}
jobs:
  check:
    if: github.event.repository.private
    runs-on: ubuntu-24.04
    timeout-minutes: 60
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<sha> # <tag>
        with:
          persist-credentials: false
      - uses: astral-sh/setup-uv@<sha> # <tag>
      # Install from the lockfiles, then start the app with made-up data as the smoke test does, in the background
      - run: uv run .aigenenv/scripts/institution_run.py .github/adoption
      - if: always()
        uses: actions/upload-artifact@<sha> # <tag>
        with:
          name: adoption-raw
          path: .github/adoption/근거/원본/
          retention-days: 7
```

`점검.toml` goes to `.github/adoption/` for this (its account is made up). The human starts the workflow on the tag:
`gh workflow run adoption-check.yml --ref <T>`. Then
`gh run download <run id> --name adoption-raw --dir adoption/근거/원본`.
