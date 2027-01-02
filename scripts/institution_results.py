# /// script
# requires-python = ">=3.12"
# ///
"""점검 도구가 남긴 것을 산출물의 표로 바꾼다. <도입 폴더>/근거/원본을 읽어 <도입 폴더>/근거/*.csv를 쓴다.

    uv run .aigenenv/scripts/institution_results.py <도입 폴더>

도구가 못 보는 항목은 <도입 폴더>/근거/확인.csv(표,항목,방법,어디)에 적은 것만 인정한다.
방법이 "시험"이면 그 시험이 results/*.xml에 있고 통과했을 때, "코드"면 그 파일과 줄이 있을 때 인정한다. 나머지는 "확인 안 됨"이다.
"""

import argparse
import csv
import json
import re
import sys
from pathlib import Path

from institution_docs import NOT_CHECKED, test_results
from institution_run import changed_since

# KISA 코드마다 확인하는 도구와 ZAP이 붙이는 약점 번호(CWE)
BY_TOOL = {
    "CI": ("zap", {"77", "78", "90", "94", "95", "97", "98", "611", "643", "917", "1336"}), "SI": ("zap", {"89", "564", "943"}),
    "DI": ("zap probe", {"548"}), "EP": ("zap probe", {"209", "550"}), "IL": ("zap probe", {"200", "359", "497", "538", "540", "541", "615"}),
    "XS": ("zap", {"79", "80", "83"}), "SF": ("zap", {"918"}), "FD": ("zap", {"22", "23", "36", "73"}),
    "IS": ("zap probe", {"384", "565", "613", "614", "1004", "1275"}), "AE": ("probe", set()), "WM": ("probe", set()),
}
BY_TEST = {"CF": {"352"}}  # 도구는 낌새만 보고, 막는지는 시험이 확인한다
KOREAN = {"SQL Injection": "SQL 삽입", "Cross Site Scripting": "크로스사이트 스크립트", "Path Traversal": "경로 조작", "Absence of Anti-CSRF Tokens": "입력 화면에 요청 위조 방지 값이 없음",
          "Content Security Policy (CSP) Header Not Set": "CSP 보안 헤더 없음", "Missing Anti-clickjacking Header": "다른 사이트의 틀에 넣지 못하게 하는 헤더 없음",
          "Cookie No HttpOnly Flag": "쿠키에 HttpOnly 없음", "Cookie Without Secure Flag": "쿠키에 Secure 없음", "Cookie without SameSite Attribute": "쿠키에 SameSite 없음",
          "X-Content-Type-Options Header Missing": "파일 종류를 추측하지 못하게 하는 헤더 없음", "Strict-Transport-Security Header Not Set": "HTTPS만 쓰게 하는 헤더 없음",
          "Application Error Disclosure": "오류 화면에 내부 정보", "Server Leaks": "서버 프로그램 정보가 보임"}


class Results:
    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.raw = folder / "근거" / "원본"
        self.run = self._json("run.json") or {}
        self.stale = {name for name, note in self.run.items() if self._changed(note["commit"])}
        self.zap = self._json("zap.json")
        self.probe = self._json("probe.json")
        self.checks = self._json("check-results.json")
        self.tests = {test["name"]: test["state"] for test in test_results()}
        self.wrong: list[str] = []

    def _json(self, name: str):
        file = self.raw / name
        return json.loads(file.read_text(encoding="utf-8")) if file.is_file() else None

    def _changed(self, commit: str) -> bool:
        return changed_since(commit, self.folder)

    def usable(self, step: str) -> bool:
        return step in self.run and step not in self.stale

    def write(self, name: str, head: str, rows: list) -> None:
        with (self.folder / "근거" / f"{name}.csv").open("w", encoding="utf-8-sig", newline="") as file:
            csv.writer(file).writerows([head.split("|"), *rows])
        print(f"{name}.csv: {len(rows)}줄")

    def alerts(self) -> list[tuple[str, str, int, list[str]]]:
        """약점 번호, 이름, 위험도(0~3), 나온 곳."""
        found = []
        for site in (self.zap or {}).get("site", []):
            for alert in site["alerts"]:
                places = sorted({re.sub(r"^\w+://[^/]*", "", one["uri"]).split("?")[0] or "/" for one in alert["instances"]})
                name = next((f"{said}({alert['name']})" for start, said in KOREAN.items() if alert["name"].startswith(start)), alert["name"])
                found.append((alert["cweid"], name, int(alert["riskcode"]), places))
        return found

    # --- 확인.csv ------------------------------------------------------------

    def noted(self) -> dict[tuple[str, str], tuple[str, str]]:
        file = self.folder / "근거" / "확인.csv"
        found: dict[tuple[str, str], list] = {}
        if not file.is_file():
            return {}
        for number, row in enumerate(list(csv.reader(file.read_text(encoding="utf-8-sig").splitlines()))[1:], 2):
            if len(row) != 4:
                self.wrong.append(f"확인.csv {number}줄: 칸이 넷이 아니다")
                continue
            table, item, how, where = (value.strip() for value in row)
            if how == "시험":
                same = [state for name, state in self.tests.items() if name == where or name.endswith(f".{where}")]
                if not same:
                    self.wrong.append(f"확인.csv {number}줄: 그런 시험이 results에 없다: {where}")
                    continue
                state = next(s for s in ("실패", "건너뜀", "통과") if s in same)
                if state == "건너뜀":
                    self.wrong.append(f"확인.csv {number}줄: 건너뛴 시험이다: {where}")
                    continue
                result = "취약" if state == "실패" else "양호"
                why = f"시험 {where} {state}"
            elif how == "코드":
                name, _, line = where.rpartition(":")
                code = Path(name)
                if not line.isdigit() or not code.is_file() or not 0 < int(line) <= len(code.read_text(encoding="utf-8", errors="replace").splitlines()):
                    self.wrong.append(f"확인.csv {number}줄: 그런 파일과 줄이 없다: {where}")
                    continue
                result, why = "코드로 확인", where
            elif how == "해당 없음" and where:
                result, why = "해당 없음", where
            else:
                self.wrong.append(f"확인.csv {number}줄: 방법은 시험, 코드, 해당 없음(이유와 함께) 중 하나다")
                continue
            found.setdefault((table, item), []).append((result, why))
        order = ("취약", "양호", "코드로 확인", "해당 없음")
        return {key: (min((r for r, _ in said), key=order.index), ", ".join(w for _, w in said)) for key, said in found.items()}

    def by_hand(self, table: str, noted: dict) -> list:
        return [(item, *said) for (name, item), said in noted.items() if name == table]

    # --- 표 -------------------------------------------------------------------

    def web_vulnerabilities(self, noted: dict) -> list:
        rows = dict.fromkeys(BY_TOOL)
        mine = {item: said for (name, item), said in noted.items() if name == "web_vulnerabilities"}
        for code, (tools, weak) in BY_TOOL.items():
            bad, seen = [], []
            for tool, label in (("zap", "공격 시험(ZAP)"), ("probe", "보완 점검")):
                if tool not in tools.split() or not self.usable(tool):
                    continue
                seen.append(label + ("" if self.run[tool]["signed_in"] else "(로그인 없이)"))
                if tool == "zap":
                    bad += [f"{name}: {', '.join(places[:3])}" for cwe, name, risk, places in self.alerts() if cwe in weak and risk]
                else:
                    bad += [f"{one['what']}: {one['where']}" for one in self.probe["found"] if one["item"] == code]
            by_hand = mine.pop(code, None)
            if bad:
                rows[code] = ("취약", "; ".join(bad))
            elif by_hand and by_hand[0] in ("취약", "해당 없음"):
                rows[code] = by_hand
            elif len(seen) == len(tools.split()):
                rows[code] = ("양호", f"{', '.join(seen)}에서 나오지 않음" + (f". {by_hand[1]}" if by_hand else ""))
            else:
                rows[code] = by_hand or (NOT_CHECKED, "점검한 뒤에 코드가 바뀌었다" if set(tools.split()) & self.stale else "점검 도구를 돌리지 않았다")
        for code, weak in BY_TEST.items():
            hints = [name for cwe, name, _, _ in self.alerts() if cwe in weak]
            if code not in mine and hints:
                rows[code] = (NOT_CHECKED, f"ZAP이 낌새를 봄({hints[0]}). 막는지 확인한 시험이 없다")
        return [(code, *said) for code, said in (rows | mine).items()]

    def web_quality(self) -> list:
        opened, said = self._json("pages.json"), self._json("vnu.json")
        if not self.usable("pages"):
            return []
        errors = [m for m in said["messages"] if m["type"] == "error"]
        css = [m for m in errors if m["message"].startswith("CSS:")]
        coding = [m for m in errors if re.search(r"encoding|utf-8|charset", m["message"], re.I)]
        html = [m for m in errors if m not in css and m not in coding]
        pages = {row["path"] for row in opened if row.get("html")}

        def words(found: list) -> tuple[str, str]:
            return ("부적합", f"{len(found)}건. {found[0]['message'][:120]}") if found else ("적합", f"화면 {len(pages)}개에서 오류 없음(vnu)")

        broken = [row for row in opened if row["errors"] or row.get("status") != 200]
        shut = [row for row in opened if row.get("status") != 200]
        wide = [row for row in opened if row.get("sideways")]
        plugin = [row for row in opened if row.get("plugins")]
        checked = [row for row in opened if "axe" in row]
        bad = {v["id"]: v["help"] for row in checked for v in row["axe"]["violations"]}
        unsure = {name for row in checked for name in row["axe"]["incomplete"]}
        first = next((row for row in opened if "ms" in row), None)

        def at(rows: list) -> str:
            return ", ".join(sorted({f"{row['path']}({row['engine']}, {row['size']})" for row in rows})[:4])

        tried = f"Chromium·Firefox·WebKit, PC와 휴대전화 크기, 화면 {len({row['path'] for row in opened})}개"
        rows = [("호환성 1.1", *words(html)), ("호환성 1.2", *words(css)), ("호환성 1.3", *words(coding)),
                ("호환성 1.4", *(("부적합", f"오류나 플러그인이 있음: {at(broken + plugin)}. {next((r['errors'][0] for r in broken if r['errors']), '')}") if broken or plugin else ("적합", f"{tried}에서 오류 없음"))),
                ("호환성 브라우저·모바일", *(("부적합", f"열리지 않거나 옆으로 넘침: {at(shut + wide)}") if shut or wide else ("적합", f"{tried}. 화면 그림은 근거/원본/shots. 실제 사파리와 실제 휴대전화는 사람이 확인"))),
                ("접근성", *(("부적합", f"{len(bad)}종: {', '.join(bad.values())}") if bad else ("자동 검사 적합", f"axe-core, 화면 {len(pages)}개. 사람이 볼 것: 대체 텍스트의 뜻, 키보드만으로 쓰기, 읽는 순서" + (f", {', '.join(sorted(unsure))}" if unsure else ""))))]
        return [*rows, *([("접속성", "측정값", f"첫 화면 {first['ms']}밀리초, {first['bytes'] / 1024:.0f}KB")] if first else [])]

    def performance(self) -> list:
        if not self.usable("load"):
            return []
        note, rows = self.run["load"], []
        seconds, limit = note["seconds_95"], note["failures"]
        source = "PRD" if note["from_prd"] else "AIGenEnv가 정한 값"
        with (self.raw / "load_stats.csv").open(encoding="utf-8", newline="") as file:
            for row in csv.DictReader(file):
                asked, took = int(row["Request Count"]), float(row["95%"] if row["95%"] != "N/A" else "inf") / 1000
                name, failed = "전체" if row["Name"] == "Aggregated" else row["Name"], int(row["Failure Count"]) / max(asked, 1) * 100
                good = asked and took <= seconds and failed < limit
                rows.append((name, asked, f"{took:.2f}초", f"{float(row['Max Response Time']) / 1000:.2f}초", f"{failed:.2f}%", f"95%가 {seconds}초 안, 실패 {limit}% 미만({source})", "적합" if good else "부적합"))
        used = self._json("usage.json")
        rows.append(("앱의 최고 사용량", "", "", "", "", "합격선 없음", f"CPU {used['cpu']}%(코어 하나가 100%), 메모리 {used['memory']}MB" if used else f"{NOT_CHECKED}: Linux에서만 잰다"))
        return rows

    def security_summary(self) -> list:
        rows = []
        for check in (self.checks or {}).get("checks", []):
            rows.append((check["check"], check["tool_version"], check["started"][:10], "이상 없음" if check["exit_code"] == 0 else "실패"))
        for step, label, tool in (("zap", "공격 시험", "ZAP 2.17.1"), ("probe", "보완 점검", "institution_run.py")):
            if step in self.run and self.usable(step):
                if step == "zap":
                    real = [(name, risk) for _, name, risk, _ in self.alerts() if risk]
                    said = ", ".join(f"{word} {len([1 for _, r in real if r == risk])}건" for word, risk in (("높음", 3), ("중간", 2), ("낮음", 1)))
                    said += f". {', '.join(name for name, _ in real)}" if real else ""
                else:
                    said = f"{len(self.probe['found'])}건"
                rows.append((label, tool, self.run[step]["date"], said))
            else:
                rows.append((label, tool, self.run.get(step, {}).get("date", ""), NOT_CHECKED + (": 점검한 뒤에 코드가 바뀌었다" if step in self.stale else ": 돌리지 않았다")))
        return rows

    def history(self) -> list:
        rows = []
        for file in sorted((self.folder / "근거" / "이력").glob("*.json")):
            old = json.loads(file.read_text(encoding="utf-8"))
            states = [test["result"] for report in old["tests"] for test in report["tests"]]
            known = {name for one in old["dependencies"] for name in one["vulnerabilities"]}
            failed = [check["check"] for check in old["checks"] if check["exit_code"]]
            rows.append((old["written"], (old["tag"], old["written"][:10], f"{states.count('passed')}개 통과, {states.count('failed')}개 실패, {states.count('skipped')}개 건너뜀", f"{len(known)}건" if old["dependencies"] else NOT_CHECKED, f"실패: {', '.join(failed)}" if failed else "모두 통과")))
        return [row for _, row in sorted(rows)]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path)
    results = Results(parser.parse_args().folder)
    noted = results.noted()
    for name in ("secure_impl", "secure_design"):
        results.write(name, "번호|결과|근거", results.by_hand(name, noted))
    results.write("web_vulnerabilities", "번호|결과|근거", results.web_vulnerabilities(noted))
    results.write("web_quality", "번호|결과|근거", results.web_quality())
    if rows := results.performance():
        results.write("performance", "화면|요청 수|95% 응답|가장 느린 응답|실패율|기준|결과", rows)
    else:
        (results.folder / "근거" / "performance.csv").unlink(missing_ok=True)
    results.write("security_summary", "점검|도구|날짜|결과", results.security_summary())
    for name in ("vulnerabilities", "exceptions"):  # 검사하지 않은 것을 "없음"으로 보이지 않게
        (results.folder / "근거" / f"{name}.csv").unlink(missing_ok=True)
    if results.checks and results.checks["dependencies"]:
        results.write("vulnerabilities", "잠금 파일|부품 수|알려진 취약점", [(one["lockfile"], one["packages"], ", ".join(one["vulnerabilities"]) or "없음") for one in results.checks["dependencies"]])
    if results.checks:
        results.write("exceptions", "어디|예외|이유|언제까지", [(one["where"], one["rule"], one["reason"] or "이유가 적혀 있지 않음", one.get("until", "")) for one in results.checks["exceptions"]])
    results.write("check_history", "버전|날짜|시험|알려진 취약점|검사", results.history())
    for line in results.wrong:
        print(f"고칠 것: {line}", file=sys.stderr)
    if results.stale:
        print(f"고칠 것: 점검한 뒤에 코드가 바뀌었다. 다시 돌린다: {', '.join(sorted(results.stale))}", file=sys.stderr)
    return 1 if results.wrong or results.stale else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # 영어 Windows에서도 한글을 출력한다
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
