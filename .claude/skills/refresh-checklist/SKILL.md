---
name: refresh-checklist
description: Check whether the sources of the institution checklist in SECURE_CODING.md have new editions, and update the changed rows together with the rules they point to, up to a release proposal. Use only in the AIGenEnv repository, when its maintainer says "점검 항목 갱신", asks whether a security, accessibility or web-quality standard has a new edition, or brings the "점검 항목 확인" issue that arrives every six months. Never in an app project.
---

# refresh-checklist

`SECURE_CODING.md` §10 lists the sources with the date each was last checked. This skill checks
them again. It changes nothing before the maintainer has approved the change.

## 1. Before starting

1. Confirm this is the AIGenEnv repository: `TECH_STACK.md` and `SECURE_CODING.md` are at its root.
   Otherwise stop and say that app projects receive a new checklist through an AIGenEnv update.
2. Everyone who clones AIGenEnv also receives this skill. Ask whether the human maintains AIGenEnv,
   unless they already said so. If not, stop here: tell them that the maintainer updates the
   checklist and that they receive it by updating AIGenEnv.
3. `git status --short` prints nothing. Otherwise stop and name the files.
4. Try one web search. If the fence refuses it, give the maintainer the questions of §2 as one text
   to paste into a chat that can search, and continue from the answer they bring back.

## 2. Check every source

For each row of §10, and for the AI guidebook and secure-coding guides named at the top of the file:

- Search for the document's name with the current year, then the issuing body's own page.
- Record one of: **same** (the edition listed is the newest, seen on the issuer's page), **new**
  (edition, date, address), **renamed or replaced**, **not confirmed** (what blocked it).
- An edition known only from a news article or a company blog is `not confirmed`, with that
  address. It never becomes `same` or `new` by itself.
- A row whose state says the original could not be read: try again, and ask the maintainer for the
  file when the site refuses automatic access.

Check the tools the same way: the versions and licences `TECH_STACK.md` §3 lists for the
vulnerability, load, HTML and accessibility tools.

## 3. Nothing new

Only when every row is `same`: update the dates in §10, show the diff, and after approval commit
`docs: confirm checklist sources`. No release. A `not confirmed` row keeps its old date, and its
state says what blocked it today.

## 4. Something new

1. Compare the old and new edition item by item. List what was added, removed, or changed in
   meaning. Renumbering alone is not a change of meaning.
2. For each changed item find the rule, check or template that answers it: the rows of
   `SECURE_CODING.md` that name it, then the rule files, then the deliverable templates of skill
   `institution-prep`.
3. Show the maintainer, in plain Korean, one table — what changed, which file changes, the text
   before and after, why, the risk of not taking it (high, medium, none), and what an app already
   built has to do. Ask once for approval of the whole table.
4. After approval edit only the approved lines. A changed rule gets its paired test, as every rule
   has. Run the repository's test suite.
5. Give the diff to a fresh reviewer agent with the approved table. Fix what it finds; a finding
   that needs a different change goes back to step 3.

## 5. Release proposal

Draft, and do not publish:

- the version: patch when only wording or dates changed; minor when an app has something to do;
- the release note, one entry per change: **안 받으면 생기는 위험** (높음, 보통, 없음) and
  **받으면 할 일** (code to change, or none).

The maintainer approves the version and the note. Tagging follows only after that. Then ask them to
close the reminder issue.

## 6. MUST NOT

- Write `확인한 날` for a source that was not opened today.
- Fill an item from memory, or from the previous edition because the new one could not be read.
- Change a rule because a standard mentions a topic; change it when an item is not answered yet.
