---
name: docgen-writing
description: Have a small local model write a document part by part under module-docgen — facts per part, a small schema, numbers held against the facts, the steps after a bad answer (again with reasons, halves, code), and sentences for missing values. Use when stage G2 of a document-writing app starts; when editing docgen/facts.py, docgen/writing.py or a writing prompt; or when a local model returns empty, cut-off or late answers, invents or swaps figures, leaves facts out, repeats itself between parts, or drops the "[확인 필요: …]" mark.
---

# docgen-writing

Procedures for `rules/module-docgen.md` §4.3 and §4.4. The rules stay there. The code was run with three small models
on a processor without a graphics card (4 cores), with made-up material; numbers in §4.

## 1. Order of work

1. The kind's definition says which facts belong to which part, which are required, and for facts that look alike the
   words that tell them apart (`told_by`, `not_with`).
2. `docgen/facts.py` and its tests, without a model.
3. `docgen/writing.py` with stand-ins that answer empty, cut off, late, with a wrong figure, with one fact only. A
   document must come out each time.
4. The adapter behind `ask`: the request of `module-ai-api.md` with `schema(most)`, a longest output of about 60
   tokens a sentence and 60 more, and the model's thinking switched off where it has that
   (`chat_template_kwargs: {"enable_thinking": false}` on llama.cpp for Qwen; other servers and models differ,
   so look at an answer).
5. One real document, read together with the human.

## 2. Facts and checks

`docgen/facts.py`:

```python
import re
from dataclasses import dataclass

NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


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
    units = "년|월|일|개|명|건|원|억|만|천|회|시간|분|층|단계|차|호|부|쪽|kWh|km|%"
    text = re.sub(rf"(?<=\d) (?={units})", "", text)
    return re.sub(r"\s+", " ", re.sub(r" (?=[.,%)])", "", text)).strip()


def dates(text: str) -> str:
    """One form for dates and times: 2027년 3월 2일 -> 2027. 3. 2., 오후 2시 -> 14:00."""
    def clock(m: re.Match) -> str:
        hour = int(m[2]) % 12 + (12 if m[1] == "오후" else 0) if m[1] else int(m[2])
        return f"{hour:02}:{int(m[3] or 0):02}"

    text = re.sub(r"(\d{4})년 ?(\d{1,2})월 ?(\d{1,2})일", r"\1. \2. \3.", text)
    text = re.sub(r"(?:(오전|오후) ?)?(?<!\d)(\d{1,2})시(?!간)(?: ?(\d{1,2})분)?", clock, text)
    return re.sub(r"\. ?\(?([월화수목금토일])요일\)?", r".(\1)", text)


def numbers(text: str) -> list[str]:
    return [n.replace(",", "") for n in NUMBER.findall(text)]


def problems(sentences: list[str], facts: list[Fact], title: str = "") -> list[str]:
    """Reasons to send a part back, in words the model can act on. Empty: accepted."""
    sentences = [dates(tidy(s)) for s in sentences]
    text = " ".join(sentences)
    if not text:
        return ["글이 비어 있다"]
    found = []
    if odd := re.findall(r"[\u3040-\u30ff\u4e00-\u9fff]", text):
        found.append(f"한글이 아닌 글자: {odd[0]}")
    if any(text.count(text[i:i + 15]) > 2 for i in range(0, len(text) - 15, 5)):
        found.append("같은 말이 되풀이된다")
    known = {n for f in facts for n in numbers(f"{f.name} {f.value or ''}")} | set(numbers(title))
    found += [f"사실 목록에 없는 숫자 {n}: {s}" for s in sentences for n in numbers(s) if n not in known]
    present = set(numbers(text))
    for f in facts:
        if f.value is None:
            continue  # code writes these (gap_sentence)
        wanted = set(numbers(f.value))
        names = [] if wanted else [part.replace(" ", "") for part in re.split(r"[,·]", f.value)]  # "A와 B" is "A, B"
        if not wanted <= present or any(name not in text.replace(" ", "") for name in names):
            found.append(f"빠진 사실: {f.name}: {f.value}")
        elif wanted and f.told_by:
            for s in (s for s in sentences if wanted <= set(numbers(s))):
                if any(word in s for word in f.not_with) and not any(word in s for word in f.told_by):
                    found.append(f"{f.name}의 값인데 다른 것으로 썼다: {s}")
    return found


def gap_sentence(fact: Fact) -> str:
    return f"{fact.name}: {fact.shown()}"
```

- Style is not a reason to send a part back: two sentence endings in one document are put right by a call for the
  sentences concerned, or shown to the person.
- A date the person wants as `2027년 3월 2일` is written so by `docgen/forms.py` at the end. Checks compare one form.
- `told_by` is for facts of the same kind only: two years, two stages, national and local funds.

## 3. Writing a part

`docgen/writing.py`:

```python
import json
from collections.abc import Callable

from .facts import Fact, dates, gap_sentence, problems, tidy

RULES = (
    "너는 공공기관 보고서의 문장을 쓰는 담당자다. 아래 사실만 쓰고, 없는 숫자나 사실을 만들지 않는다. "
    "숫자와 날짜는 주어진 값 그대로 옮긴다. 사실을 하나씩 늘어놓지 말고 이유와 순서가 드러나게 이어 쓴다. "
    "문장은 '~한다', '~이다'로 끝낸다. 번호, 글머리표, 서식은 쓰지 않는다."
)
Ask = Callable[[str, str, int], list[str]]  # (instructions, request, most sentences) -> sentences; raises on a bad answer


def schema(most: int) -> dict:
    items = {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": most}
    return {"type": "object", "properties": {"sentences": items}, "required": ["sentences"], "additionalProperties": False}


def parse(answer: str) -> list[str]:
    items = json.loads(answer)["sentences"]
    if not items or not all(isinstance(s, str) and s.strip() for s in items):
        raise ValueError("empty")
    return items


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
            text = [dates(tidy(s)).removeprefix(f"{part}: ") for s in ask(RULES, asked + again, min(5, len(facts) + 1))]
        except TimeoutError:
            return None  # the same size again takes as long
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
```

- From G3 each item of the schema becomes `{"text", "from"}`, `from` holding the numbers of the facts it rests
  on, and code adds every fact whose value stands in the sentence (rule §4.5).
- The result `"code"` is shown to the person as "written without the model". It is right but plain.
- Tables, date lines and lists come from the facts by code and are not asked for here.
- Material from notes or files becomes facts first: one passage per call, schema `{"facts": [{"name",
  "value"}]}`, each value looked up in the passage by code, then the person strikes out what does not belong.
- Limits on time and length are `ask`'s: it raises `TimeoutError` when the recorded time passes, `ValueError` for an
  answer that was cut off (finish reason other than `stop`).

## 4. What was seen with small models

Qwen3.5 4B and 9B and Gemma 4 E4B, 4-bit, with two made-up reports of 13 and 17 facts. One or two runs each: a
direction, not a statistic.

- The whole document in one call: facts left out, sentences repeated in two parts, "2025년 신고는 74건 늘었다" with the
  figure of 2026. From raw notes: 7 to 12 figures that did not belong. Part by part with the checks above: every
  fact right in every document, after 0 to 4 repeats.
- `{F3}` slots with digits forbidden: "243건년 고장 신고", "45명 명", and once a whole part of nonsense.
- Missing values left to the model: the mark dropped, or "[확인 필요: 이름]".
- "주어진 것만 쓴다" alone gives a dry list. The sentence in `RULES` about reasons and order is there for that;
  sentences that add a reason or an effect the facts do not hold are marked for the person (rule §4.5), not
  forbidden.
- A page and a half took one to three and a half minutes on four cores. Show the part being written.
