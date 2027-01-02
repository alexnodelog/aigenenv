"""A project's coding agent can use an open model on this PC, run by Ollama, instead of a company's.

Two ways (pc.Project.use): "pc", where the agent is otherwise as usual and the human may turn to a company's model inside it, and "only",
where each host also turns off what its agent sends or fetches by itself. The human's own MCP servers and plugins stay as they are.
"""

import json
import os
import re
import urllib.error
import urllib.request

import pc

USES = {"company": "상용 AI 모델", "pc": "오픈소스 모델", "only": "오픈소스 모델 전용"}
ABOUT = {
    "company": "상용 AI 모델 (Claude, GPT처럼 회사 서버에서 답하는 모델)",
    "pc": "오픈소스 모델 (Ollama로 내 PC에서 답하는 모델. 상용 AI 모델로 언제든 전환)",
    "only": "오픈소스 모델 전용 (상용 AI 모델로 보내지 않음. AI의 웹 검색도 꺼짐)",
}
CHANGE = '바탕 화면의 프로젝트 아이콘을 누르고 "1: 설정 바꾸기"'  # where the human changes it
ONLY = ("오픈소스 모델 전용은 바탕 화면의 이 프로젝트 아이콘으로 열 때만 지켜집니다."
        " 코딩 에이전트를 직접 켜거나 VS Code에서 열면 상용 AI 모델이 답할 수 있습니다.")
NONE = "Ollama가 켜져 있지 않거나, 코딩 에이전트에 쓸 수 있는 모델이 없습니다."
AGENTS = ("opencode", "copilot", "codex", "claude")  # Antigravity has no official way to use another model
ADDRESS = "http://127.0.0.1:11434"
CONTEXT = 64_000  # tokens Ollama has to read at once: the first request, with the rules in it, takes 30,000 to 40,000
OUTPUT = 8_000
FEWEST = 60_000


def ask(path: str, question: dict | None = None, seconds: int = 5) -> dict:
    data = None if question is None else json.dumps(question).encode()
    request = urllib.request.Request(ADDRESS + path, data, {"Content-Type": "application/json"})  # noqa: S310 - a fixed address
    # Never through the organisation's proxy, which would not find this PC.
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=seconds) as answer:
        return json.loads(answer.read())


def models() -> list[str]:
    """Those that run on this PC and can use tools. Empty when Ollama does not answer."""
    try:
        found = ask("/api/tags").get("models") or []
    except (OSError, ValueError):
        return []
    return [
        model["name"] for model in found
        if not model.get("remote_host") and not model.get("remote_model")  # Ollama's cloud models are in the same list
        and "tools" in model.get("capabilities", ["tools"]) and re.fullmatch(r"[\w.:/-]+", model["name"])
    ]


def check(model: str) -> None:
    here = models()
    if not here:
        raise pc.SetupError(f"이 프로젝트는 오픈소스 모델({model})을 쓰는데, {NONE}\nOllama를 켜고 다시 여세요(매뉴얼 11). 다른 모델을 쓰려면 {CHANGE}를 고르세요.")
    if model not in here:
        raise pc.SetupError(f"이 프로젝트가 쓰는 오픈소스 모델이 이 PC에 없습니다: {model}\n"
                            f"받으려면 ollama pull {model} 을 실행하고, 다른 모델로 바꾸려면 {CHANGE}를 고르세요.")


def load(model: str) -> int:
    """Has Ollama load the model, which the first question would do anyway. How many tokens it reads at once, 0 if it does not say."""
    try:
        ask("/api/generate", {"model": model}, 900)
        running = ask("/api/ps").get("models") or []
    except urllib.error.HTTPError as error:
        raise pc.SetupError(f"Ollama가 모델을 켜지 못했습니다: {model}\n{error.read().decode('utf-8', 'replace')[:300]}") from None
    except (OSError, ValueError) as error:
        raise pc.SetupError(f"Ollama가 모델을 켜지 못했습니다: {model}\n{error}") from None
    return next((each.get("context_length") or 0 for each in running if each.get("name") == model), 0)


def environment() -> dict[str, str]:
    """An organisation's proxy would otherwise get what is meant for this PC."""
    own = os.environ.get("NO_PROXY") or os.environ.get("no_proxy") or ""
    names = ",".join([*([own] if own else []), "127.0.0.1", "localhost"])
    return {"NO_PROXY": names} | ({} if pc.WINDOWS else {"no_proxy": names})
