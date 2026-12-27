# /// script
# requires-python = ">=3.12"
# ///
"""Writes what a release's checks found into two files that stay with the release. release.yml runs it.

    python3 .aigenenv/scripts/check_results.py run "unit tests" --version "uv run pytest --version" -- uv run pytest --junitxml=results/unit.xml
    python3 .aigenenv/scripts/check_results.py collect results --out out --notes notes.md

run: runs one check, shows its output as usual, and notes in results/ what ran and how it ended. Its exit code is the check's.
collect: reads those notes and the reports beside them (JUnit XML, coverage.py and istanbul JSON, osv-scanner JSON, axe JSON)
and writes check-results.json and check-results.md. It fails when a check failed or nothing was checked.
No log output and no environment value is copied: GitHub hides secrets in its logs, not in a file of a release.
"""

import argparse
import hashlib
import json
import os
import platform
import re
import shlex
import shutil
import subprocess
import sys
import tomllib
import xml.etree.ElementTree as ElementTree
from datetime import UTC, datetime
from pathlib import Path

LOCKFILES = {"uv.lock", "pnpm-lock.yaml", "package-lock.json", "gradle.lockfile"}
LANGUAGE_TOOLS = {"python": "python3", "uv": "uv", "node": "node", "pnpm": "pnpm"}
REQUIREMENT = re.compile(r"(?<![A-Za-z0-9])R\d+(?![A-Za-z0-9])")
# An exception written into the code: the tool, its codes, and the reason after them.
IN_CODE = re.compile(
    r"(?:#|//|/\*|<!--)\s*(?P<rule>zizmor: ignore\[[^\]]*\]|gitleaks:allow|noqa(?:: ?[A-Z]+\d+(?:, ?[A-Z]+\d+)*)?|type: ignore(?:\[[^\]]*\])?"
    r"|pragma: no cover|nosec(?: [A-Z]\d+)?|eslint-disable[\w-]*(?: [\w@/-]+(?:, ?[\w@/-]+)*)?|biome-ignore [\w/]+|@ts-(?:ignore|expect-error))(?P<reason>[^\n]*)"
)
NOT_THE_APP = (".aigenenv/", ".agents/", ".claude/", ".opencode/", ".codex/", ".github/agents/", "rules/")


class ResultError(Exception):
    """The files could not be written."""


def output_of(command: list[str]) -> str:
    program = shutil.which(command[0])
    if not program:
        return ""
    done = subprocess.run([program, *command[1:]], capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
    return done.stdout.strip() if done.returncode == 0 else ""


def git(*arguments: str) -> str:
    return output_of(["git", *arguments])


def short(text: str, limit: int = 200) -> str:
    """One line, with paths from the repository on: a runner's or a person's folder says nothing about the release."""
    line = " ".join(text.split())
    for root in {str(Path.cwd()), Path.cwd().as_posix(), str(Path.home()), Path.home().as_posix()}:
        line = re.sub(re.escape(root) + r"[\\/]?", "", line)
    for name, value in os.environ.items():
        if len(value) > 5 and re.search(r"TOKEN|SECRET|PASSW|KEY|HOOK|CREDENTIAL", name, re.IGNORECASE):
            line = line.replace(value, f"<{name}>")
    return line[:limit]


def run_check(name: str, version: str, command: list[str], folder: Path) -> int:
    program = shutil.which(command[0])
    if not program:
        raise ResultError(f"not installed: {command[0]}")
    folder.mkdir(parents=True, exist_ok=True)
    started = datetime.now(UTC)
    code = subprocess.run([program, *command[1:]], check=False).returncode
    said = output_of(shlex.split(version)) if version else ""
    machine = f"{os.environ.get('ImageOS') or platform.system()} {os.environ.get('RUNNER_ARCH') or platform.machine()}"
    note = {
        "check": name, "command": short(shlex.join(command), 400), "tool_version": short(said.splitlines()[0]) if said else "", "exit_code": code,
        "started": f"{started:%Y-%m-%dT%H:%M:%SZ}", "seconds": round((datetime.now(UTC) - started).total_seconds()), "runner": machine,
        "languages": {tool: found[0] for tool, program in LANGUAGE_TOOLS.items() if (found := re.findall(r"\d+\.[\w.]+", output_of([program, "--version"])))},
    }
    slug = re.sub(r"[^a-z0-9]+", "-", f"{name} {machine}".lower()).strip("-")
    (folder / f"{slug}.check.json").write_text(json.dumps(note, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return code


def tests_in(file: Path) -> list[dict]:
    found = []
    for case in ElementTree.parse(file).getroot().iter("testcase"):
        name = f"{case.get('classname', '')} {case.get('name', '')}".strip()
        marked = " ".join(item.get("value", "") for item in case.iter("property") if item.get("name", "").startswith("requirement"))
        test = {"name": short(name, 300), "requirements": sorted(set(REQUIREMENT.findall(f"{name.replace('_', ' ')} {marked}"))), "result": "passed"}
        skipped = case.find("skipped")
        if case.find("failure") is not None or case.find("error") is not None:
            test["result"] = "failed"
        elif skipped is not None:
            test |= {"result": "skipped", "reason": short(skipped.get("message") or "")}
        found.append(test)
    return found


def coverage_in(data: dict) -> dict:
    if "totals" in data:  # coverage.py
        files = {name: round(value["summary"]["percent_covered"], 1) for name, value in data["files"].items()}
        return {"total_percent": round(data["totals"]["percent_covered"], 1), "files": {short(name.replace("\\", "/")): value for name, value in files.items()}}
    files = {short(name).replace("\\", "/"): value["lines"]["pct"] for name, value in data.items() if name != "total"}
    return {"total_percent": data["total"]["lines"]["pct"], "files": files}


def packages_in(data: dict) -> list[dict]:
    return [
        {"lockfile": short(result["source"]["path"]).replace("\\", "/"), "packages": len(result.get("packages", [])),
         "vulnerabilities": sorted({item["id"] for package in result.get("packages", []) for item in package.get("vulnerabilities", [])})}
        for result in data["results"] or []
    ]


def pages_in(data: object) -> list[dict]:
    pages = data if isinstance(data, list) else [data]
    return [
        {"page": re.sub(r"^\w+://[^/]*|[?#].*$", "", page["url"]) or "/", "standard": page.get("toolOptions", {}).get("runOnly", {}).get("values", []),
         "violations": len(page["violations"]), "incomplete": len(page["incomplete"])}
        for page in pages
    ]


def exceptions() -> list[dict]:
    """Every place where a check was told to look away, with the reason given there."""
    found = []
    for name in git("ls-files").splitlines():
        file = Path(name)
        if name.startswith(NOT_THE_APP) or file.suffix == ".md" or file.name in LOCKFILES or not file.is_file():
            continue
        try:
            text = file.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for number, line in enumerate(text.splitlines(), 1):
            for match in IN_CODE.finditer(line):
                reason = re.sub(r"(\*/|-->)\s*$", "", match["reason"]).strip(" -:—#")
                found.append({"where": f"{name}:{number}", "rule": match["rule"].strip(), "reason": short(reason)})
        if file.name == "osv-scanner.toml":
            for entry in tomllib.loads(text).get("IgnoredVulns", []):
                found.append({"where": name, "rule": entry["id"], "reason": short(entry.get("reason", "")), "until": str(entry.get("effectiveUntil", entry.get("ignoreUntil", "")))})
        elif file.name == ".gitleaks.toml":
            for entry in tomllib.loads(text).get("allowlists", []):
                found.append({"where": name, "rule": ", ".join(entry.get("paths", [])) or "allowlist", "reason": short(entry.get("description", ""))})
        elif file.name == ".gitleaksignore":
            found += [{"where": name, "rule": line.strip(), "reason": ""} for line in text.splitlines() if line.strip() and not line.startswith("#")]
        elif file.name == "pyproject.toml":
            lint = tomllib.loads(text).get("tool", {}).get("ruff", {}).get("lint", {})
            found += [{"where": name, "rule": f"ruff {rule}", "reason": ""} for rule in lint.get("ignore", [])]
            found += [{"where": name, "rule": f"ruff {', '.join(rules)} in {path}", "reason": ""} for path, rules in lint.get("per-file-ignores", {}).items()]
    return found


def digest(file: Path) -> str:
    return hashlib.sha256(file.read_bytes()).hexdigest()


def read(folder: Path) -> dict:
    result: dict = {"checks": [], "tests": [], "coverage": [], "dependencies": [], "accessibility": []}
    for file in sorted(path for path in folder.rglob("*") if path.is_file()):
        label = file.relative_to(folder).as_posix()
        try:
            if file.name.endswith(".check.json"):
                result["checks"].append(json.loads(file.read_text(encoding="utf-8")))
            elif file.suffix == ".xml":
                result["tests"].append({"report": label, "tests": tests_in(file)})
            elif file.name == "sbom.cdx.json":
                result["sbom_sha256"] = digest(file)
            elif file.suffix == ".json":
                data = json.loads(file.read_text(encoding="utf-8-sig"))
                first = data[0] if isinstance(data, list) and data else data
                if isinstance(first, dict) and "violations" in first and "incomplete" in first:
                    result["accessibility"] += pages_in(data)
                elif isinstance(data, dict) and "results" in data:
                    result["dependencies"] += packages_in(data)
                elif isinstance(data, dict) and ("totals" in data or "total" in data):
                    result["coverage"].append({"report": label, **coverage_in(data)})
        except (ValueError, KeyError, TypeError, ElementTree.ParseError) as error:
            raise ResultError(f"cannot read the report {label}: {type(error).__name__} {error}") from None
    return result


def about_the_run() -> dict:
    here = os.environ
    link = f"{here['GITHUB_SERVER_URL']}/{here['GITHUB_REPOSITORY']}/actions/runs/{here['GITHUB_RUN_ID']}" if "GITHUB_RUN_ID" in here else ""
    locks = [name for name in git("ls-files").splitlines() if Path(name).name in LOCKFILES]
    return {
        "tag": here.get("GITHUB_REF_NAME") or git("describe", "--tags", "--exact-match"), "commit": git("rev-parse", "HEAD"),
        "written": f"{datetime.now(UTC):%Y-%m-%dT%H:%M:%SZ}", "run": link, "lockfiles": {name: digest(Path(name)) for name in locks},
    }


def count(reports: list[dict]) -> dict[str, int]:
    results = [test["result"] for report in reports for test in report["tests"]]
    return {kind: results.count(kind) for kind in ("passed", "failed", "skipped")}


def summary(result: dict) -> list[str]:
    lines = [f"- {check['check']} ({check['runner']}): {'passed' if check['exit_code'] == 0 else 'FAILED'}" for check in result["checks"]]
    if result["tests"]:
        numbers = count(result["tests"])
        without = sum(not test["requirements"] for report in result["tests"] for test in report["tests"])
        lines.append(f"- Tests: {numbers['passed']} passed, {numbers['failed']} failed, {numbers['skipped']} skipped; {without} without a requirement number")
    lines += [f"- Coverage ({item['report']}): {item['total_percent']}%" for item in result["coverage"]]
    if result["dependencies"]:
        known = {name for item in result["dependencies"] for name in item["vulnerabilities"]}
        lines.append(f"- Dependencies: {sum(item['packages'] for item in result['dependencies'])} packages, {len(known)} known vulnerabilities")
    if result["accessibility"]:
        pages = result["accessibility"]
        lines.append(f"- Accessibility: {len(pages)} pages, {sum(page['violations'] for page in pages)} violations, {sum(page['incomplete'] for page in pages)} to check by hand")
    lines.append(f"- Exceptions in force: {len(result['exceptions'])}")
    return lines


def table(head: list[str], rows: list[list[object]]) -> list[str]:
    cells = [[str(value).replace("|", "\\|") for value in row] for row in rows]
    return ["", f"| {' | '.join(head)} |", f"|{'---|' * len(head)}", *(f"| {' | '.join(row)} |" for row in cells)]


def as_text(result: dict) -> str:
    lines = [f"# Check results: {result['tag']}", "", f"Commit `{result['commit']}`, written {result['written']}.", *([result["run"]] if result["run"] else [])]
    lines += ["", "## Summary", "", *summary(result), "", "## Checks"]
    lines += table(["Check", "Runner", "Result", "Tool", "Command", "Started"], [
        [check["check"], check["runner"], "passed" if check["exit_code"] == 0 else "FAILED", check["tool_version"], f"`{check['command']}`", check["started"]]
        for check in result["checks"]])
    lines += table(["Runner", "Languages and package managers"], sorted({(c["runner"], ", ".join(f"{k} {v}" for k, v in c["languages"].items())) for c in result["checks"]}))
    for report in result["tests"]:
        lines += ["", f"## Tests: {report['report']}"]
        lines += table(["Requirement", "Test", "Result"], [
            [", ".join(test["requirements"]) or "-", test["name"], test["result"] + (f": {test['reason'] or 'no reason given'}" if test["result"] == "skipped" else "")]
            for test in report["tests"]])
    for item in result["coverage"]:
        lines += ["", f"## Coverage: {item['report']}", "", f"Total {item['total_percent']}%", *table(["File", "%"], [[name, value] for name, value in item["files"].items()])]
    if result["dependencies"]:
        lines += ["", "## Dependencies", *table(["Lockfile", "Packages", "Known vulnerabilities"], [[i["lockfile"], i["packages"], ", ".join(i["vulnerabilities"]) or "none"] for i in result["dependencies"]])]
    if result["accessibility"]:
        lines += ["", "## Accessibility", *table(["Page", "Standard", "Violations", "To check by hand"], [[p["page"], ", ".join(p["standard"]), p["violations"], p["incomplete"]] for p in result["accessibility"]])]
    if result["exceptions"]:
        lines += ["", "## Exceptions in force", *table(["Where", "Exception", "Reason", "Until"], [[e["where"], f"`{e['rule']}`", e["reason"] or "no reason given", e.get("until", "")] for e in result["exceptions"]])]
    lines += ["", "## Files", *table(["File", "SHA-256"], [*result["lockfiles"].items(), *([("sbom.cdx.json", result["sbom_sha256"])] if "sbom_sha256" in result else [])])]
    return "\n".join(lines) + "\n"


def collect(folder: Path, out: Path, notes: Path | None) -> int:
    if not folder.is_dir():
        raise ResultError(f"no such folder: {folder}")
    result = about_the_run() | read(folder) | {"exceptions": exceptions()}
    if not result["checks"]:
        raise ResultError(f"no check was noted in {folder}")
    out.mkdir(parents=True, exist_ok=True)
    (out / "check-results.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    (out / "check-results.md").write_text(as_text(result), encoding="utf-8", newline="\n")
    if notes:
        before = notes.read_text(encoding="utf-8").rstrip() if notes.is_file() else ""
        notes.write_text("\n".join([before, "", "## Checks", "", *summary(result)]).lstrip() + "\n", encoding="utf-8", newline="\n")
    print("\n".join(summary(result)))
    failed = [check["check"] for check in result["checks"] if check["exit_code"]]
    return 1 if failed or count(result["tests"])["failed"] else 0


def main(arguments: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parts = parser.add_subparsers(dest="part", required=True)
    one = parts.add_parser("run")
    one.add_argument("name")
    one.add_argument("--version", default="", help="the command that prints the tool's version")
    one.add_argument("--results", type=Path, default=Path("results"))
    one.add_argument("command", nargs="+")
    every = parts.add_parser("collect")
    every.add_argument("folder", type=Path)
    every.add_argument("--out", type=Path, required=True)
    every.add_argument("--notes", type=Path)
    asked = parser.parse_args(arguments)
    try:
        if asked.part == "run":
            return run_check(asked.name, asked.version, asked.command, asked.results)
        return collect(asked.folder, asked.out, asked.notes)
    except (ResultError, OSError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
