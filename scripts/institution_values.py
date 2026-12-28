"""DB에 든 값을 진단한다. 건수만 세고, 값은 화면에도 파일에도 내지 않는다. 운영 DB의 주소를 아는 사람이 터미널에서 실행한다.

    uv run .aigenenv/scripts/institution_values.py <도입 폴더> --models app.models:Base

DB 주소는 환경 변수 DATABASE_URL에서 읽는다. 읽기만 하고, 끝나면 되돌린다.
"""

import argparse
import csv
import importlib
import os
import sys
from datetime import date, datetime
from pathlib import Path

from sqlalchemy import Date, DateTime, Enum, String, and_, create_engine, func, select
from sqlalchemy.exc import SQLAlchemyError


def questions(tables: list):
    """테이블, 컬럼, 무엇을 세는가, 세는 문장."""
    for t in tables:
        for c in t.columns:
            if not c.nullable:
                yield t, c, "꼭 있어야 하는데 빈 값", select(func.count()).select_from(t).where(c.is_(None))
            if isinstance(c.type, String):
                yield t, c, "빈 글자나 빈칸만 있음", select(func.count()).select_from(t).where(func.trim(c) == "")
                if c.type.length:
                    yield t, c, f"{c.type.length}자를 넘음", select(func.count()).select_from(t).where(func.length(c) > c.type.length)
            if isinstance(c.type, Enum):
                yield t, c, "정한 코드가 아님", select(func.count()).select_from(t).where(c.not_in(c.type.enums))
            if isinstance(c.type, (Date, DateTime)):
                first = datetime(1900, 1, 1) if isinstance(c.type, DateTime) else date(1900, 1, 1)  # noqa: DTZ001 - DB의 시각과 비교만 한다
                last = first.replace(year=2100)
                yield t, c, "1900년 앞이나 2100년 뒤", select(func.count()).select_from(t).where((c < first) | (c >= last))
            if c.unique:
                same = select(c).where(c.is_not(None)).group_by(c).having(func.count() > 1).subquery()
                yield t, c, "겹치면 안 되는데 겹친 값의 가짓수", select(func.count()).select_from(same)
            for key in c.foreign_keys:
                other = key.column.table.alias()
                there = select(1).where(other.c[key.column.name] == c).correlate(t).exists()
                yield t, c, f"{key.column.table.name}에 없는 번호", select(func.count()).select_from(t).where(and_(c.is_not(None), ~there))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--models", required=True)
    asked = parser.parse_args()
    if not (address := os.environ.get("DATABASE_URL")):
        print("멈춤: 환경 변수 DATABASE_URL이 없다", file=sys.stderr)
        return 2
    module, name = asked.models.split(":")
    sys.path.insert(0, ".")
    tables = list(getattr(importlib.import_module(module), name).metadata.sorted_tables)
    engine = create_engine(address, hide_parameters=True)
    rows = []
    try:
        with engine.connect() as link:
            totals = {t.name: link.scalar(select(func.count()).select_from(t)) for t in tables}
            for t, c, what, question in questions(tables):
                wrong = link.scalar(question)
                rows.append((t.name, c.name, what, totals[t.name], wrong, "오류 없음" if not wrong else "확인 필요"))
            link.rollback()
    except SQLAlchemyError as error:
        print(f"멈춤: DB를 읽지 못했다({type(error).__name__}). 주소, 계정, 테이블을 확인한다", file=sys.stderr)  # 원문에는 주소가 있을 수 있다
        return 2
    (asked.folder / "근거").mkdir(parents=True, exist_ok=True)
    with (asked.folder / "근거" / "value_diagnosis.csv").open("w", encoding="utf-8-sig", newline="") as file:
        csv.writer(file).writerows([("테이블", "컬럼", "진단", "전체 건수", "오류 건수", "결과"), *rows])
    print(f"진단 {len(rows)}가지, 확인할 것 {sum(1 for row in rows if row[4])}가지")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # 영어 Windows에서도 한글을 출력한다
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
