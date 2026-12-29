"""Local only: a project's coding agent talks to a model of Ollama's on this PC and to no company's.

Each host turns off what its agent sends or fetches by itself. The human's own MCP servers and plugins stay as they are.
"""

import json
import os
import re
import urllib.error
import urllib.request

import pc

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
        raise pc.SetupError("로컬 전용 프로젝트인데 Ollama가 켜져 있지 않거나 받아 둔 모델이 없습니다. Ollama를 켜고 다시 여세요(매뉴얼 11).")
    if model not in here:
        raise pc.SetupError(f"로컬 전용으로 정한 모델이 이 PC에 없습니다: {model}\n"
                            f"받으려면 ollama pull {model} 을 실행하고, 다른 모델로 바꾸려면 바탕 화면의 AIGenEnv에서 \"로컬 전용 켜고 끄기\"를 고르세요.")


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
