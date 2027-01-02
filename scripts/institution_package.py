# /// script
# requires-python = ">=3.12"
# ///
"""인터넷이 없는 기관 서버(Linux x86_64, systemd)에 설치할 묶음을 만든다. Python으로 만든 웹 앱용이다.

    uv run .aigenenv/scripts/institution_package.py <도입 폴더> --tag v1.0.0 --name rooms --app rooms.main:create_app --factory --before rooms.adapters.migrate

만드는 것: <도입 폴더>/설치/<이름>-<태그>.tar.gz. 안에는 Python, 앱, 라이브러리, 설정 틀, 서비스 등록, 웹서버 설정, 설치 뒤 확인이 있다.
라이브러리는 uv.lock의 해시로 확인해 받는다. 이 PC가 Windows나 macOS여도 서버용을 받는다.
"""

import argparse
import hashlib
import io
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

FORMS = Path(__file__).resolve().parent.parent / "institution" / "server"
NOT_NEEDED = ("tests", "test", "docs", "rules", ".aigenenv", ".github", ".claude", ".agents", ".opencode", ".codex", ".vscode", "adoption", "*.md")


class PackageError(Exception):
    """묶음을 만들 수 없다."""


def run(*command: str) -> bytes:
    done = subprocess.run(command, capture_output=True, check=False)
    if done.returncode:
        raise PackageError(f"{' '.join(command[:4])} 실패: {done.stderr.decode('utf-8', 'replace').strip()[-600:]}")
    return done.stdout


def pack(target: Path, parts: dict[Path, str]) -> None:
    def rooted(one: tarfile.TarInfo) -> tarfile.TarInfo | None:
        if "__pycache__" in one.name or one.name.endswith("EXTERNALLY-MANAGED"):
            return None
        one.uid = one.gid = 0
        one.uname = one.gname = "root"
        return one

    with tarfile.open(target, "w:gz") as file:
        for place, name in parts.items():
            file.add(place, name, filter=rooted)


def make(asked: argparse.Namespace, work: Path) -> Path:
    if not re.fullmatch(r"[a-z][a-z0-9-]{1,30}", asked.name):
        raise PackageError("--name은 영문 소문자로 시작하고 소문자, 숫자, -만 쓴다")
    commit = run("git", "rev-list", "-n", "1", asked.tag).decode().strip()
    title = f"{asked.name}-{asked.tag}"
    box = work / title
    box.mkdir()
    source = work / "app"
    with tarfile.open(fileobj=io.BytesIO(run("git", "archive", "--format=tar", commit, "--", ".", *(f":(exclude,top){one}" for one in NOT_NEEDED)))) as file:
        file.extractall(source, filter="data")
    for one in asked.add:
        if not Path(one).is_dir():
            raise PackageError(f"--add 폴더가 없다: {one}")
        shutil.copytree(one, source / one, dirs_exist_ok=True)

    needs = work / "requirements.txt"
    needs.write_bytes(run("uv", "export", "--quiet", "--project", str(source), "--locked", "--no-dev", "--no-emit-project", "--format", "requirements-txt"))
    run("uv", "pip", "install", "--quiet", "--target", str(work / "lib"), "--python-platform", "x86_64-manylinux_2_28", "--python-version", asked.python,
        "--only-binary", ":all:", "--require-hashes", "--no-deps", "--link-mode", "copy", "-r", str(needs))
    run("uv", "python", "install", "--quiet", "--no-bin", "--install-dir", str(work / "python"), f"cpython-{asked.python}-linux-x86_64-gnu")
    python = next(place for place in (work / "python").iterdir() if place.name.startswith("cpython-") and place.is_dir() and not place.is_symlink())

    pack(box / "python.tar.gz", {python: "python"})
    pack(box / "app.tar.gz", {source: "app", work / "lib": "lib"})
    home = f"/opt/{asked.name}/current"
    before = f"ExecStartPre={home}/python/bin/python3 -m {asked.before}\n" if asked.before else ""
    paths = f"{home}/lib:{home}/app/src" if (source / "src").is_dir() else f"{home}/lib:{home}/app"
    values = {"NAME": asked.name, "VERSION": asked.tag, "ZONE": asked.name.replace("-", "_"), "APP": asked.app + (" --factory" if asked.factory else ""),
              "BEFORE": before, "PYTHONPATH": paths, "HEALTH": asked.health, "FIRST": asked.first, "LOGIN": asked.login}
    values |= {"BIND": "0.0.0.0", "TRUST": "${WEB_SERVER}", "UPSTREAM": "app-server:8000", "APART": ". app-server는 앱 서버의 이름으로 바꾼다"} if asked.web_apart else {"BIND": "127.0.0.1", "TRUST": "127.0.0.1", "UPSTREAM": "127.0.0.1:8000", "APART": ""}  # noqa: S104 - 방화벽으로 웹서버만 들인다
    for form in FORMS.iterdir():
        text = re.sub(r"@([A-Z]+)@", lambda m: values[m[1]], form.read_text(encoding="utf-8"))
        (box / form.name).write_text(text, encoding="utf-8", newline="\n")
    example = source / ".env.example"
    if not example.is_file():
        raise PackageError(f"{asked.tag}에 .env.example이 없다")
    said = example.read_text(encoding="utf-8").rstrip() + "\n"
    if asked.web_apart:
        said += "# 웹서버의 주소. 이 주소에서 온 요청만 접속한 사람의 주소를 믿는다. 앱의 8000번 문도 방화벽에서 이 주소에만 연다\nWEB_SERVER=\n"
    (box / "env.example").write_text(said, encoding="utf-8", newline="\n")
    ddl = sorted((asked.folder / "설치").glob("ddl-*.sql"))
    for one in ddl:
        shutil.copy(one, box)
    sums = [f"{hashlib.sha256(one.read_bytes()).hexdigest()}  {one.name}" for one in sorted(box.iterdir())]
    (box / "SHA256SUMS").write_text("\n".join(sums) + "\n", encoding="utf-8", newline="\n")
    out = asked.folder / "설치" / f"{title}.tar.gz"
    out.parent.mkdir(parents=True, exist_ok=True)
    with tarfile.open(out, "w:gz", compresslevel=1) as file:  # 안의 큰 파일은 이미 압축되어 있다
        file.add(box, title)
    print(f"{out.name}: {out.stat().st_size / 1024 / 1024:.0f}MB, SHA-256 {hashlib.sha256(out.read_bytes()).hexdigest()}")
    print(f"커밋 {commit[:12]}, 라이브러리 {len(re.findall(r'^[a-zA-Z0-9]', needs.read_text(encoding='utf-8'), re.M))}개, DDL {len(ddl)}개")
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--name", required=True, help="서버의 폴더, 계정, 서비스 이름")
    parser.add_argument("--app", required=True, help="uvicorn에 넘길 이름")
    parser.add_argument("--factory", action="store_true")
    parser.add_argument("--before", help="앱을 시작하기 전에 돌릴 모듈(DB 버전 올리기)")
    parser.add_argument("--add", action="append", default=[], help="저장소에 없는, 빌드한 화면 폴더")
    parser.add_argument("--web-apart", action="store_true", help="웹서버와 앱을 다른 서버에 둔다")
    parser.add_argument("--python", default="3.12")
    parser.add_argument("--health", default="/healthz")
    parser.add_argument("--first", default="/login")
    parser.add_argument("--login", default="/login", help="로그인을 보내는 주소")
    asked = parser.parse_args()
    try:
        with tempfile.TemporaryDirectory() as work:
            make(asked, Path(work))
    except (PackageError, OSError) as error:
        print(f"멈춤: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # 영어 Windows에서도 한글을 출력한다
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
