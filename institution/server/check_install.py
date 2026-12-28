"""설치한 앱이 제대로 열리는지 본다. 이 서버에서 실행한다. 앱에 자료를 남기지 않는다.

    /opt/@NAME@/current/python/bin/python3 check_install.py https://<서버 이름>

인증서가 기관 안에서 만든 것이면 --ca <인증서 파일>을 붙인다.
"""

import argparse
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request


class Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_):
        return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("base")
    parser.add_argument("--ca")
    asked = parser.parse_args()
    base = asked.base.rstrip("/")
    if urllib.parse.urlsplit(base).scheme != "https":
        print("멈춤: https:// 주소로 확인한다", file=sys.stderr)
        return 2
    web = urllib.request.build_opener(Stay, urllib.request.HTTPSHandler(context=ssl.create_default_context(cafile=asked.ca)), urllib.request.ProxyHandler({}))

    def ask(address: str) -> tuple[int, dict]:
        try:
            with web.open(address, timeout=15) as answer:
                return answer.status, {k.lower(): v for k, v in answer.headers.items()}
        except urllib.error.HTTPError as answer:
            return answer.code, {k.lower(): v for k, v in answer.headers.items()}

    def plain_goes_to_https() -> bool:
        status, headers = ask("http" + base.removeprefix("https") + "/")
        return status in (301, 308) and headers.get("location", "").startswith("https://")

    checks = {
        "상태 확인 주소가 열린다": lambda: ask(base + "@HEALTH@")[0] == 200,
        "첫 화면이 열린다": lambda: ask(base + "@FIRST@")[0] == 200,
        "http로 들어오면 https로 바꾼다": plain_goes_to_https,
        "없는 주소는 404다": lambda: ask(base + "/no-such-page-7f3a")[0] == 404,
        "API 설명 화면이 닫혀 있다": lambda: all(ask(base + path)[0] in (403, 404) for path in ("/docs", "/redoc", "/openapi.json")),
        "파일 종류를 추측하지 못하게 하는 헤더가 있다": lambda: ask(base + "@FIRST@")[1].get("x-content-type-options") == "nosniff",
        "서버 프로그램의 버전이 보이지 않는다": lambda: not any(c.isdigit() for c in ask(base + "/")[1].get("server", "")),
    }
    failed = 0
    for name, check in checks.items():
        try:
            good, why = check(), ""
        except (OSError, ValueError) as error:
            good, why = False, f" ({type(error).__name__}: {error})"
        failed += not good
        print(f"{'성공' if good else '실패'}  {name}{why}")
    print("관리자 화면은 허용하지 않은 PC에서 열어 보아 막히는지 사람이 확인한다")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    sys.exit(main())
