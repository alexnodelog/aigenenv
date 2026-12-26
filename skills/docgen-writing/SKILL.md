---
name: docgen-writing
description: Have a small local model write a document part by part under module-docgen — facts per part, a small schema, numbers held against the facts, the steps after a bad answer (again with reasons, halves, code), sentences for missing values, and a second look at the meaning. Use when stage G2 of a document-writing app starts; when editing docgen/facts.py, docgen/writing.py or a writing prompt; or when a local model returns empty, cut-off or late answers, invents or swaps figures, leaves facts out, writes a right figure in a wrong sentence, repeats itself between parts, or drops the "[확인 필요: …]" mark; or when this year's document is written from earlier years' ones, or a report compares years.
---

# docgen-writing

Procedures for `rules/module-docgen.md` §4.3, §4.4 and, in §6, "From earlier years" of §4.10. The rules stay there. The code was run with three small models
on a processor without a graphics card (4 cores), with made-up material; numbers in §5.

## 1. Order of work

1. The kind's definition (`Want`, §4) says which facts belong to which part, which are required, and for facts
   that look alike the words that tell them apart (`told_by`, `not_with`).
2. `docgen/facts.py` and its tests, without a model.
3. `docgen/writing.py` with stand-ins that answer empty, cut off, late, with a wrong figure, with one fact only. A
   document must come out each time.
4. The adapter behind `ask`: the request of `module-ai-api.md` with `schema(most)`, a longest output of about 60
   tokens a sentence and 60 more, and the model's thinking switched off where it has that. On llama.cpp
   `chat_template_kwargs: {"enable_thinking": false}` was enough for Qwen; Gemma thought anyway in some calls
   and returned an empty text until the server ran with `--reasoning-budget 0`. Look at an answer.
5. One real document, read together with the human.

## 2. Facts and checks

`docgen/facts.py`:

```python
import re
from dataclasses import dataclass

NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")
# A name with one of these words keeps its meaning only when the sentence has a word of the same group.
KEPT = (
    ("하루", "일평균", "일일", "매일", "날마다"), ("한 달", "월평균", "월간", "매월", "달마다", "매달"),
    ("한 해", "연평균", "연간", "매년", "해마다"), ("평균",), ("최대", "최고", "가장", "까지"), ("최소", "최저", "이상"),
)


@dataclass(frozen=True)
class Fact:
    id: str
    name: str  # "2026년 고장 신고"
    value: str | None  # "317건"; None: not known
    told_by: tuple[str, ...] = ()  # words that tell it from a fact like it: ("2026", "올해")
    not_with: tuple[str, ...] = ()  # words of the other one: ("2025", "작년")

    def shown(self) -> str:
        return self.value or f"[확인 필요: {self.name}]"


def tidy(text: str) -> str:
    """One form for what small models write: "1,248 개" -> "1,248개", "2 단계" -> "2단계"."""
    units = "년|월|일|시|개|명|건|원|억|만|천|회|시간|분|층|단계|차|호|부|쪽|kWh|km|%"
    text = re.sub(rf"(?<=\d) (?={units})", "", text.strip(" @_*#•-"))
    text = re.sub(r"(?<=[%A-Za-z]) (?=(?:의|에|을|를|이|가|은|는|로|와|과)\b)", "", re.sub(r"제 (?=\d)", "제", text))
    return re.sub(r"\s+", " ", re.sub(r" (?=[.,%)])", "", text)).strip()


def dates(text: str) -> str:
    """One form for dates and times: 2027년 3월 2일 -> 2027. 3. 2., 오후 2시 -> 14:00."""
    def clock(m: re.Match) -> str:
        hour = int(m[2]) % 12 + (12 if m[1] in ("오후", "저녁") else 0) if m[1] else int(m[2])
        return f"{hour:02}:{int(m[3] or 0):02}"

    text = re.sub(r"(\d{4})년 ?(\d{1,2})월 ?(\d{1,2})일", r"\1. \2. \3.", text)
    text = re.sub(r"(?:(오전|아침|새벽|오후|저녁) ?)?(?<!\d)(\d{1,2})시(?!간)(?: ?(\d{1,2})분)?", clock, text)
    text = re.sub(r"\. ?\(?([월화수목금토일])요일\)?", r".(\1)", text)
    return re.sub(r"(?<=\d일) ?\(?([월화수목금토일])요일\)?", r"(\1)", text)


def one_form(text: str) -> str:
    return dates(tidy(text))


def numbers(text: str) -> list[str]:
    return [n.replace(",", "") for n in NUMBER.findall(text)]


def lost(fact: Fact, sentence: str) -> str:
    """The word of the name without which the value says something else: "집행률", "한 달", "평균"."""
    if (last := fact.name.split("(")[0].split()[-1])[-1] in "률율" and last != "비율" and last not in sentence:
        return last
    for group in KEPT:
        word = next((w for w in group if w in fact.name), None)
        if word and not any(w in sentence for w in group):
            return word
    return ""


def problems(sentences: list[str], facts: list[Fact], title: str = "", ending: str = "다") -> list[str]:
    """Reasons to send a part back, in words the model can act on. Empty: accepted."""
    sentences = [one_form(s) for s in sentences]
    text = " ".join(sentences)
    if not text:
        return ["글이 비어 있다"]
    found = []
    if odd := re.findall(r"[\u3040-\u30ff\u4e00-\u9fff]", text):
        found.append(f"한글이 아닌 글자: {odd[0]}")
    if any(text.count(text[i:i + 15]) > 2 for i in range(0, len(text) - 15, 5)):
        found.append("같은 말이 되풀이된다")
    for s in sentences:
        if not re.search(rf"{ending}[.)]*$", s) or (ending == "다" and re.search(r"니다[.)]*$", s)):
            found.append(f"문장 끝을 '~한다', '~이다'로 맞춘다: {s}")
    known = {n for f in facts for n in numbers(one_form(f"{f.name} {f.value or ''}"))} | set(numbers(title))
    found += [f"사실 목록에 없는 숫자 {n}: {s}" for s in sentences for n in numbers(s) if n not in known]
    present = set(numbers(text))
    for f in facts:
        if f.value is None:
            continue  # code writes these (gap_sentence)
        wanted = set(numbers(one_form(f.value)))
        names = [] if wanted else [part.replace(" ", "") for part in re.split(r"[,·]", f.value)]  # "A와 B" is "A, B"
        if not wanted <= present or any(name not in text.replace(" ", "") for name in names):
            found.append(f"빠진 사실: {f.name}: {f.value}")
        for s in (s for s in sentences if wanted and wanted <= set(numbers(s))):
            if any(word in s for word in f.not_with) and not any(word in s for word in f.told_by):
                found.append(f"{f.name}의 값인데 다른 것으로 썼다: {s}")
            elif word := lost(f, s):
                found.append(f"'{f.name}: {f.value}'인데 '{word}'이라는 말이 없다: {s}")
    return found


def gap_sentence(fact: Fact) -> str:
    return f"{fact.name}: {fact.shown()}"
```

- `ending` is the kind's: "다" for a report ("한다", "이다"), "니다" for a letter. Other questions of style are no
  reason to send a part back.
- `KEPT` holds the words found so far. A word whose loss turned a right figure into a wrong sentence joins it,
  with a test.
- A date the person wants as `2027년 3월 2일` is written so by `docgen/forms.py` at the end. Checks compare one form.
- The kind adds its own lines to `RULES`: the ending, and the tense ("이미 끝난 일을 알리는 문서이므로 지난 일로 쓴다").
- `told_by` is for facts of the same kind only: two years, two stages, national and local funds.

## 3. Writing a part

`docgen/writing.py`:

```python
import json
import re
from collections.abc import Callable

from .facts import Fact, gap_sentence, one_form, problems

RULES = (
    "너는 공공기관 보고서의 문장을 쓰는 담당자다. 아래 사실만 쓰고, 없는 숫자나 사실을 만들지 않는다. "
    "숫자와 날짜는 주어진 값 그대로 옮긴다. 사실을 하나씩 늘어놓지 말고 이유와 순서가 드러나게 이어 쓴다. "
    "문장은 '~한다', '~이다'로 끝낸다. 번호, 글머리표, 서식은 쓰지 않는다."
)
LOOK = (
    "너는 보고서를 검토하는 사람이다. 문장이 말하는 것을 사실과 하나씩 견준다. 사실의 뜻을 바꾸었거나, 사실에 없는 "
    "원인·관계·평가를 덧붙였으면 틀린 문장이다. 말투만 다르거나 일부 사실만 말한 문장은 맞는 문장이다."
)
Ask = Callable[[str, str, int], list[str]]  # (instructions, request, most sentences) -> sentences; raises on a bad answer
Look = Callable[[str, str, int], str]  # (instructions, request, number of sentences) -> the answer's text


def schema(most: int) -> dict:
    items = {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": most}
    return {"type": "object", "properties": {"sentences": items}, "required": ["sentences"], "additionalProperties": False}


def parse(answer: str) -> list[str]:
    items = json.loads(answer)["sentences"]
    if not items or not all(isinstance(s, str) and s.strip() for s in items):
        raise ValueError("empty")
    return items


def apart(text: str) -> list[str]:
    """One sentence each: numbering, marks and the second look all go by the sentence."""
    return re.split(r"(?<=[가-힣]다\.) (?=\S)", text)


def request(title: str, done: dict[str, list[str]], part: str, facts: list[Fact]) -> str:
    """What is the same for every part stands first."""
    finished = "\n".join(f"- {name}: {' '.join(text)[:90]}" for name, text in done.items()) or "- 없음"
    given = "\n".join(f"- {f.name}: {f.value}" for f in facts)
    return (f"문서 제목: {title}\n\n이미 쓴 부분(되풀이하지 않는다):\n{finished}\n\n"
            f"지금 쓸 부분: {part}\n이 부분의 사실:\n{given}\n\n위 사실을 모두 넣어 '{part}'의 본문 문장만 쓴다. "
            "제목이나 부분 이름은 쓰지 않는다.")


def write(ask: Ask, title: str, done: dict, part: str, facts: list[Fact], repeats: int = 2,
          most_facts: int = 8) -> tuple[list[str], str]:
    """Sentences and how they came about: "model", "halves" or "code"."""
    known = [f for f in facts if f.value is not None]
    gaps = [gap_sentence(f) for f in facts if f.value is None]
    if not known:
        return gaps, "code"
    if len(known) <= most_facts:
        text = _try(ask, title, done, part, known, repeats)
        if text:
            return text + gaps, "model"
    if len(known) > 1:
        half = (len(known) + 1) // 2
        text, ways = [], set()
        for some in (known[:half], known[half:]):
            piece, way = write(ask, title, {**done, **({part: text} if text else {})}, part, some, repeats=0,
                               most_facts=most_facts)
            text += piece
            ways.add(way)
        return text + gaps, "code" if "code" in ways else "halves"
    return [f"{known[0].name}: {known[0].value}", *gaps], "code"


def _try(ask, title, done, part, facts, repeats) -> list[str] | None:
    asked = request(title, done, part, facts)
    again, before = "", None
    for _ in range(repeats + 1):
        try:
            got = ask(RULES, asked + again, min(5, len(facts) + 1))
            text = [one for s in got for one in apart(one_form(s).removeprefix(f"{part}: "))]
        except OSError:
            return None  # too late (TimeoutError) or no server: the same call again would end the same
        except (ValueError, KeyError, TypeError):
            again = ""
            continue
        wrong = problems(text, facts, title)
        if not wrong:
            return text
        if text == before:
            return None  # it would answer the same again
        before = text
        again = "\n\n먼저 쓴 글:\n" + "\n".join(text) + "\n\n고칠 것:\n- " + "\n- ".join(wrong)
    return None


def look_schema(count: int) -> dict:
    """The comparison stands before the verdict: the model decides after it has compared."""
    item = {"type": "object", "properties": {"compare": {"type": "string", "maxLength": 90},
                                             "verdict": {"type": "string", "enum": ["맞음", "틀림"]}},
            "required": ["compare", "verdict"], "additionalProperties": False}
    items = {"type": "array", "items": item, "minItems": count, "maxItems": count}
    return {"type": "object", "properties": {"sentences": items}, "required": ["sentences"], "additionalProperties": False}


def doubts(look: Look, title: str, facts: list[Fact], sentences: list[str]) -> dict[int, str] | None:
    """Sentences whose meaning a second look doubts, with its reason. They are marked, not changed. None: not looked at."""
    given = "\n".join(f"- {f.name}: {f.value}" for f in facts if f.value is not None)
    numbered = "\n".join(f"{i}. {s}" for i, s in enumerate(sentences, 1))
    asked = (f"문서 제목: {title}\n\n사실:\n{given}\n\n문장:\n{numbered}\n\n"
             "문장마다 차례대로, 말하는 것과 사실을 짧게 견준 뒤 판정한다.")
    try:
        seen = json.loads(look(LOOK, asked, len(sentences)))["sentences"]
        if len(seen) != len(sentences):
            return None
        return {i: one["compare"] for i, one in enumerate(seen) if one["verdict"] == "틀림"}
    except (OSError, ValueError, KeyError, TypeError):
        return None
```

- `doubts` runs after `write`, on the sentences the model wrote, with `look_schema(count)` and about 120 tokens
  a sentence. Its sentences get a mark and its reason on the review screen. It does not see what a fact's
  unclear name hides.
- From G3 each item of the schema becomes `{"text", "from"}`, `from` holding the numbers of the facts it rests
  on, and code adds every fact whose value stands in the sentence (rule §4.5).
- The result `"code"` is shown to the person as "written without the model". It is right but plain.
- Tables, date lines and lists come from the facts by code and are not asked for here.
- Limits on time and length are `ask`'s: it raises `TimeoutError` when the recorded time passes, `ValueError` for an
  answer that was cut off (finish reason other than `stop`).

## 4. From notes to facts

The model fills in the kind's own list of names, passage by passage. Asked freely for "all facts", the small
models ran on until the limit. `docgen/material.py`:

```python
import json
import re
from collections.abc import Callable
from dataclasses import dataclass

from .facts import NUMBER, numbers, one_form

COUNT = re.compile(r"(?:한|두|세|네|다섯|여섯|일곱|여덟|아홉|열) ?(?:번|회|차례|개|명|곳|건|달|주|해)")
READ = (
    "글에서 보고서에 쓸 값을 찾아 옮기는 일을 한다. 목록에 있는 이름의 값만 찾고, 값은 글에 적힌 그대로 옮긴다('한 번'은 '한 번'). "
    "글에 없거나 아직 정하지 않았다고 한 것은 적지 않는다. 취소되거나 바뀌기 전의 값, "
    "지난해나 다른 곳의 값은 그 이름이 아니면 적지 않는다."
)


@dataclass(frozen=True)
class Want:
    """One line of a kind's definition: what a part needs."""
    part: str
    name: str
    figure: bool = True  # the value holds a number
    required: bool = True
    told_by: tuple[str, ...] = ()
    not_with: tuple[str, ...] = ()


def read_schema(names: list[str]) -> dict:
    item = {"type": "object", "properties": {"name": {"type": "string", "enum": names},
                                             "value": {"type": "string", "maxLength": 80}},
            "required": ["name", "value"], "additionalProperties": False}
    items = {"type": "array", "items": item, "maxItems": len(names)}
    return {"type": "object", "properties": {"found": items}, "required": ["found"], "additionalProperties": False}


def plain(text: str) -> str:
    return re.sub(r"[\s,.~()·]", "", one_form(text))


@dataclass(frozen=True)
class Seen:
    value: str
    passage: int  # its number in passages(notes): the screen shows and marks it there


def passages(notes: str) -> list[str]:
    return [p for p in notes.split("\n") if p.strip()]


def stands_in(value: str, passage: str, figure: bool) -> bool:
    """Copied, not made up. "A과, B과" may stand as "A과랑 B과". A figure may be a word: "한 번"."""
    pieces = [plain(p) for p in re.split(r",\s+|·", value)]
    return all(p and p in plain(passage) for p in pieces) and (not figure or bool(NUMBER.search(value) or COUNT.search(value)))


def taken(value: str, name: str, found: dict[str, list[Seen]]) -> bool:
    """Asked again for an empty name, a model reaches for a value that belongs to another one."""
    mine = plain(value)
    others = [plain(s.value) for other, seen in found.items() if other != name for s in seen]
    return any(mine in other or other in mine for other in others)


def collect(look: Callable[[str, str, int], str], title: str, wants: list[Want],
            notes: str) -> tuple[dict[str, list[Seen]], list[int]]:
    """Values found for each name with their passage, and the numbers of passages that could not be read.

    Names left empty are asked once more, by themselves. Still no value: a gap. Two values: the person chooses.
    """
    found: dict[str, list[Seen]] = {w.name: [] for w in wants}
    unread = set()
    for again in (False, True):
        left = {w.name: w.figure for w in wants if not found[w.name]}
        if not left:
            break
        asked = f"문서 제목: {title}\n\n찾을 이름:\n" + "\n".join(f"- {n}" for n in left) + "\n\n글:\n"
        for number, passage in enumerate(passages(notes)):
            try:
                items = json.loads(look(READ, asked + passage, len(left)))["found"]
            except (OSError, ValueError, KeyError, TypeError):
                unread.add(number)
                continue
            unread.discard(number)
            for one in items:
                name, value = one["name"], one["value"].strip()
                if (name in left and stands_in(value, passage, left[name]) and not (again and taken(value, name, found))
                        and all(plain(value) != plain(old.value) for old in found[name])):
                    found[name].append(Seen(value, number))
    return found, sorted(unread)


def unused(title: str, notes: str, found: dict[str, list[Seen]]) -> list[tuple[int, str, list[str]]]:
    """Sentences with a figure that no value took, and those figures: what the model left out, found without a model."""
    used = set(numbers(one_form(" ".join([title, *found, *(s.value for seen in found.values() for s in seen)]))))
    left = []
    for number, passage in enumerate(passages(notes)):
        for sentence in re.split(r"(?<=[가-힣)%]\.) ", passage):
            if over := [n for n in numbers(one_form(sentence)) if n not in used]:
                left.append((number, sentence.strip(), over))
    return left


def marks(value: str, passage: str) -> list[tuple[int, int]]:
    """Where the value stands in the passage, for the screen to mark. Not inside a longer number."""
    found = []
    for piece in re.split(r",\s+|·", value):
        letters = [re.escape(c) for c in re.sub(r"[\s,.~()·]", "", piece)]
        if letters and (m := re.search(r"(?<![\d,.])" + r"[\s,.~()·]*".join(letters) + r"(?!\d)", passage)):
            found.append(m.span())
    return found
```

- `Want` lines are the kind's definition; `Fact`s are made from them once the person has confirmed the values.
  `look`'s longest output is about 40 tokens a name and 60 more.
- The screen has the list on one side and the notes on the other. Choosing a value scrolls to
  `passages(notes)[seen.passage]` and colours `marks(seen.value, that passage)`. First come empty names, names
  with two values and `unread` passages, then the sentences of `unused(title, notes, found)` under "Not used":
  the person sees there what the model left out, or gives it to a name.
- A date without its year ("10월 17일 토요일") is completed here.
- The review of the draft uses the same: the facts whose figures stand in the chosen sentence, each with its
  passage marked. Keep the `Seen` of a confirmed value with its fact.
- A kind without a list: the model proposes names first, the person edits them, then the same call runs.
- Longer than about 500 characters without a line break: cut at a sentence end.

## 5. What was seen with small models

Qwen3.5 4B, Gemma 4 E4B and Qwen3.5 9B, 4-bit, six made-up reports of 13 to 19 facts, read by an AI and not by an
official. Examples, not a statistic; a project's own documents decide.

- **One call for the whole document, from the same facts.** Gemma: figures right, gaps marked with a wrong name.
  4B: none of six usable (a sentence repeated eight times, half the facts missing, an invented total of
  4,980만원).
- **Part by part with the checks by code.** Every figure right and every gap marked in every document. 4B still
  wrote right figures in wrong sentences: "일평균 1,340건" for a monthly average, "전체 예산의 94.5%" for a rate. `lost`
  came from these.
- **The look at the meaning.** On 18 sentences chosen for the purpose, 8 of them wrong, Gemma found 7 and
  doubted no right one; 4B found 5 and doubted 2. On 30 new sentences, 14 of them wrong, Gemma found all 14 and
  doubted one right one. A second question, for words that are not in the facts, found nothing more and took
  half as long again: one look is enough. In whole documents it found invented causes ("야외 행사 취소가 자료 구입비 집행률에
  영향") and 1,427명 called those who finished. It misses some: 9B passed its own "삶의 질을 향상시키고" and "준공 예정일까지 완료되지
  못해".
- **Unclear names.** "지난 대회 참여: 1,196명" became "참가자 중 지난 대회에 참여한 인원" in every run of Gemma. Named "지난해 제7회 대회
  참여", it did not. "업무 편람 쪽수: 84쪽" became "84쪽을 참고한다"; "업무 편람 분량: 모두 84쪽" came out right.
- **Tense.** A report on a finished event said "개최된다" until its kind added the line about the past to `RULES`.
- `{F3}` slots with digits forbidden: "243건년 고장 신고", "45명 명", and once a whole part of nonsense.
- "주어진 것만 쓴다" alone gives a dry list. The sentence in `RULES` about reasons and order is there for that. What it
  adds beyond the facts is marked by the look.
- Time on four cores for a page and a half: 1 to 2 minutes of writing and 1.5 to 2.5 of looking with Gemma, 2 to
  5 and 2 with 4B, 2 to 6 and 3 to 4 with 9B, which wrote no better than Gemma. Show the part being written.
- **Notes to facts**, Gemma, four made-up memos with other years', other towns' and dropped values among them.
  One pass: 56 of 61 values right, two empty. With the second pass for empty names and values in words: 59 of
  61, none empty; one lacked its year, one was cut short and its rest stood under "Not used". Without `taken`,
  the second pass put the date of this event under "next event", which the notes leave open. Two minutes per
  memo.
- **A small app built from these skills** (notes, facts, draft, review, HWPX, packaged) showed what the parts
  alone had not: "아침 9시" in a fact against "09:00" in a sentence cost two minutes of refused answers, a stopped
  server ended the run, and three sentences came as one item. The code above has the repairs.

## 6. From earlier years' documents

The readers and `side_by_side` come from skill `rag-documents`. `docgen/earlier.py`:

```python
"""This year's document from earlier years' ones: what must not be carried over unseen, and what the years say."""

import re
from dataclasses import dataclass

from .facts import Fact

VALUE = re.compile(
    r"(?:(?:19|20)\d{2}|['‘’]\d{2})(?:년도?|학년도)?(?:[.\s]*\d{1,2}(?:월|\.)(?:\s*\d{1,2}(?:일|\.))?)?"  # a year, a date
    r"|\d{1,2}:\d{2}|\d{2,4}-\d{3,4}-\d{4}"  # a time, a telephone number
    r"|(?:[△▲]|(?<!\S)-)?\d[\d,]*(?:\.\d+)?\s?(?:[십백천만억조]*\s?원|%p?|[십백천만억]*(?:개월|시간|명|건|개|회|월|일|시|분|층|대|곳|쪽|부|㎡|km|kWh)|[십백천만억조]+)?"
    r"|재작년|작년|지난해|전년도?|올해|금년도?|내년도?|차년도"
)
FIXED = re.compile(r"제\s?\d+\s?(?:조|항|호|장|절|편)(?:의\s?\d+)?|^\s*\d{1,2}[.)]\s")  # law articles, item numbers
PERSON = re.compile(r"담당|성명|이름|직위|연락처|전화|부서|책임자|작성자|주소|업체|장소")


@dataclass(frozen=True)
class Place:
    part: str  # the heading, or "row | column" of a table cell
    sentence: int
    start: int
    old: str  # "317건"; for a cell that names a person or place, all of it


def places(parts: dict[str, list[str]]) -> list[Place]:
    """Every year, date, figure, person and "last year" of the earlier document, in order."""
    found = []
    for part, sentences in parts.items():
        for n, text in enumerate(sentences):
            if " | " in part and PERSON.search(part) and text.strip():
                found.append(Place(part, n, 0, text))
                continue
            fixed = [m.span() for m in FIXED.finditer(text)]
            found += [
                Place(part, n, m.start(), m[0].rstrip())
                for m in VALUE.finditer(text)
                if not any(a <= m.start() < b for a, b in fixed)
            ]
    return found


def carried(parts: dict[str, list[str]], answers: dict[Place, str]) -> dict[str, list[str]]:
    """The draft: each place gets the answered value (the old one too, when the person said it stays), else a mark."""
    draft = {part: list(sentences) for part, sentences in parts.items()}
    for place in reversed(places(parts)):  # from the end, so that earlier positions stay right
        text = draft[place.part][place.sentence]
        new = answers.get(place) or f"[확인 필요: 지난 값 {place.old}]"
        draft[place.part][place.sentence] = text[: place.start] + new + text[place.start + len(place.old) :]
    return draft


def year_facts(line, before: str, after: str) -> list[Fact]:
    """Facts for a report of differences from one `Line` of `side_by_side`: both values, then the change by code."""
    name = line.name.replace(" | ", " ")
    facts = [
        Fact(f"{line.name}/{y}", f"{y}년 {name}", line.values[y], (y,), (other,))
        for y, other in ((before, after), (after, before))
        if y in line.values
    ]
    if len(facts) < 2:
        gone = before in line.values
        return [*facts, Fact(f"{line.name}/has", f"{after}년 {name}", "없어짐" if gone else "새로 생김")]
    sign = r"([△▲-]?)\s*(\d[\d,]*(?:\.\d+)?)\s*(\S*)"
    old, new = (re.fullmatch(sign, line.values[y].strip()) for y in (before, after))
    if old and new and old[3] == new[3]:
        a, b = (float(m[2].replace(",", "")) * (-1 if m[1] else 1) for m in (old, new))
        if step := round(b - a, 6):
            up, down = ("늘", "증가", "높"), ("줄", "감소", "낮")
            unit = old[3] + "p" if old[3] == "%" else old[3]
            words = (up, down) if step > 0 else (down, up)
            facts.append(
                Fact(
                    f"{line.name}/step",
                    f"{name} {'증가' if step > 0 else '감소'}분",
                    f"{abs(step):,.10g}{unit}",
                    *words,
                )
            )
    return facts
```

**This year's from last year's**

1. Read the old document. Its parts are a dictionary: heading → sentences, and "row | column" → one cell.
2. Show `places(parts)` as a list: the sentence, the old value, a field for the new one, "stays" and "apply to all with this value".
   With a search in the app, the search proposes values and corrected sentences, each with its passage. Nothing is filled in before the person accepts it.
3. `carried(parts, answers)` writes the draft. No model is needed for it. What was not answered carries a mark, so finalising is refused (§4.9).
   Particles after a new value: `docgen/forms.py`.
4. A part the person wants written anew goes through §3 with this year's facts. Last year's values are not among them; one that is
   needed for a comparison is a fact named with its year and with `told_by` and `not_with`.
5. A name in a running sentence is not found by code: the list ends with the line "Check the names of people and places yourself".

**A report of differences**

1. `side_by_side` over the documents, oldest first. Lines with `ask` are confirmed or separated by the person.
2. `year_facts(line, "2025", "2026")` for each line that changed; the table of the report is made of them by code.
3. One call of §3 per table row or section, with those facts. The model gets no other year's text and gives no reason for a change
   that no document states.

**This year's from the last years alone**

1. `side_by_side` shows which rows and sections every year holds. Ask about those that came or went.
2. The newest document goes through `carried` with no answers but what the person gave: each figure of the new year is a mark.
3. Beside each mark show the values of all years. A continued trend (last value plus the mean yearly step) is calculated by code, labelled
   "추세로 계산한 값", and is offered only from three years on.

Tests, `tests/test_earlier.py`:

```python
from <app>.adapters.parsers.compare import Line
from docgen.earlier import carried, places, year_facts
from docgen.facts import problems

PLAN = {
    "추진 배경": ["「전자정부법」 제12조의2에 따라 추진한다.", "2025년 고장 신고는 317건으로 전년보다 21.5% 늘었다."],
    "추진 계획": ["1) 2025. 3. 2.부터 직원 45명에게 교육한다.", "주민이 쉽게 쓰는 누리집을 만든다."],
    "정보화 교육 | 예산": ["4,980만원"],
    "총괄 | 담당자": ["김가상"],
}


def test_nothing_of_last_year_is_carried_over_unseen():
    olds = [p.old for p in places(PLAN)]
    assert olds == ["2025년", "317건", "전년", "21.5%", "2025. 3. 2.", "45명", "4,980만원", "김가상"]
    draft = carried(PLAN, {})
    text = str(draft)
    assert text.count("[확인 필요") == 8
    assert draft["추진 배경"][0] == PLAN["추진 배경"][0]  # the law's article is no figure of last year
    assert draft["추진 계획"][1] == PLAN["추진 계획"][1]
    assert draft["정보화 교육 | 예산"] == ["[확인 필요: 지난 값 4,980만원]"]


def test_answers_take_their_own_place_only():
    first, second, *_ = places({"가": ["45명 중 45명이 마쳤다."]})
    assert carried({"가": ["45명 중 45명이 마쳤다."]}, {second: "40명"}) == {"가": ["[확인 필요: 지난 값 45명] 중 40명이 마쳤다."]}


def test_differences_become_facts_that_catch_a_wrong_direction():
    line = Line("정보화 교육 | 예산", {"2024": "120백만원", "2025": "90백만원"})
    facts = year_facts(line, "2024", "2025")
    assert [f.value for f in facts] == ["120백만원", "90백만원", "30백만원"]
    good = "정보화 교육 예산은 2024년 120백만원에서 2025년 90백만원으로 30백만원 줄었다."
    assert problems([good], facts) == []
    assert problems([good.replace("줄었다", "늘었다")], facts)
    assert problems([good.replace("30백만원 줄", "40백만원 줄")], facts)


def test_a_row_that_came_or_went():
    assert year_facts(Line("드론 | 예산", {"2025": "9백만원"}), "2024", "2025")[-1].value == "새로 생김"
    assert year_facts(Line("드론 | 예산", {"2024": "9백만원"}), "2024", "2025")[-1].value == "없어짐"
```
