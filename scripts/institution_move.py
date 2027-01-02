"""앱의 DB를 기관의 DB로 옮긴다. ddl은 에이전트가, copy와 verify는 DB 주소를 아는 사람이 터미널에서 실행한다.

    uv run .aigenenv/scripts/institution_move.py ddl <도입 폴더> --models app.models:Base --to postgresql
    uv run .aigenenv/scripts/institution_move.py copy <도입 폴더> --models app.models:Base
    uv run .aigenenv/scripts/institution_move.py verify <도입 폴더> --models app.models:Base

ddl: 기관 DB에 실행할 SQL과 자료형 대응표를 만든다. DB에 연결하지 않는다.
copy: 환경 변수 DATABASE_URL(지금 DB)에서 TARGET_URL(기관 DB)로 옮기고 verify까지 한다. 기관 DB의 테이블이 비어 있어야 한다.
verify: 테이블마다 건수, 숫자의 합, 글자 수의 합, 날짜의 처음과 끝을 양쪽에서 세어 비교한다. 값은 내지 않는다.
시간대가 없는 시각은 UTC로 본다.
"""

import argparse
import csv
import importlib
import os
import sys
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

from sqlalchemy import Column, Date, DateTime, Enum, Integer, MetaData, Numeric, String, Table, Text, Unicode, UnicodeText, create_engine, func, inspect, select, text
from sqlalchemy.dialects import registry
from sqlalchemy.exc import NoSuchModuleError, SQLAlchemyError
from sqlalchemy.schema import CreateIndex, CreateTable, SetColumnComment, SetTableComment

BATCH = 1000


class MoveError(Exception):
    """옮기기를 이어 갈 수 없다."""


def write(folder: Path, name: str, head: str, rows: list) -> None:
    (folder / "근거").mkdir(parents=True, exist_ok=True)
    with (folder / "근거" / f"{name}.csv").open("w", encoding="utf-8-sig", newline="") as file:
        csv.writer(file).writerows([head.split("|"), *rows])


def korean(comment: str | None) -> str:
    return (comment or "").partition(":")[0].strip()


def revision() -> str:
    """앱은 시작할 때 이 값을 보고 DB가 맞는 버전인지 확인한다."""
    if not Path("alembic.ini").is_file():
        return ""
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    return ScriptDirectory.from_config(Config("alembic.ini")).get_current_head() or ""


def ddl(folder: Path, meta: MetaData, to: str) -> None:
    try:
        dialect, now = registry.load(to)(), registry.load("postgresql")()
    except NoSuchModuleError:
        raise MoveError(f"{to}용 SQLAlchemy 부품이 없다. 프로젝트에 먼저 설치한다") from None
    if to == "mssql":
        dialect.default_schema_name = "dbo"  # 설명을 다는 문장에 필요하다
        for column in (c for t in meta.sorted_tables for c in t.columns if isinstance(c.type, String) and not isinstance(c.type, Enum)):
            column.type = column.type.with_variant(UnicodeText() if isinstance(column.type, Text) else Unicode(column.type.length), "mssql")  # VARCHAR에는 한글이 깨질 수 있다
    inline = getattr(dialect, "inline_comments", False)
    lines = [f"-- {to}용. 빈 DB에 한 번 실행한다."]
    for table in meta.sorted_tables:
        lines.append(f"{str(CreateTable(table).compile(dialect=dialect)).strip()};")
        lines += [f"{CreateIndex(index).compile(dialect=dialect)};" for index in sorted(table.indexes, key=lambda one: one.name or "")]
        if dialect.supports_comments and not inline:
            lines += [f"{SetTableComment(table).compile(dialect=dialect)};"] if table.comment else []
            lines += [f"{SetColumnComment(column).compile(dialect=dialect)};" for column in table.columns if column.comment]
    if head := revision():
        version = Table("alembic_version", MetaData(), Column("version_num", String(32), primary_key=True))
        lines += [f"{str(CreateTable(version).compile(dialect=dialect)).strip()};", f"INSERT INTO alembic_version (version_num) VALUES ('{head}');"]  # noqa: S608 - 저장소의 파일 이름이다
    place = folder / "설치"
    place.mkdir(parents=True, exist_ok=True)
    (place / f"ddl-{to}.sql").write_text("\n\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    kinds: dict[tuple[str, str], list[str]] = {}
    for table in meta.sorted_tables:
        for column in table.columns:
            kinds.setdefault((column.type.compile(dialect=now), column.type.compile(dialect=dialect)), []).append(f"{table.name}.{column.name}")
    write(folder, "type_mapping", "지금(PostgreSQL 기준)|기관 DB|쓰는 컬럼", [(a, b, f"{', '.join(names[:3])}{f' 등 {len(names)}개' if len(names) > 3 else ''}") for (a, b), names in kinds.items()])
    write(folder, "db_objects_tables", "옮기는 순서|테이블|한글명|컬럼 수", [(i, t.name, korean(t.comment), len(t.columns)) for i, t in enumerate(meta.sorted_tables, 1)])
    print(f"설치/ddl-{to}.sql: 테이블 {len(meta.sorted_tables)}개")


def fit(row: dict, table) -> dict:
    """SQLite는 시간대를 버린다. 그대로 넘기면 받는 DB가 제 시간대로 읽는다."""
    for name, value in row.items():
        kind = table.c[name].type
        if isinstance(value, datetime) and isinstance(kind, DateTime) and kind.timezone:  # 시간대를 두지 못하는 DB에는 UTC로 들어간다
            row[name] = value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC)
    return row


def copy(meta: MetaData, source, target) -> list[tuple]:
    steps = []
    with source.connect() as here, target.begin() as there:
        have = set(inspect(there).get_table_names())
        if lacking := [t.name for t in meta.sorted_tables if t.name not in have]:
            raise MoveError(f"기관 DB에 없는 테이블: {', '.join(lacking)}. 설치 폴더의 ddl 파일을 먼저 실행한다")
        if filled := [t.name for t in meta.sorted_tables if there.scalar(select(func.count()).select_from(t))]:
            raise MoveError(f"기관 DB의 테이블이 비어 있지 않다: {', '.join(filled)}")
        for table in meta.sorted_tables:
            start, moved = datetime.now().astimezone(), 0
            own = [key for key in table.foreign_keys if key.column.table is table]
            question = select(table).order_by(*table.primary_key.columns)
            if own:  # 자기 테이블을 가리키는 행은 가리켜지는 행이 먼저 들어가야 한다
                print(f"{table.name}: 자기 테이블을 가리킨다. 번호 순서로 넣는다")
            for part in here.execution_options(yield_per=BATCH).execute(question).mappings().partitions():
                there.execute(table.insert(), [fit(dict(row), table) for row in part])
                moved += len(part)
            key = next(iter(table.primary_key.columns), None)
            if moved and target.dialect.name == "postgresql" and key is not None and isinstance(key.type, Integer) and len(table.primary_key.columns) == 1:
                name = target.dialect.identifier_preparer.format_table(table)
                there.execute(text("SELECT setval(s, (SELECT max(" + target.dialect.identifier_preparer.quote(key.name) + ") FROM " + name + ")) FROM pg_get_serial_sequence(:t, :c) AS s WHERE s IS NOT NULL"), {"t": name, "c": key.name})  # noqa: S608 - 이름은 모델에서 온다
            steps.append((len(steps) + 1, f"{table.name} 옮기기", f"{start:%Y-%m-%d %H:%M:%S}", f"{moved}건", "성공"))
        here.rollback()
    return steps


def plain(value: object) -> str:
    if value is None:
        return "없음"
    if isinstance(value, datetime):
        value = value if value.tzinfo else value.replace(tzinfo=UTC)
        return f"{value.astimezone(UTC):%Y-%m-%d %H:%M:%S}"
    if isinstance(value, date):
        return value.isoformat()
    number = Decimal(str(value)).quantize(Decimal("0.000001")).normalize()
    return f"{number:f}"


def questions(table):
    yield "건수", select(func.count()).select_from(table)
    for column in table.columns:
        name = column.name
        yield f"{name} 채워진 건수", select(func.count(column))
        if isinstance(column.type, (Integer, Numeric)):
            yield f"{name} 합계", select(func.sum(column))
        elif isinstance(column.type, String):
            yield f"{name} 글자 수 합계", select(func.sum(func.char_length(column)))
        elif isinstance(column.type, (Date, DateTime)):
            yield f"{name} 처음", select(func.min(column))
            yield f"{name} 마지막", select(func.max(column))


def verify(meta: MetaData, source, target) -> list[tuple]:
    rows = []
    with source.connect() as here, target.connect() as there:
        for table in meta.sorted_tables:
            for what, question in questions(table):
                one, two = plain(here.scalar(question)), plain(there.scalar(question))
                rows.append((table.name, what, one, two, "같음" if one == two else "다름"))
        here.rollback()
        there.rollback()
    return rows


def connect(name: str):
    if not (address := os.environ.get(name)):
        raise MoveError(f"환경 변수 {name}이 없다")
    engine = create_engine(address, hide_parameters=True)
    if engine.dialect.name == "sqlite":
        from sqlalchemy import event

        event.listen(engine, "connect", lambda link, _: link.create_function("char_length", 1, lambda said: None if said is None else len(said)))
    return engine


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("part", choices=["ddl", "copy", "verify"])
    parser.add_argument("folder", type=Path)
    parser.add_argument("--models", required=True)
    parser.add_argument("--to", help="postgresql, mysql, mariadb, oracle, mssql. CUBRID처럼 따로 설치한 것은 그 이름")
    asked = parser.parse_args()
    module, name = asked.models.split(":")
    sys.path.insert(0, ".")
    meta = getattr(importlib.import_module(module), name).metadata
    try:
        if asked.part == "ddl":
            if not asked.to:
                raise MoveError("--to에 기관 DB의 종류를 적는다")
            ddl(asked.folder, meta, asked.to)
            return 0
        source, target = connect("DATABASE_URL"), connect("TARGET_URL")
        if asked.part == "copy":
            steps = copy(meta, source, target)
            write(asked.folder, "migration_steps", "순서|할 일|시작한 때|건수|결과", steps)
        rows = verify(meta, source, target)
    except MoveError as error:
        print(f"멈춤: {error}", file=sys.stderr)
        return 2
    except SQLAlchemyError as error:
        print(f"멈춤: DB 작업이 실패했다({type(error).__name__}, {type(getattr(error, 'orig', None)).__name__}). 옮기던 것은 모두 되돌렸다", file=sys.stderr)  # 원문에는 주소나 값이 있을 수 있다
        return 2
    write(asked.folder, "migration_check", "테이블|비교한 것|지금 DB|기관 DB|결과", rows)
    wrong = [row for row in rows if row[4] == "다름"]
    print(f"비교 {len(rows)}가지, 다름 {len(wrong)}가지" + "".join(f"\n  {row[0]}: {row[1]}" for row in wrong))
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # 영어 Windows에서도 한글을 출력한다
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
