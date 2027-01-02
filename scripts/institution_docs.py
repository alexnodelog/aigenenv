"""기관 도입 산출물을 만든다.

    uv run .aigenenv/scripts/institution_docs.py fill <도입 폴더> --models app.models:Base --app app.main:app --archetype web-python --db "PostgreSQL 18"
    uv run .aigenenv/scripts/institution_docs.py check <도입 폴더>
    uv run .aigenenv/scripts/institution_docs.py bundle <도입 폴더>

fill: 양식을 복사하고 표를 채운다. 사람 말로 쓸 곳(<!-- 씀: -->)은 남겨 둔다. 이미 있는 문서는 표만 새로 채운다.
check: 덜 쓴 곳, 확인 안 된 곳, 기관이 채울 곳을 센다. 덜 쓴 곳이 있으면 1로 끝난다.
bundle: 넘길 파일의 SHA-256 목록을 만든다.
"""

import argparse
import csv
import hashlib
import importlib
import json
import re
import shutil
import subprocess
import sys
import tomllib
import xml.etree.ElementTree as ElementTree
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent / "institution"
MARK = re.compile(r"<!-- (표|그림|값|코드): (\w+) -->")
DONE = re.compile(r"<!-- 채움: (표|그림|값|코드) (\w+) -->.*?<!-- 끝 -->", re.S)
WRITE = re.compile(r"<!-- 씀: .*? -->", re.S)
ASK = re.compile(r"\[기관: ([^\]]+)\]")
NOT_CHECKED = "확인 안 됨"
REQUIREMENT = re.compile(r"(?<![A-Za-z0-9])R\d+(?![0-9A-Za-z])")


def git(*arguments: str) -> str:
    done = subprocess.run(["git", "-c", "core.quotepath=off", *arguments], capture_output=True, text=True, encoding="utf-8", check=False)
    return done.stdout.strip("\n") if done.returncode == 0 else ""


def read(name: str) -> str:
    path = Path(name)
    return path.read_text(encoding="utf-8") if path.is_file() else ""


def section(text: str, heading: str) -> str:
    found = re.search(rf"^## {re.escape(heading)}\s*\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    return found[1].strip() if found else ""


def cell(value: object) -> str:
    return " ".join(str(value).split()).replace("|", "\\|") if value not in (None, "") else ""


def table(head: str, rows: list, empty: str) -> str:
    names = head.split("|")
    if not rows:
        return empty
    return "\n".join(["| " + " | ".join(names) + " |", "|" + "---|" * len(names), *("| " + " | ".join(cell(v) for v in row) + " |" for row in rows)])


def test_results() -> list[dict]:
    found = []
    for report in sorted(Path("results").glob("*.xml")):
        for case in ElementTree.parse(report).getroot().iter("testcase"):  # noqa: S314 - 이 프로젝트가 방금 만든 파일
            name = f"{case.get('classname', '')}.{case.get('name', '')}"
            state = "실패" if case.find("failure") is not None or case.find("error") is not None else "건너뜀" if case.find("skipped") is not None else "통과"
            found.append({"report": report.stem, "name": name, "needs": sorted(set(REQUIREMENT.findall(name.replace("_", " ")))), "state": state, "seconds": case.get("time", "")})
    return found


class Facts:
    """이름이 표 이름과 같은 메서드가 그 표를 만든다. 없는 이름은 '확인 안 됨'이 된다."""

    def __init__(self, asked: argparse.Namespace) -> None:
        self.asked = asked
        self.folder = Path(asked.folder)
        self.prd, self.plan, self.state = read("PRD.md"), read("PLAN.md"), read("state.md")
        self.given = tomllib.loads(read(str(self.folder / "기관-입력.toml")) or "")
        self.tables: list = []
        self.dialect = None
        if asked.models:
            module, name = asked.models.split(":")
            sys.path.insert(0, ".")
            self.tables = list(getattr(importlib.import_module(module), name).metadata.sorted_tables)
        self.paths = self._openapi() if asked.app else {}
        self.commits = [line.split("\x1f") for line in git("log", "--reverse", "--format=%h%x1f%ad%x1f%s%x1f%b%x1e", "--date=short").replace("\x1e\n", "\x1e").split("\x1e") if line]
        self.when = self._when()

    def _openapi(self) -> dict:
        module, name = self.asked.app.split(":")
        sys.path.insert(0, ".")
        return getattr(importlib.import_module(module), name).openapi()["paths"]

    def _when(self) -> set[str]:
        kind = self.asked.archetype
        found = {"always", *self.asked.also}
        web = kind in {"web-python", "web-ts", "web-api"}
        found |= {"web"} if web else set()
        found |= {"ui"} if kind != "agent-plugin" else set()
        found |= {"ui_web"} if web or kind == "web-static" else set()
        found |= {"mobile"} if kind == "mobile" else set()
        found |= {"db"} if self.tables else set()
        found |= {"pilot"} if "Pilot started:" in self.prd else set()
        found |= {"impact"} if "impact assessment:" in self.prd else set()
        found |= {"ai"} if re.search(r"^- AI: (?!no AI)", self.prd, re.M) else set()
        found |= {"personal"} if any(c.info.get("personal") for t in self.tables for c in t.columns) else set()
        return found

    # --- 요구사항 -------------------------------------------------------------

    def _requirements(self) -> list[tuple]:
        found = []
        for number, name, body in re.findall(r"^### (R\d+): (.+?)\n(.*?)(?=^###? |\Z)", self.prd, re.S | re.M):
            part = {k: " ".join(v.split()) for k, v in re.findall(r"^- (Acceptance|Limits and errors): (.*?)(?=^- |\Z)", body, re.S | re.M)}
            limit = part.get("Limits and errors", "")
            found.append((number, name.strip(), part.get("Acceptance", ""), "없음" if limit == "none" else limit))
        return found

    def _bullets(self, heading: str) -> list[str]:
        return [line[2:].strip() for line in section(self.prd, heading).splitlines() if line.startswith("- ")]

    def requirements(self) -> str:
        return table("번호|요구사항|수용 예시|한도와 오류", self._requirements(), "요구사항 없음")

    def requirements_short(self) -> str:
        return table("번호|기능", [r[:2] for r in self._requirements()], "요구사항 없음")

    def terms(self) -> str:
        return table("용어|뜻", [t.split(":", 1) for t in self._bullets("Terms") if ":" in t], "따로 정한 용어 없음")

    def constraints(self) -> str:
        said = {"Security level: production": "보안 수준: 운영(실제 업무 자료를 다루는 정식 서비스)", "Security level: verification": "보안 수준: 검증(본인과 주변 몇 명만 사용)",
                "institution adoption is possible": "기관 정식 서버로 도입할 수 있음"}
        rows = [said.get(line, line.replace("Pilot started:", "시범 운영 시작일:").replace("Personal information impact assessment:", "개인정보 영향평가:")
                         .replace("no AI feature", "AI 기능 없음")) for line in self._bullets("Constraints")]
        return table("번호|내용", list(enumerate(rows, 1)), "없음")

    def out_of_scope(self) -> str:
        said = {"later": "나중에", "not wanted": "하지 않음", "unanswered": "정하지 않음"}
        rows = []
        for line in self._bullets("Out of scope"):
            what, _, why = line.partition(" — ")
            kind, _, day = why.partition(", ")
            rows.append((what, said.get(kind, kind), day))
        return table("항목|구분|날짜", rows, "없음")

    def _tasks(self) -> list[dict]:
        found = []
        for name, body in re.findall(r"^### (\S+)\s*\n(.*?)(?=^###? |\Z)", section(self.plan, "Tasks") or self.plan, re.S | re.M):
            fields = dict(re.findall(r"^- ([a-z ]+): (.*)$", body, re.M))
            found.append({"id": name, "needs": REQUIREMENT.findall(fields.get("requirement", "")), "after": fields.get("blocked by", "none")})
        return found

    def _trace(self) -> list[tuple]:
        tasks, tests = self._tasks(), test_results()
        rows = []
        for number, name, *_ in self._requirements():
            mine = [t["id"] for t in tasks if number in t["needs"]]
            made = [c[0] for c in self.commits if (number in REQUIREMENT.findall(c[2] + c[3]) or any(t in c[2] + c[3] for t in mine)) and not c[2].startswith("docs")]
            seen = [t for t in tests if number in t["needs"]]
            ends = {t["state"] for t in seen}
            state = "시험 없음" if not seen else "실패" if "실패" in ends else "통과" if "통과" in ends else NOT_CHECKED
            rows.append((number, name, mine, made, [t["name"].split(".")[-1] for t in seen], state))
        return rows

    def trace(self) -> str:
        return table("번호|요구사항|작업|커밋|시험|결과", [(a, b, ", ".join(c), ", ".join(d), ", ".join(e), f) for a, b, c, d, e, f in self._trace()], "요구사항 없음")

    def trace_gaps(self) -> str:
        rows = [(r[0], "·".join(n for n, v in (("작업", r[2]), ("커밋", r[3]), ("시험", r[4])) if not v)) for r in self._trace() if not (r[2] and r[3] and r[4])]
        return table("번호|없는 것", rows, "모든 요구사항이 작업, 커밋, 시험으로 이어진다")

    def requirement_status(self) -> str:
        return table("번호|요구사항|시험 수|결과", [(a, b, len(e), f) for a, b, _, _, e, f in self._trace()], "요구사항 없음")

    def acceptance(self) -> str:
        tried = "해 봄" if re.search(r"^Status: passed", section(self.state, "Acceptance"), re.M) else NOT_CHECKED
        return table("번호|시나리오와 기대 결과|기관 결과|개발자 확인", [(r[0], r[2], "[기관 기록]", tried) for r in self._requirements()], "요구사항 없음")

    def prd_changes(self) -> str:
        rows = []
        for line in git("log", "--reverse", "--format=%h\x1f%ad\x1f%s", "--date=short", "--", "PRD.md").splitlines():
            commit, day, subject = line.split("\x1f")
            before = git("show", f"{commit}~1:PRD.md")
            now, old = (dict(re.findall(r"^### (R\d+): (.*?)(?=^###? |\Z)", t, re.S | re.M)) for t in (git("show", f"{commit}:PRD.md"), before))
            changed = [f"{k} 더함" for k in now if k not in old] + [f"{k} 뺌" for k in old if k not in now] + [f"{k} 고침" for k in now if k in old and now[k].strip() != old[k].strip()]
            rows.append((len(rows) + 1, day, commit, ", ".join(changed) or "요구사항 밖의 내용", subject))
        return table("번호|날짜|커밋|바뀐 요구사항|커밋 제목", rows, "기록 없음")

    # --- 개발 과정 ------------------------------------------------------------

    def wbs(self) -> str:
        rows = []
        for task in self._tasks():
            mine = [c for c in self.commits if task["id"] in c[2] + c[3] and not c[2].startswith("docs")]
            state = re.search(rf"^### {re.escape(task['id'])}\nStatus: (.*)$", self.state, re.M)
            before = "없음" if task["after"] == "none" else task["after"]
            done = {"merged": "합침", "done": "합침"}.get(state[1], state[1]) if state else NOT_CHECKED
            rows.append((task["id"], ", ".join(task["needs"]), before, mine[0][1] if mine else "", mine[-1][1] if mine else "", len(mine), done))
        return table("작업|요구사항|먼저 끝나야 하는 작업|첫 커밋|마지막 커밋|커밋 수|상태", rows, "계획 없음")

    def approvals(self) -> str:
        return table("문서|승인한 버전|날짜", [(a, b[:7], c) for a, b, c in re.findall(r"^- (\S+) @ ([0-9a-f]+) — (\S+)", self.state, re.M)], "기록 없음")

    def reviews(self) -> str:
        said = {"APPROVED": "승인", "check": "일반", "adversarial": "엄격"}
        rows = [(a, said.get(b, b), said.get(c, c)) for a, b, c in re.findall(r"^### (\S+)\n(?:(?!^###? ).*\n)*?Review: (\S+) @ \S+, (\w+)", self.state, re.M)]
        return table("작업|판정|검토 방식", rows, "기록 없음")

    def defects(self) -> str:
        rows = [(i, c[1], c[2].split(":", 1)[1].strip(), c[0], "고침") for i, c in enumerate((c for c in self.commits if re.match(r"fix(\(.*\))?!?:", c[2])), 1)]
        return table("번호|날짜|결함|고친 커밋|상태", rows, "고친 결함 기록 없음")

    def known_issues(self) -> str:
        return table("번호|내용", list(enumerate((line[2:] for line in read("known-issues.md").splitlines() if line.startswith("- ")), 1)), "남은 문제 없음")

    def incidents(self) -> str:
        rows = [[v.strip() for v in line.strip("|").split("|")] for line in read("incidents.md").splitlines() if re.match(r"\| \d{4}-", line)]
        return table("날짜|증상|원인|조치", rows, "기록된 장애 없음")

    def releases(self) -> str:
        rows = [line.split("\x1f") for line in git("for-each-ref", "refs/tags", "--sort=creatordate", "--format=%(refname:short)\x1f%(creatordate:short)\x1f%(objectname:short)").splitlines()]
        return table("버전|날짜|커밋", rows, "릴리스 없음")

    def source(self) -> str:
        tag = git("describe", "--tags", "--exact-match")
        return table("항목|내용", [("버전", tag or "태그 없음"), ("커밋", git("rev-parse", "HEAD")), ("파일 수", len(git("ls-files").splitlines())), ("커밋 수", len(self.commits))], "")

    def project(self) -> str:
        about = tomllib.loads(read("pyproject.toml") or "").get("project", {})
        days = [c[1] for c in self.commits]
        title = re.search(r"^# (.+)$", self.prd, re.M)
        return table("항목|내용", [("이름", title[1] if title else about.get("name", "")), ("버전", git("describe", "--tags", "--always")), ("개발 기간", f"{days[0]} ~ {days[-1]}" if days else ""),
                                ("요구사항 수", len(self._requirements())), ("작성한 날", date.today().isoformat())], "")

    def modules(self) -> str:
        rows = []
        for name in git("ls-files", "*.py").splitlines():
            if not name.startswith(("tests/", ".aigenenv/", "migrations/")):
                said = re.match(r'\s*"""(.*?)(?:\n\n|""")', read(name), re.S)
                rows.append((name, said[1] if said else "설명 없음"))
        return table("프로그램|하는 일", rows, NOT_CHECKED)

    def settings(self) -> str:
        rows = [(a, "[기관 기록]", b.strip()) for a, b in re.findall(r"^([A-Z][A-Z0-9_]*)=[^#\n]*(?:#(.*))?$", read(".env.example"), re.M)]
        return table("이름|값|설명", rows, "설정 없음")

    def endpoints(self) -> str:
        rows = [(m.upper(), path, about.get("summary", ""), ", ".join(p["name"] + ("" if p.get("required") else "(선택)") for p in about.get("parameters", [])))
                for path, ways in self.paths.items() for m, about in ways.items()]
        return table("방법|주소|기능|받는 값", rows, NOT_CHECKED)

    def stack(self) -> str:
        from importlib import metadata

        rows = []
        for need in tomllib.loads(read("pyproject.toml") or "").get("project", {}).get("dependencies", []):
            name = re.split(r"[<>=!~\[; ]", need)[0]
            try:
                about = metadata.metadata(name)
            except metadata.PackageNotFoundError:
                rows.append((name, NOT_CHECKED, NOT_CHECKED))
                continue
            kinds = [c.rsplit("::", 1)[1].strip() for c in about.get_all("Classifier") or [] if c.startswith("License ::")]
            said = about.get("License-Expression") or ", ".join(kinds) or (about.get("License") or "").splitlines()[0:1] or NOT_CHECKED
            rows.append((name, about["Version"], said if isinstance(said, str) else said[0]))
        return table("소프트웨어|버전|라이선스", rows, NOT_CHECKED)

    # --- 시험 ----------------------------------------------------------------

    def _summary(self, wanted: str) -> str:
        mine = [t["state"] for t in test_results() if (t["report"] == "unit") == (wanted == "unit")]
        return table("전체|통과|실패|건너뜀", [(len(mine), *(mine.count(s) for s in ("통과", "실패", "건너뜀")))] if mine else [], f"{NOT_CHECKED}: 시험 결과 파일이 없다")

    def _cases(self, wanted: str) -> str:
        rows = [(i, t["name"], ", ".join(t["needs"]), t["state"], t["seconds"]) for i, t in enumerate((t for t in test_results() if (t["report"] == "unit") == (wanted == "unit")), 1)]
        return table("번호|시험|요구사항|결과|시간(초)", rows, NOT_CHECKED)

    def tests_unit_summary(self) -> str:
        return self._summary("unit")

    def tests_unit(self) -> str:
        return self._cases("unit")

    def tests_integration_summary(self) -> str:
        return self._summary("integration")

    def tests_integration(self) -> str:
        return self._cases("integration")

    def check_summary(self) -> str:
        states = [t["state"] for t in test_results()]
        rows = [("자동 시험", f"{states.count('통과')}개 통과 / 전체 {len(states)}개" if states else NOT_CHECKED)]
        return table("검사|결과", rows, NOT_CHECKED)

    # --- DB ------------------------------------------------------------------

    @staticmethod
    def _said(comment: str | None) -> tuple[str, str]:
        name, _, about = (comment or "").partition(":")
        return name.strip(), about.strip()

    def _columns(self):
        for t in self.tables:
            for c in t.columns:
                yield t, c, *self._said(c.comment)

    def _length(self, c) -> str:
        return str(getattr(c.type, "length", None) or "")

    def _type(self, c) -> str:
        from sqlalchemy.dialects import postgresql

        return re.sub(r"\(\d+\)", "", c.type.compile(dialect=postgresql.dialect()))

    def _key(self, t, c) -> str:
        keys = ["PK"] if c.primary_key else []
        keys += ["AK"] if c.unique else []
        keys += ["FK"] if c.foreign_keys else []
        return ", ".join(keys)

    def _table_named(self, name: str) -> str:
        return next((self._said(t.comment)[0] for t in self.tables if t.name == name), "")

    def db_name(self) -> str:
        return self.asked.db_name or NOT_CHECKED

    def db_korean_name(self) -> str:
        title = re.search(r"^# (.+)$", self.prd, re.M)
        return f"{title[1]} DB" if title else NOT_CHECKED

    def db_product(self) -> str:
        return self.asked.db or NOT_CHECKED

    def db_definition(self) -> str:
        rows = [("기관명", "[기관: 기관명]"), ("부서명", "[기관: 부서명]"), ("관련 법령", "[기관: 관련 법령]"), ("한글 DB명", self.db_korean_name()), ("영문 DB명", self.db_name()),
                ("구축일자", (self.commits or [["", ""]])[-1][1]), ("DB 설명", ", ".join(self._said(t.comment)[0] for t in self.tables) + " 정보를 관리한다"),
                ("업무분류체계", "[기관: 업무분류체계]"), ("DBMS 정보", self.db_product()), ("운영체제정보", "[기관: 서버 운영체제]"), ("DB 형태", "정형")]
        return table("항목|내용", rows, "")

    def db_entities(self) -> str:
        rows = []
        for t in self.tables:
            name, about = self._said(t.comment)
            personal = " (개인정보 포함)" if any(c.info.get("personal") for c in t.columns) else ""
            rows.append((self.db_korean_name(), name or "한글명 없음", (about or "설명 없음") + personal, " + ".join(self._said(c.comment)[0] or c.name for c in t.primary_key), "없음"))
        return table("한글 DB명|엔터티명|엔터티 설명|주식별자|수퍼타입 엔터티명", rows, "")

    def db_attributes(self) -> str:
        rows = []
        for t, c, name, about in self._columns():
            other = next(iter(c.foreign_keys), None)
            kind = "설계형" if name.endswith(("코드", "번호")) else "기본형"
            rows.append((self._said(t.comment)[0], name or "한글명 없음", kind, "" if c.nullable else "필수", self._key(t, c),
                         self._table_named(other.column.table.name) if other else "", self._said(other.column.comment)[0] if other else "", about or "설명 없음"))
        return table("엔터티명|속성명|속성유형|필수입력여부|식별자 여부|참조 엔터티명|참조 속성명|속성설명", rows, "")

    def db_tables(self) -> str:
        rows = [(self.db_name(), "[기관 기록]", self._said(t.comment)[0] or "한글명 없음", t.name, "일반 테이블", self._said(t.comment)[0], self._said(t.comment)[1] or "설명 없음", "수시") for t in self.tables]
        return table("영문 DB명|테이블 소유자|한글 테이블명|영문 테이블명|테이블 유형|관련 엔터티명|테이블 설명|발생주기", rows, "")

    COLUMN_HEAD = "영문 테이블명|한글 컬럼명|영문 컬럼명|컬럼 설명|연관 엔터티명|연관 속성명|데이터 타입|데이터 길이|Null 허용|PK정보|AK정보|FK정보|제약조건|개인정보 여부|암호화 여부|공개/비공개 여부"

    def _column_rows(self) -> list[tuple]:
        rows, places = [], {}
        yes = {True: "Y", False: "N", None: NOT_CHECKED}
        for t, c, name, about in self._columns():
            places[t.name] = places.get(t.name, 0) + bool(c.primary_key)
            other = next(iter(c.foreign_keys), None)
            rules = [str(k.sqltext) for k in t.constraints if hasattr(k, "sqltext") and re.search(rf"\b{c.name}\b", str(k.sqltext))]
            rules += [f"기본값 {c.server_default.arg}"] if c.server_default is not None else []
            open_ = c.info.get("public")
            rows.append((t.name, name or "한글명 없음", c.name, about or "설명 없음", self._said(t.comment)[0], name, self._type(c), self._length(c), "Y" if c.nullable else "N",
                         f"PK{places[t.name]:02}" if c.primary_key else "", f"AK_{c.name}-01" if c.unique else "", f"{other.column.table.name}.{other.column.name}" if other else "",
                         "; ".join(rules), yes[c.info.get("personal")], yes[c.info.get("encrypted")],
                         NOT_CHECKED if open_ is None else "공개" if open_ else "비공개(개인정보)" if c.info.get("personal") else "비공개(내부 관리)"))
        return rows

    def db_columns(self) -> str:
        return table(self.COLUMN_HEAD, self._column_rows(), "")

    def personal_columns(self) -> str:
        return table("테이블|컬럼|설명|암호화", [(r[4], r[1], r[3], r[14]) for r in self._column_rows() if r[13] == "Y"], "개인정보로 표시된 컬럼 없음")

    def open_columns(self) -> str:
        return table("테이블|컬럼|설명", [(r[4], r[1], r[3]) for r in self._column_rows() if r[15] == "공개"], "공개로 표시된 컬럼 없음")

    def ddl(self) -> str:
        from sqlalchemy.dialects import postgresql
        from sqlalchemy.schema import CreateIndex, CreateTable

        parts = []
        for t in self.tables:
            parts += [str(CreateTable(t).compile(dialect=postgresql.dialect())).strip() + ";", *(str(CreateIndex(i).compile(dialect=postgresql.dialect())) + ";" for i in sorted(t.indexes, key=lambda i: i.name))]
        text = re.sub(r"[ \t]+\n", "\n", "\n\n".join(parts))
        (self.folder / "3-DB").mkdir(parents=True, exist_ok=True)
        (self.folder / "3-DB" / "DB_스키마_DDL.sql").write_text(text + "\n", encoding="utf-8")
        return f"```sql\n{text}\n```"

    def _rules(self) -> list[tuple]:
        rows = []
        for t in self.tables:
            name = self._said(t.comment)[0]
            for k in sorted(t.constraints, key=lambda k: (type(k).__name__, str(k.name))):
                kind = {"PrimaryKeyConstraint": "기본키", "ForeignKeyConstraint": "외래키", "UniqueConstraint": "중복 금지", "CheckConstraint": "값 확인"}.get(type(k).__name__, type(k).__name__)
                rows.append((name, kind, k.name or "", str(k.sqltext) if hasattr(k, "sqltext") else ", ".join(c.name for c in k.columns)))
        return rows

    def db_rules(self) -> str:
        return table("테이블|종류|이름|내용", self._rules(), "DB 제약 없음")

    def db_constraints(self) -> str:
        return table("테이블|종류|이름|내용", self._rules() + [(self._said(t.comment)[0], "색인", i.name, ", ".join(c.name for c in i.columns)) for t in self.tables for i in t.indexes], "없음")

    def db_objects(self) -> str:
        rows = [("테이블", t.name, self._said(t.comment)[0]) for t in self.tables] + [("색인", i.name, t.name) for t in self.tables for i in t.indexes]
        return table("종류|이름|설명 또는 테이블", rows, "없음")

    def model_checks(self) -> str:
        cols = list(self._columns())
        checks = [("테이블 한글명과 설명", len(self.tables), [t.name for t in self.tables if not all(self._said(t.comment))]),
                  ("컬럼 한글명과 설명", len(cols), [f"{t.name}.{c.name}" for t, c, a, b in cols if not (a and b)]),
                  ("개인정보·암호화·공개 여부", len(cols), [f"{t.name}.{c.name}" for t, c, *_ in cols if not {"personal", "encrypted", "public"} <= set(c.info)]),
                  ("기본키", len(self.tables), [t.name for t in self.tables if not len(t.primary_key)]),
                  ("같은 한글명의 자료형이 같은지", len({a for *_, a, _ in cols if a}), self._mixed())]
        return table("점검 항목|대상 수|어긋난 수|어긋난 것", [(a, n, len(bad), ", ".join(bad)) for a, n, bad in checks], "")

    def _mixed(self) -> list[str]:
        seen: dict[str, set] = {}
        for _, c, name, _ in self._columns():
            if name:
                seen.setdefault(name, set()).add((self._type(c), self._length(c)))
        return sorted(n for n, kinds in seen.items() if len(kinds) > 1)

    def std_terms(self) -> str:
        rows = {name: (name, about, c.name, self._domain(c, name)) for _, c, name, about in self._columns() if name}
        return table("표준용어명|설명|영문명|표준도메인명", [rows[k] for k in sorted(rows)], "한글명이 없다")

    def _domain(self, c, name: str) -> str:
        last = next((w for w in ("일시", "일자", "여부", "코드", "번호", "명", "수", "주소", "금액", "내용") if name.endswith(w)), "값")
        kind = self._type(c)
        return last + ("C" if "CHAR" in kind else "N" if "INT" in kind or "NUM" in kind else "D" if "TIME" in kind or "DATE" in kind else kind) + self._length(c)

    def std_domains(self) -> str:
        rows = {self._domain(c, name): (self._domain(c, name), self._type(c), self._length(c)) for _, c, name, _ in self._columns() if name}
        return table("표준도메인명|데이터타입|데이터길이", [rows[k] for k in sorted(rows)], "없음")

    def std_codes(self) -> str:
        rows = []
        for t in self.tables:
            for k in t.constraints:
                found = re.match(r"\s*(\w+) IN \((.*)\)", str(getattr(k, "sqltext", "")))
                if found:
                    name = self._said(t.columns[found[1]].comment)[0]
                    rows += [(name, found[1], v, v) for v in re.findall(r"'([^']*)'", found[2])]
        return table("한글코드명|영문코드명|코드값|코드값 의미", rows, "코드 없음")

    def metadata_files(self) -> str:
        (self.folder / "3-DB").mkdir(parents=True, exist_ok=True)
        with (self.folder / "3-DB" / "메타데이터-컬럼.csv").open("w", encoding="utf-8-sig", newline="") as file:
            writer = csv.writer(file)
            writer.writerow(self.COLUMN_HEAD.split("|"))
            writer.writerows(self._column_rows())
        return table("파일|건수", [("메타데이터-컬럼.csv", len(self._column_rows()))], "")

    # --- 표준 대응표 -----------------------------------------------------------

    def _tech(self, field: str) -> str:
        return table("구분|항목|적용 결과|사유와 대체 기술", self._tech_rows(field), "")

    def _tech_rows(self, field: str) -> list[tuple]:
        rows = []
        for line in (HERE / "data" / "tech-items.txt").read_text(encoding="utf-8").splitlines():
            part = [p.strip() for p in line.split(" | ")]
            if part[0] == field:
                said = next(v for k, v in (x.split("=", 1) for x in part[3].split(";")) if k == "*" or k in self.when)
                found = re.match(r"([^(]*)(?:\((.*)\))?$", said)
                rows.append((part[1], part[2], NOT_CHECKED if said == "?" else found[1], "사람이 판단" if said == "?" else found[2] or ""))
        return rows

    def tech_laws(self) -> str:
        rows = self._tech_rows("law")
        return table("구분|법률·고시|관련 여부|이 앱에서 관련되는 것", rows, "")

    def tech_access(self) -> str:
        return self._tech("access")

    def tech_interface(self) -> str:
        return self._tech("interface")

    def tech_platform(self) -> str:
        return self._tech("platform")

    def tech_element(self) -> str:
        return self._tech("element")

    def tech_security(self) -> str:
        return self._tech("security")

    COLUMN = {"pc-app-python": "PC-py", "pc-app-electron": "PC-el", "web-static": "정적", "web-python": "웹-py", "web-ts": "웹-ts", "web-api": "웹-api", "mobile": "모바일", "agent-plugin": "플러그인"}

    def _verdicts(self, name: str) -> dict[str, tuple[str, str]]:
        """근거/<이름>.csv: 번호, 결과, 근거. 점검한 쪽이 쓴다. 없는 줄은 확인하지 않은 것이다."""
        noted = self.folder / "근거" / f"{name}.csv"
        if not noted.is_file():
            return {}
        return {row[0]: (row[1], row[2]) for row in list(csv.reader(noted.read_text(encoding="utf-8-sig").splitlines()))[1:]}

    def _items(self, chapter: str, name: str, only: str = "", head: str = "항목|막는 방법|결과|근거") -> str:
        """SECURE_CODING.md 한 절의 항목마다 이 아키타입의 막는 방법과 점검 결과."""
        text = re.search(rf"^##+ {re.escape(chapter)}\.? .*?(?=^##+ (?!{re.escape(chapter)}\.)|\Z)", read(self.asked.secure), re.S | re.M)
        verdicts, rows, names = self._verdicts(name), [], []
        for line in text[0].splitlines() if text else []:
            if not line.startswith("|"):
                names = []
                continue
            values = [v.strip().replace("\\|", "/") for v in re.split(r"(?<!\\)\|", line.strip()[1:-1])]
            if not names:
                names = values
                continue
            if set("".join(values)) <= {"-", ":"}:
                continue
            numbered = names[0] in {"#", "번호"}
            title = f"{values[0]}. {values[1]}" if numbered else values[0]
            key = max((k for k in verdicts if re.match(rf"{re.escape(k)}(?!\w)", title)), key=len, default="")
            if only and not re.search(only, title):
                continue
            here = dict(zip(names, values, strict=False))
            how = self._how(names, values, here)
            result, why = verdicts.get(key, ("해당 없음", re.sub(r"^해당 없음\(?|\)$", "", how)) if how.startswith("해당 없음") else (NOT_CHECKED, ""))
            rows.append((title, self._plain(how), result, why))
        return table(head, rows, f"{NOT_CHECKED}: SECURE_CODING.md를 읽지 못했다")

    def _how(self, names: list[str], values: list[str], here: dict[str, str]) -> str:
        column = self.COLUMN[self.asked.archetype]
        place = next((i for i, n in enumerate(names) if column in n.split("·")), None)
        if place is None:
            return here.get("공통 룰") or here.get("막는 곳") or here.get("도구·방법") or values[-1]
        how = values[place]
        while how == "같음" and place:
            place -= 1
            how = values[place]
        if how == "웹-py와 같음":
            how = here.get("웹-py", how)
        return here.get("공통 룰", how) if how.startswith("공통") else how

    @staticmethod
    def _plain(text: str) -> str:
        """기관이 읽을 수 있게 룰의 절 번호를 풀어 쓴다."""
        text = re.sub(r"\((?:1\.11|감리[^)]*)\)", "", text)
        text = re.sub(r"G§([\d.]+)", r"공통 개발 규칙 \1절", text)
        text = re.sub(r"(?:웹(?:-\w+)? )?§([\d.]+)", r"유형별 개발 규칙 \1절", text)
        return re.sub(r"1절 ([\d·]+번)", r"시큐어코딩 진단 \1", text)

    def secure_impl(self) -> str:
        return self._items("1", "secure_impl")

    def secure_design(self) -> str:
        return self._items("2", "secure_design")

    def web_vulnerabilities(self) -> str:
        return self._items("6", "web_vulnerabilities")

    def web_standard(self) -> str:
        return self._items("9", "web_quality", r"호환성 1", "항목|확인하는 도구|결과|근거")

    def web_browsers(self) -> str:
        return self._items("9", "web_quality", r"브라우저", "항목|확인하는 도구|결과|근거")

    def web_accessibility(self) -> str:
        return self._items("9", "web_quality", r"접근성", "항목|확인하는 도구|결과|근거")

    def unverified(self) -> str:
        rows = []
        for path in documents(self.folder):
            if path.stem != "완료보고서":
                for line in path.read_text(encoding="utf-8").splitlines():
                    if NOT_CHECKED in line:
                        cells = [c.strip() for c in line.strip("| ").split(" | ")] if line.startswith("|") else [line.strip()]
                        rows.append((path.stem, " / ".join(c for c in cells[:2] if c and NOT_CHECKED not in c) or line.strip()))
        return table("문서|확인하지 못한 것", list(dict.fromkeys(rows)), "없음")

    # --- 기관 값 ---------------------------------------------------------------

    def _inst(self, *names: str) -> str:
        return table("항목|내용", [(n, f"[기관: {n}]") for n in names], "")

    def inst_servers(self) -> str:
        return self._inst("서버 운영체제", "서버 대수", "서버 사양", "웹서버 제품", "DB 제품과 버전")

    def inst_security(self) -> str:
        return self._inst("보안장비", "통합 로그인", "백업 방식", "인증서 발급 주체")

    def inst_metadata(self) -> str:
        return self._inst("기관명", "부서명", "관련 법령", "업무분류체계")

    def inst_privacy(self) -> str:
        return table("조치|결과", [(n, "[기관 기록]") for n in ("내부 관리계획", "개인정보취급자 지정", "취급자 교육", "접속기록 월 1회 점검")], "")

    def _steps(self, last: str) -> str:
        steps = ("받은 묶음을 서버에 풀기", "빈 DB에 DDL 파일 실행", "sudo sh install.sh (해시 확인, 설치, 서비스 등록)", "/etc 아래 env 파일에 설정 값 넣기", "웹서버에 nginx.conf 내용과 인증서 넣기", "서비스 시작", "check_install.py 실행")
        return table(f"단계|할 일|{last}", [(i, s, "[기관 기록]") for i, s in enumerate(steps, 1)], "")

    SWITCH = (("준비", "지금 DB와 설정을 백업하고, 백업으로 복구되는지 확인", "앱 담당"), ("준비", "빈 기관 DB에 DDL 파일 실행", "기관"), ("준비", "설치 묶음의 해시를 확인하고 install.sh 실행", "기관"),
              ("준비", "설정 값, 인증서, 웹서버 설정, 관리자 화면을 볼 주소 넣기", "기관"), ("연습", "자료를 한 번 옮겨 보고 비교 결과와 걸린 시간 확인, 기관 DB 비우기", "앱 담당과 기관"),
              ("전환", "사용자에게 알리고 지금 앱 멈추기", "앱 담당"), ("전환", "자료 옮기기와 비교(institution_move.py copy)", "앱 담당과 기관"), ("전환", "앱을 시작하고 check_install.py 실행", "기관"),
              ("확인", "PRD의 수용 예시를 사람이 하나씩 해 보기", "앱 담당과 기관"), ("확인", "새 주소를 사용자에게 알리기", "기관"), ("정리", "정한 기간 뒤에 옛 앱과 옛 자료 지우기", "앱 담당"))

    def switch_steps_plan(self) -> str:
        return table("순서|때|할 일|누가|걸리는 시간", [(i, *step, "[기관 확인 필요]") for i, step in enumerate(self.SWITCH, 1)], "")

    def switch_steps_result(self) -> str:
        return table("순서|때|할 일|성공·실패|한 날과 사람", [(i, when, what, "[기관 기록]", "[기관 기록]") for i, (when, what, _) in enumerate(self.SWITCH, 1)], "")

    def tco(self) -> str:
        def won(name: str) -> int | None:
            digits = re.sub(r"[^0-9]", "", str(self.given.get(name, "")))
            return int(digits) if digits else None

        server, people, count = won("서버 1대 값"), won("운영 인력 1년 비용"), won("서버 대수")
        machines = server * count if server is not None and count else None
        yearly = [("서버", [machines, 0, 0], "서버 1대 값 × 대수, 첫해에 삼"), ("운영 인력", [people] * 3, "기관이 준 값"), ("소프트웨어 이용료", [0, 0, 0], "앱이 쓰는 것은 모두 무료. 기관 DB와 보안 제품은 기관의 기존 계약")]
        rows = [(name, *("[기관 확인 필요]" if v is None else f"{v:,}원" for v in values), "[기관 확인 필요]" if None in values else f"{sum(values):,}원", why) for name, values, why in yearly]
        known = all(v is not None for _, values, _ in yearly for v in values)
        rows.append(("합계", *(f"{sum(values[i] for _, values, _ in yearly):,}원" if known else "[기관 확인 필요]" for i in range(3)), f"{sum(sum(v) for _, v, _ in yearly):,}원" if known else "[기관 확인 필요]", ""))
        return table("항목|1년차|2년차|3년차|합계|계산", rows, "")

    def bundle(self) -> str:
        return table("번호|폴더|문서", [(i, p.parent.name, p.stem) for i, p in enumerate(documents(self.folder), 1)], "없음")

    def _deployment(self) -> tuple[dict, list]:
        """구성 유형에 맞는 그림. 유형을 모르면 서버 한 대로 그리고 문서의 구성 유형 칸이 그 사실을 알린다."""
        kind, db = str(self.given.get("구성 유형", "")), bool(self.tables)
        one = "서버 한 대" in kind or not kind
        web, app, store = ("웹서버", "앱", "DB") if one else ("웹서버(별도 서버)", "앱 서버", "기관 공용 DB 서버" if "공용" in kind else "DB 서버")
        lines = [["사용자 PC", web, "HTTPS 443"], ["관리자 PC", web, "HTTPS 443, 정한 주소만"], [web, app, "8000"]]
        lines += [[app, store, "DB 포트"]] if db else []
        lines += [["연계 시스템", app, "[기관 확인 필요]"]] if "연계" in kind else []
        return {end: [] for line in lines for end in line[:2]}, lines

    def install_steps(self) -> str:
        return self._steps("성공·실패")

    def _picture(self, name: str, noted: Path) -> str:
        """그림의 재료를 JSON으로 남긴다. PNG는 내보내기 스크립트가 그린다."""
        if name.startswith("erd_"):
            korean = name == "erd_logical"
            boxes, lines = {}, []
            for t, c, said, _ in self._columns():
                title = (self._said(t.comment)[0] or t.name) if korean else t.name
                key = self._key(t, c)
                boxes.setdefault(title, []).append((f"[{key}] " if key else "") + ((said or c.name) if korean else f"{c.name} {self._type(c)}"))
                lines += [[title, (self._table_named(k.column.table.name) if korean else k.column.table.name), ""] for k in c.foreign_keys]
        elif name == "deployment" and not noted.is_file():
            boxes, lines = self._deployment()
        elif noted.is_file():
            _, *rows = csv.reader(noted.read_text(encoding="utf-8-sig").splitlines())
            boxes, lines = {end: [] for row in rows for end in row[:2]}, [row[:3] for row in rows]
        else:
            return f"{NOT_CHECKED}: 근거/{name}.csv(보내는 쪽, 받는 쪽, 내용)가 없다"
        place = self.folder / "그림"
        place.mkdir(exist_ok=True)
        (place / f"{name}.json").write_text(json.dumps({"boxes": boxes, "lines": lines}, ensure_ascii=False), encoding="utf-8")
        return f"![{name}](../그림/{name}.png)"

    def fill(self, kind: str, name: str) -> str:
        noted = self.folder / "근거" / f"{name}.csv"
        if kind == "그림":
            said = self._picture(name, noted)
        elif made := getattr(self, name, None):
            said = made()
        elif noted.is_file():
            head, *rows = csv.reader(noted.read_text(encoding="utf-8-sig").splitlines())
            said = table("|".join(head), rows, "없음")
        else:
            said = f"{NOT_CHECKED}: 근거/{name}.csv가 없다"
        return f"<!-- 채움: {kind} {name} -->" + (said if kind == "값" else f"\n{said}\n") + "<!-- 끝 -->"


def fill(asked: argparse.Namespace) -> int:
    folder = Path(asked.folder)
    folder.mkdir(parents=True, exist_ok=True)
    if not (folder / "기관-입력.toml").exists():
        shutil.copy(HERE / "data" / "기관-입력.toml", folder)
    facts = Facts(asked)
    made = 0
    for form in sorted((HERE / "templates").rglob("*.md"), key=lambda path: (path.stem == "완료보고서", path)):  # 다른 문서에서 확인 안 된 것을 모은다
        _, front, body = form.read_text(encoding="utf-8").split("---\n", 2)
        about = dict(line.split(": ", 1) for line in front.strip().splitlines())
        if about["when"] not in facts.when or int(about["stage"]) > asked.stage:
            continue
        target = folder / form.relative_to(HERE / "templates")
        text = target.read_text(encoding="utf-8") if target.exists() else f"---\n{front}---\n{body}"
        text = DONE.sub(lambda m: f"<!-- {m[1]}: {m[2]} -->", text)
        text = MARK.sub(lambda m: facts.fill(m[1], m[2]), text)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline="\n")
        made += 1
    print(f"문서 {made}개를 {folder}에 채웠다")
    return 0


def documents(folder: Path) -> list[Path]:
    return sorted(p for p in folder.rglob("*.md") if p.read_text(encoding="utf-8").startswith("---\ntitle: "))


def check(asked: argparse.Namespace) -> int:
    folder = Path(asked.folder)
    given = tomllib.loads((folder / "기관-입력.toml").read_text(encoding="utf-8"))
    unwritten = 0
    for path in documents(folder):
        text = path.read_text(encoding="utf-8")
        left, unsure = len(WRITE.findall(text)) + len(MARK.findall(text)), text.count(NOT_CHECKED)
        asks = sum(1 for name in ASK.findall(text) if not given.get(name))
        unwritten += left
        if left or unsure or asks:
            print(f"{path.relative_to(folder)}: 덜 씀 {left}, 확인 안 됨 {unsure}, 기관 값 {asks}")
    empty = [name for name, value in given.items() if not value]
    print(f"덜 쓴 곳 {unwritten}. 기관 입력의 빈 칸 {len(empty)}: {', '.join(empty)}")
    return 1 if unwritten else 0


def bundle(asked: argparse.Namespace) -> int:
    folder = Path(asked.folder)
    files = sorted(p for p in folder.rglob("*") if p.is_file() and p.name != "00-산출물목록.md")
    rows = [(i, p.relative_to(folder).as_posix(), p.stat().st_size, hashlib.sha256(p.read_bytes()).hexdigest()) for i, p in enumerate(files, 1)]
    (folder / "00-산출물목록.md").write_text("# 산출물 목록\n\n" + table("번호|파일|크기(바이트)|SHA-256", rows, "없음") + "\n", encoding="utf-8")
    print(f"파일 {len(rows)}개")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("part", choices=["fill", "check", "bundle"])
    parser.add_argument("folder")
    parser.add_argument("--stage", type=int, default=1)
    parser.add_argument("--models")
    parser.add_argument("--app")
    parser.add_argument("--archetype", default="web-python")
    parser.add_argument("--db", default="", help='DB 제품과 버전, 예: "PostgreSQL 18"')
    parser.add_argument("--db-name", default="", help="DB의 영문 이름")
    parser.add_argument("--secure", default="SECURE_CODING.md")
    parser.add_argument("--also", action="append", default=[], help="external, open_data, local_model, rag")
    asked = parser.parse_args()
    return {"fill": fill, "check": check, "bundle": bundle}[asked.part](asked)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # 영어 Windows에서도 한글을 출력한다
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
