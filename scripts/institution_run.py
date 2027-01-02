# /// script
# requires-python = ">=3.12"
# ///
"""따로 띄운 앱에 점검 도구를 돌리고 나온 그대로를 <도입 폴더>/근거/원본에 둔다. Docker가 필요하고, 사람이 터미널에서 실행한다.

    uv run .aigenenv/scripts/institution_run.py <도입 폴더>
    uv run .aigenenv/scripts/institution_run.py <도입 폴더> --only probe,zap

probe: 공격 도구가 못 보는 것(파일 목록, 오류 화면, 숨은 주소, 관리자 화면, 쿠키)
zap: 공격 시험
pages: 접근성, 브라우저 셋과 두 화면 크기, 화면 그림, 뜨는 시간, HTML과 CSS 표준
load: 여러 사람이 함께 쓸 때의 속도
앱에 실제로 공격을 보낸다. 지어낸 자료만 든 앱에 쓴다. localhost가 아닌 주소는 거절한다.
"""

import argparse
import base64
import hashlib
import http.client
import http.cookies
import io
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tarfile
import threading
import time
import tomllib
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlencode, urlsplit

ZAP = "zaproxy/zap-stable:2.17.1@sha256:d0fa70b1d435b883ed66ab97f8b50a5406dc75e9fbaeef80a8884293c8f9437c"
BROWSERS = "mcr.microsoft.com/playwright:v1.66.1-noble@sha256:6e51ecafc37cbc4a35e851b5610767561f89e7f0de7d2e91032b74a24f854199"
LOCUST = "locust==2.48.0"
PACKAGES = {
    "playwright-core": ("1.66.1", "lP5efAl+gYWinAxY57w9Nmrx84KG5xTxwNkMp+wygEFVXHLLjSIoVqRqW0DgJlLcTdr4qOKjyiyMb3tLHxJBAg=="),
    "axe-core": ("4.14.1", "FHfa+lmNjQZfJz1q8wKqIDwC6DExcHt/pkjNQb09a3NPjCKg2rhu5qb2S4r76ASyFNNtuFooJpZe37OgudVGtQ=="),
    "vnu-jar": ("26.12.22", "2wQDd2KJux5itvgwh+f1uND8lwLHFhfOgLL8TrXzgKxr4erSnTvJoijp+TyWm2pjcd1zofj4vHaFmjQEcW256Q=="),
}
LEAK = re.compile(r"Traceback \(most recent|\bat .+\.(?:js|ts|py|java):\d+|File \"/|node_modules/|site-packages|SQLSTATE|sqlite3\.|psycopg|(?:uvicorn|nginx|apache|express|next\.js)/?\s?\d", re.I)
ADMIN = ("/admin", "/admin/", "/administrator", "/manager", "/manage", "/adm", "/admin/login", "/api/admin", "/api/v1/admin")
HIDDEN = ("/.env", "/.git/HEAD", "/.git/config", "/openapi.json", "/docs", "/redoc", "/server-status", "/backup.zip", "/.DS_Store", "/package.json")
FOLDERS = ("/static/", "/files/", "/assets/", "/uploads/", "/images/", "/_next/", "/_next/static/")

PAGES = r"""
const { chromium, firefox, webkit, devices } = require("/tools/playwright-core/package");
const fs = require("fs");
const set = JSON.parse(fs.readFileSync("/out/pages-input.json", "utf8"));
const axe = fs.readFileSync("/tools/axe-core/package/axe.min.js", "utf8");
const korean = JSON.parse(fs.readFileSync("/tools/axe-core/package/locales/ko.json", "utf8"));
const engines = { chromium, firefox, webkit };
const sizes = { PC: { viewport: { width: 1280, height: 800 } }, phone: { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2 } };
(async () => {
  const found = [];
  for (const [engine, launcher] of Object.entries(engines)) {
    const browser = await launcher.launch();
    for (const [size, options] of Object.entries(sizes)) {
      const context = await browser.newContext(options);
      if (set.cookie) await context.addCookies([{ ...set.cookie, url: set.base }]);
      for (const [index, path] of set.pages.entries()) {
        const page = await context.newPage();
        const errors = [];
        page.on("pageerror", (e) => errors.push(String(e).slice(0, 200)));
        page.on("console", (m) => m.type() === "error" && errors.push(m.text().slice(0, 200)));
        const row = { engine, size, path, errors };
        try {
          const answer = await page.goto(set.base + path, { waitUntil: "load", timeout: 20000 });
          row.status = answer.status();
          row.landed = new URL(page.url()).pathname;
          row.sideways = await page.evaluate(() => document.documentElement.scrollWidth > innerWidth + 1);
          row.plugins = await page.evaluate(() => document.querySelectorAll("object,embed,applet").length);
          const html = (answer.headers()["content-type"] || "").includes("html");
          row.errors = html ? [...errors] : []; // 화면을 찍는 도구가 스스로 내는 오류는 앱의 오류가 아니다
          row.html = html;
          await page.screenshot({ path: `/out/shots/${index + 1}-${engine}-${size}.png`, fullPage: true });
          if (engine === "chromium" && html) {
            if (size === "PC") {
              fs.writeFileSync(`/out/html/${index + 1}.html`, await answer.text());
              Object.assign(row, await page.evaluate(() => {
                const n = performance.getEntriesByType("navigation")[0];
                return { ms: Math.round(n.loadEventEnd), bytes: n.transferSize + performance.getEntriesByType("resource").reduce((a, r) => a + r.transferSize, 0) };
              }));
            }
            await page.evaluate(axe);
            await page.evaluate((locale) => axe.configure({ locale }), korean);
            const said = await page.evaluate(() => axe.run(document, { runOnly: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"] }));
            row.axe = { violations: said.violations.map((v) => ({ id: v.id, help: v.help, count: v.nodes.length })), incomplete: said.incomplete.map((v) => v.id) };
          }
        } catch (e) { row.errors = [...errors, "열지 못함: " + String(e).split("\n")[0]]; }
        found.push(row);
        await page.close();
      }
      await context.close();
    }
    await browser.close();
  }
  fs.writeFileSync("/out/pages.json", JSON.stringify(found, null, 1));
})().catch((e) => { console.error(e); process.exit(1); });
"""

LOAD = '''import json, os
from locust import HttpUser, between, task

SET = json.loads(os.environ["CHECK_SET"])


class Visitor(HttpUser):
    host = SET["base"]
    wait_time = between(0.5, 1.5)

    def on_start(self):
        self.turn = 0

    @task
    def next_page(self):
        path = SET["pages"][self.turn % len(SET["pages"])]
        self.turn += 1
        with self.client.get(path, headers=SET["headers"], allow_redirects=False, name=path, catch_response=True) as answer:
            if answer.status_code >= 400:
                answer.failure(f"HTTP {answer.status_code}")
'''


class CheckError(Exception):
    """점검을 이어 갈 수 없다."""


def changed_since(commit: str, folder: Path) -> bool:
    """그 커밋 뒤에 코드가 바뀌었는가. 문서와 도입 폴더만 바뀐 것은 괜찮다."""
    place, here = folder.resolve(), Path.cwd()
    mine = [f":(exclude){place.relative_to(here).as_posix()}"] if place.is_relative_to(here) else []
    done = subprocess.run(["git", "diff", "--quiet", commit, "--", ".", ":(exclude,glob)**/*.md", *mine], check=False)
    if done.returncode > 1:
        raise CheckError(f"git으로 {commit}과 비교하지 못했다")
    return done.returncode == 1


class Hidden(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.found: dict[str, str] = {}

    def handle_starttag(self, tag: str, attrs: list) -> None:
        have = dict(attrs)
        if tag == "input" and have.get("type") == "hidden" and have.get("name"):
            self.found[have["name"]] = have.get("value") or ""


class App:
    def __init__(self, given: dict) -> None:
        self.base = given["base"].rstrip("/")
        self.at = urlsplit(self.base)
        if self.at.hostname not in ("localhost", "127.0.0.1", "::1"):
            raise CheckError(f"{self.base}: 이 PC에 따로 띄운 앱(localhost)만 점검한다")
        self.given = given
        self.jar: dict[str, str] = {}
        self.set_at_login: list[str] = []

    def ask(self, method: str, path: str, headers: dict | None = None, body: str | None = None) -> tuple[int, list, str]:
        kind = http.client.HTTPSConnection if self.at.scheme == "https" else http.client.HTTPConnection
        link = kind(self.at.hostname, self.at.port, timeout=15)
        try:
            link.request(method, path, body, headers or {})
            answer = link.getresponse()
            return answer.status, answer.getheaders(), answer.read(300_000).decode("utf-8", "replace")
        finally:
            link.close()

    def headers(self) -> dict:
        return {"Cookie": "; ".join(f"{k}={v}" for k, v in self.jar.items())} if self.jar else {}

    def _keep(self, headers: list) -> list[str]:
        lines = [v for k, v in headers if k.lower() == "set-cookie"]
        for line in lines:
            self.jar |= {k: v.value for k, v in http.cookies.SimpleCookie(line).items()}
        return lines

    def sign_in(self) -> None:
        login = self.given.get("login")
        if not login:
            return
        _, headers, text = self.ask("GET", login["page"])
        self._keep(headers)
        before = dict(self.jar)
        page = Hidden()
        page.feed(text)
        form = login["form"] if login["json"] else page.found | login["form"]
        kind = "application/json" if login["json"] else "application/x-www-form-urlencoded"
        body = json.dumps(form) if login["json"] else urlencode(form)
        status, headers, _ = self.ask("POST", login["send"], self.headers() | {"Content-Type": kind, "Origin": self.base}, body)
        self.set_at_login = self._keep(headers)
        if login["cookie"] not in self.jar or self.jar[login["cookie"]] == before.get(login["cookie"]):
            raise CheckError(f"로그인하지 못했다(HTTP {status}). 점검.toml의 [login]을 확인한다")
        self.jar = {login["cookie"]: self.jar[login["cookie"]]}


def probe(app: App, out: Path) -> None:
    found = []

    def add(item: str, where: str, what: str) -> None:
        found.append({"item": item, "where": where, "what": what})

    me = app.headers()
    asked = 0
    missing = app.ask("GET", "/no-such-page-7f3a", me)[2]
    for path in FOLDERS:
        status, _, text = app.ask("GET", path, me)
        asked += 1
        if status == 200 and re.search(r"Index of /|Directory listing|Parent Directory", text):
            add("DI", path, "파일 목록이 보임")
    strange = [("GET", "/no-such-page-7f3a", None), ("GET", "/%ff%00", None), *(("GET", path, None) for path in app.given.get("wrong", []))]
    if app.given.get("login"):
        strange.append(("POST", app.given["login"]["send"], "{"))
    for method, path, body in strange:
        status, _, text = app.ask(method, path, me | ({"Content-Type": "application/json"} if body else {}), body)
        asked += 1
        if LEAK.search(text) or status >= 500:
            add("EP", f"{method} {path}", f"HTTP {status}" + (", 오류 화면에 내부 정보" if LEAK.search(text) else ""))
    for name, value in app.ask("GET", app.given["pages"][0], me)[1]:
        if name.lower() in ("server", "x-powered-by") and re.search(r"\d", value):
            add("IL", name, "서버 프로그램의 버전이 보임")
    for path in HIDDEN:
        status, _, text = app.ask("GET", path)
        asked += 1
        if status == 200 and text != missing:
            add("IL", path, "로그인 없이 열림")
    for method in ("TRACE", "PUT", "DELETE"):
        status, _, _ = app.ask(method, app.given["pages"][0], me)
        asked += 1
        if status < 400:
            add("WM", f"{method} {app.given['pages'][0]}", f"HTTP {status}")
    for path in ADMIN:
        for who, headers in (("로그인 없이", {}), ("보통 사용자로", me)):
            status, _, text = app.ask("GET", path, headers)
            asked += 1
            if status == 200 and text != missing:
                add("AE", path, f"{who} 열림")
                break
    for line in app.set_at_login:
        lack = [flag for flag in ("HttpOnly", "Secure", "SameSite") if flag.lower() not in line.lower()]
        if lack:
            add("IS", f"{line.split('=')[0]} 쿠키", f"{', '.join(lack)} 없음")
    (out / "probe.json").write_text(json.dumps({"asked": asked, "signed_in": bool(app.jar), "found": found}, ensure_ascii=False, indent=1), encoding="utf-8")


def docker(image: str, mounts: dict[Path, str], *command: str, base: str, extra: tuple = ()) -> subprocess.CompletedProcess:
    network = ["--network", "host"] if sys.platform == "linux" else []
    volumes = [part for place, inside in mounts.items() for part in ("-v", f"{place.resolve()}:{inside}")]
    person = ["--user", f"{os.getuid()}:{os.getgid()}", "-e", "HOME=/tmp"] if hasattr(os, "getuid") else []
    return subprocess.run(["docker", "run", "--rm", *network, *person, *volumes, *extra, image, *command], check=False)


def inside(app: App) -> str:
    """컨테이너에서 보는 앱 주소. Windows와 macOS의 Docker Desktop은 localhost가 다르다."""
    return app.base if sys.platform == "linux" else app.base.replace(app.at.hostname, "host.docker.internal")


def package(name: str, cache: Path) -> Path:
    version, digest = PACKAGES[name]
    place = cache / name
    if not (place / "package").is_dir():
        with urllib.request.urlopen(f"https://registry.npmjs.org/{name}/-/{name}-{version}.tgz", timeout=60) as answer:  # noqa: S310 - 주소가 고정되어 있다
            data = answer.read()
        if base64.b64encode(hashlib.sha512(data).digest()).decode() != digest:
            raise CheckError(f"{name}: 받은 파일의 해시가 다르다")
        with tarfile.open(fileobj=io.BytesIO(data)) as file:
            file.extractall(place, filter="data")
    return place


def zap(app: App, out: Path) -> None:
    here = inside(app)
    rules = [{"description": "session", "matchType": "req_header", "matchString": "Cookie", "matchRegex": False, "replacementString": app.headers()["Cookie"]}] if app.jar else []
    plan = {"env": {"contexts": [{"name": "app", "urls": [here + page for page in app.given["pages"]], "includePaths": [re.escape(here) + "/.*"]}],
                    "parameters": {"failOnError": True, "progressToStdout": True}},
            "jobs": [*([{"type": "replacer", "rules": rules}] if rules else []), {"type": "passiveScan-config", "parameters": {"maxAlertsPerRule": 10}},
                     {"type": "requestor", "requests": [{"url": here + page, "method": "GET"} for page in app.given["pages"]]},
                     {"type": "spider", "parameters": {"maxDuration": 2}}, {"type": "passiveScan-wait", "parameters": {"maxDuration": 2}},
                     {"type": "activeScan", "parameters": {"maxScanDurationInMins": 20, "threadPerHost": 8}},
                     {"type": "report", "parameters": {"template": "traditional-json", "reportDir": "/zap/wrk", "reportFile": "zap.json"}}]}
    (out / "zap-plan.yaml").write_text(json.dumps(plan, ensure_ascii=False), encoding="utf-8")  # JSON은 YAML로도 읽힌다
    (out / "zap.json").unlink(missing_ok=True)
    with socket.socket() as spare:  # ZAP이 쓰는 8080은 앱이 쓰고 있을 수 있다
        spare.bind(("127.0.0.1", 0))
        port = str(spare.getsockname()[1])
    done = docker(ZAP, {out: "/zap/wrk"}, "zap.sh", "-dir", "/tmp/zap", "-port", port, "-cmd", "-autorun", "/zap/wrk/zap-plan.yaml", base=here)  # noqa: S108 - 컨테이너 안의 폴더
    (out / "zap-plan.yaml").unlink()  # 세션 값이 들어 있다
    if not (out / "zap.json").is_file():
        raise CheckError(f"ZAP이 결과를 남기지 않았다(종료 코드 {done.returncode})")


def pages(app: App, out: Path) -> None:
    cache = Path.home() / ".cache" / "aigenenv-check"
    for name in PACKAGES:
        package(name, cache)
    for name in ("shots", "html"):
        shutil.rmtree(out / name, ignore_errors=True)
        (out / name).mkdir()
    (out / "pages.json").unlink(missing_ok=True)
    cookie = [{"name": k, "value": v} for k, v in app.jar.items()]
    (out / "pages-input.json").write_text(json.dumps({"base": inside(app), "pages": app.given["pages"], "cookie": cookie[0] if cookie else None}), encoding="utf-8")
    (out / "pages.js").write_text(PAGES, encoding="utf-8")
    done = docker(BROWSERS, {out: "/out", cache: "/tools"}, "node", "/out/pages.js", base=inside(app), extra=("--ipc=host",))
    for name in ("pages-input.json", "pages.js"):
        (out / name).unlink()
    if done.returncode or not (out / "pages.json").is_file():
        raise CheckError("브라우저 점검이 끝나지 않았다")
    if not any((out / "html").iterdir()):
        raise CheckError("HTML을 받은 화면이 없다")
    with (out / "vnu.json").open("w", encoding="utf-8") as file:
        jar = next((cache / "vnu-jar").rglob("vnu.jar")).relative_to(cache).as_posix()
        user = ["--user", f"{os.getuid()}:{os.getgid()}"] if hasattr(os, "getuid") else []
        subprocess.run(["docker", "run", "--rm", *user, "-v", f"{(out / 'html').resolve()}:/html:ro", "-v", f"{cache.resolve()}:/tools:ro", ZAP,
                        "java", "-jar", f"/tools/{jar}", "--format", "json", "--stdout", "--exit-zero-always", "--also-check-css", "/html"], stdout=file, check=True)
    json.loads((out / "vnu.json").read_text(encoding="utf-8"))


def app_processes(port: int) -> set[int]:
    """이 포트를 여는 프로세스와 그 자식(Linux)."""
    sockets = {line.split()[9] for table in Path("/proc/net").glob("tcp*") for line in table.read_text().splitlines()[1:]
               if line.split()[3] == "0A" and int(line.split()[1].rsplit(":", 1)[1], 16) == port}
    parents, found = {}, set()
    for place in Path("/proc").glob("[0-9]*"):
        try:
            parents[int(place.name)] = int((place / "stat").read_text().rsplit(")", 1)[1].split()[1])
            if any(os.readlink(link) in {f"socket:[{one}]" for one in sockets} for link in (place / "fd").iterdir()):
                found.add(int(place.name))
        except OSError:
            continue  # 끝났거나 다른 사람의 프로세스
    while more := {child for child, parent in parents.items() if parent in found} - found:
        found |= more
    return found


def watch(port: int, stop: threading.Event, best: dict) -> None:
    mine = app_processes(port)
    before = None
    while mine and not stop.wait(1):
        ticks = pages_used = 0
        for one in mine:
            try:
                said = Path(f"/proc/{one}/stat").read_text().rsplit(")", 1)[1].split()
            except OSError:
                continue
            ticks, pages_used = ticks + int(said[11]) + int(said[12]), pages_used + int(said[21])
        now = time.monotonic()
        if before:
            best["cpu"] = max(best.get("cpu", 0), round((ticks - before[0]) / os.sysconf("SC_CLK_TCK") / (now - before[1]) * 100))
        best["memory"] = max(best.get("memory", 0), round(pages_used * os.sysconf("SC_PAGE_SIZE") / 1024 / 1024))
        before = ticks, now


def load(app: App, out: Path) -> None:
    script = out / "load.py"
    script.write_text(LOAD, encoding="utf-8")
    given = {"base": app.base, "pages": app.given["pages"], "headers": app.headers()}
    users = app.given["users"]
    stop, used = threading.Event(), {}
    watcher = threading.Thread(target=watch, args=(app.at.port, stop, used))
    if sys.platform == "linux":
        watcher.start()
    done = subprocess.run(["uvx", LOCUST, "-f", str(script), "--headless", "-u", str(users), "-r", str(max(1, users // 5)), "-t", f"{app.given['seconds']}s", "--csv", str(out / "load"), "--only-summary"],
                          env=os.environ | {"CHECK_SET": json.dumps(given)}, check=False)
    stop.set()
    if sys.platform == "linux":
        watcher.join()
    script.unlink()
    (out / "usage.json").unlink(missing_ok=True)
    if used:
        (out / "usage.json").write_text(json.dumps(used), encoding="utf-8")
    if done.returncode not in (0, 1) or not (out / "load_stats.csv").is_file():
        raise CheckError(f"부하 시험이 끝나지 않았다(종료 코드 {done.returncode})")


STEPS = {"probe": probe, "zap": zap, "pages": pages, "load": load}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--only", default=",".join(STEPS))
    asked = parser.parse_args()
    given = tomllib.loads((asked.folder / "점검.toml").read_text(encoding="utf-8"))
    out = asked.folder / "근거" / "원본"
    out.mkdir(parents=True, exist_ok=True)
    notes = json.loads((out / "run.json").read_text(encoding="utf-8")) if (out / "run.json").is_file() else {}
    commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=False).stdout.strip()
    try:
        if set(asked.only.split(",")) - set(STEPS):
            raise CheckError(f"단계 이름은 {', '.join(STEPS)}")
        if changed_since(commit, asked.folder):
            raise CheckError("커밋하지 않은 코드가 있다. 커밋한 버전을 띄우고 다시 실행한다")
        for name in asked.only.split(","):
            app = App(given)
            app.sign_in()  # 단계마다 새로 로그인한다. 공격 시험이 세션을 끝낼 수 있다
            opened = {page: app.ask("GET", page, app.headers())[0] for page in given["pages"]}
            if bad := {page: status for page, status in opened.items() if status != 200}:
                raise CheckError(f"열리지 않는 화면이 있다: {bad}")
            print(f"== {name}", flush=True)
            start = time.monotonic()
            STEPS[name](app, out)
            notes[name] = {"commit": commit, "date": time.strftime("%Y-%m-%d"), "seconds": round(time.monotonic() - start), "signed_in": bool(app.jar), "pages": len(given["pages"]), "users": given["users"], "duration": given["seconds"],
                           "seconds_95": given["seconds_95"], "failures": given["failures"], "from_prd": given["from_prd"]}
            (out / "run.json").write_text(json.dumps(notes, indent=1), encoding="utf-8")
    except ConnectionRefusedError:
        print(f"멈춤: {given['base']}에 앱이 떠 있지 않다. 앱을 먼저 띄운다", file=sys.stderr)
        return 2
    except (CheckError, OSError) as error:
        print(f"멈춤: {error}", file=sys.stderr)
        return 2
    print("끝. 결과를 문서에 넣으려면 institution_results.py를 실행한다")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # 영어 Windows에서도 한글을 출력한다
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
