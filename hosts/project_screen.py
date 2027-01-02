"""What a project's desktop icon asks before it opens: as last time with Enter, or with another coding agent, AI model, account or window.

The choices count only when the human opens the project with them. Closing the window before leaves everything as it was.
"""

from dataclasses import replace
from pathlib import Path

import account
import fence
import limit
import local_model
import pc
import window
from local_model import ONLY, USES
from menu import installed_agents
from set_up_project import (
    HOSTS,
    NO_PROMISE,
    PLACES,
    about_change,
    ask_pc_model,
    change_place,
    load_project,
    parse,
    run,
)

STEPS = 4
INSTALL = '바탕 화면의 AIGenEnv에서 "코딩 에이전트나 도구 더 설치하기"'


def pick(title: str, keep: str, answers: list[str]) -> int | None:
    """None: Enter alone, which leaves it as it is."""
    print(f"\n{title} (Enter: 그대로 {keep})" if keep else f"\n{title}")
    count = len(answers) or 1  # without a list the title says what 1 is
    for number, answer in enumerate(answers, 1):
        print(f"  {number}. {answer}")
    while text := input("번호: ").strip():
        if text.isascii() and text.isdigit() and 1 <= int(text) <= count:
            return int(text) - 1
        print(f"Enter만 누르거나 1부터 {count}까지의 번호를 적으세요." if count > 1 else "Enter만 누르거나 1을 적으세요.")
    return None


def opens(enter: str, one: str) -> bool:
    return pick(f"Enter: {enter}\n1: {one}", "", []) is None


def model_of(project: pc.Project) -> str:
    return USES[project.use] + (f" ({project.local})" if project.local else "")


def show(title: str, project: pc.Project, signing_in: bool = False) -> None:
    who = "쓰지 않음 (내 PC의 모델이 답함)" if project.local else "다른 계정으로 로그인" if signing_in else account.name(project.agent)
    print(f"\n{title}")
    print(f"  코딩 에이전트: {HOSTS[project.agent].NAME}{'' if project.isolated else ' (보호 없이 사용)'}")
    print(f"  AI 모델: {model_of(project)}")
    print(f"  계정: {who}")
    print(f"  여는 화면: {PLACES[project.opens_in]}")
    if project.only:
        print(f"\n{ONLY}")


def step_agent(wish: pc.Project) -> pc.Project:
    others, here = [name for name in HOSTS if name != wish.agent], installed_agents()
    answers = [HOSTS[name].NAME + ("" if name in here else " (설치되어 있지 않음)") for name in others]
    while True:
        chosen = pick(f"[1/{STEPS}] 코딩 에이전트", HOSTS[wish.agent].NAME, answers)
        if chosen is None:
            return wish
        agent = others[chosen]
        if agent not in here:
            print(f"\n{HOSTS[agent].NAME}은(는) 이 PC에 없습니다. 쓰려면 이 창을 닫고 {INSTALL}를 고르세요.")
            continue
        reason = fence.problem(agent) if wish.isolated else ""
        if reason:
            print(f"\n이 PC에서는 {HOSTS[agent].NAME}의 보호를 켤 수 없습니다. {reason}\n보호까지 설치하려면 이 창을 닫고 {INSTALL}를 고르세요.")
            if pick("어떻게 할까요? (Enter: 다른 코딩 에이전트 고르기)", "", [f"보호 없이 쓰기 (승인과 차단은 {HOSTS[agent].NAME}의 내 설정을 따릅니다)"]) is None:
                continue
        return replace(wish, agent=agent, isolated=wish.isolated and not reason)


def step_model(wish: pc.Project) -> pc.Project:
    title = f"[2/{STEPS}] AI 모델"
    if wish.agent not in local_model.AGENTS:
        print(f"\n{title}: 건너뜁니다. {HOSTS[wish.agent].NAME}은(는) 오픈소스 모델을 지원하지 않아 상용 AI 모델만 씁니다."
              " 오픈소스 모델을 쓰려면 다른 코딩 에이전트로 전환하세요.")
        return replace(wish, use="company")
    if wish.only and not wish.isolated:
        print(f"\n{NO_PROMISE}")
        wish = replace(wish, use="pc")
    uses = [use for use in USES if use != wish.use]
    models = local_model.models()
    more = [f"다른 오픈소스 모델 고르기 (지금 {wish.local})"] if wish.local and len(models) > 1 else []
    while True:
        chosen = pick(title, model_of(wish), [*(local_model.ABOUT[use] for use in uses), *more])
        if chosen is None:
            return wish
        use = uses[chosen] if chosen < len(uses) else wish.use
        if use == "company":
            return replace(wish, use=use)
        if use == "only" and not wish.isolated:
            print(f"\n{NO_PROMISE}\n전용을 쓰려면 이 창을 닫고 {INSTALL}를 고르세요."
                  " 설치 질문에서 1번이나 2번을 고르고, 끝에 이 프로젝트의 보호를 켤지 물으면 y를 누르세요."
                  " 지금 설치를 그대로 쓰려면 Enter나 다른 번호를 고르세요.")
            continue
        models = models or local_model.models()  # the human may have started Ollama meanwhile
        if not models:
            print(f"\n{local_model.NONE} 매뉴얼 11을 보고 준비한 뒤 다시 고르세요.")
            continue
        return replace(wish, use=use, model=wish.local if wish.local in models and chosen < len(uses) else ask_pc_model(models, wish.model))


def step_account(wish: pc.Project) -> bool:
    title = f"[3/{STEPS}] 계정"
    if wish.local:
        print(f"\n{title}: 건너뜁니다. 오픈소스 모델은 계정 없이 씁니다.")
        return False
    return pick(title, account.name(wish.agent), ["다른 계정으로 로그인"]) is not None


def step_place(wish: pc.Project) -> pc.Project:
    title = f"[4/{STEPS}] 여는 화면"
    if wish.local:
        print(f"\n{title}: 건너뜁니다. 오픈소스 모델은 {PLACES['terminal']}에서만 쓸 수 있습니다.")
        return wish
    other = "terminal" if wish.place == "vscode" else "vscode"
    about = f" ({HOSTS[wish.agent].NAME.removesuffix(' CLI')} 확장이 있어야 합니다. 매뉴얼 03)" if other == "vscode" else ""
    while pick(title, PLACES[wish.place], [PLACES[other] + about]) is not None:
        try:
            if other == "vscode":
                window.find_code()
            return replace(wish, place=other)
        except pc.SetupError as error:
            print(f"\n{error}")
    return wish


def set_up_again(now: pc.Project, wish: pc.Project) -> None:
    if (now.agent, now.use, now.local, now.isolated) != (wish.agent, wish.use, wish.local, wish.isolated):
        options = ["--agent", wish.agent, "--use", wish.use, *(["--pc-model", wish.model] if wish.local else [])]
        options += [] if wish.isolated else ["--not-isolated"]
        run(parse([str(wish.repo), *options, "--yes", "--no-shortcut"]), brief=True)
    if now.place != wish.place:
        change_place(wish.repo, wish.place)


def change(now: pc.Project) -> bool:
    """Whether the project opens now. False: back to the first screen."""
    wish = step_model(step_agent(now))
    signing_in = step_account(wish)
    wish = step_place(wish)
    show("이렇게 엽니다", wish, signing_in)
    if now.agent != wish.agent:
        print(f"\n{HOSTS[now.agent].NAME}의 창이 아직 열려 있으면 먼저 닫으세요.")
    if notice := about_change(now, wish):
        print(f"\n{notice}")
    if signing_in and wish.place == "vscode" and wish.agent in window.SETTINGS:
        print(f"\nVS Code의 {HOSTS[wish.agent].NAME} 칸은 VS Code에서 로그인한 계정을 따로 씁니다. 그 계정은 VS Code의 계정 메뉴에서 바꾸세요.")
    if not opens("열기", "다시 고르기"):
        return False
    try:
        set_up_again(now, wish)
        if signing_in:
            account.sign_in(wish)
    except (pc.SetupError, OSError) as error:
        print(f"\n오류: {error}")
        return False
    return True


def ask(repo: Path) -> None:
    """Returns when the project is to open. It is then set up the way the human chose."""
    while True:
        project = load_project(repo)
        show(f"{repo.name} (지난번 설정)", project)
        if limit.reached(project):
            instead = "오픈소스 모델이나 다른 코딩 에이전트로" if project.agent in local_model.AGENTS else "다른 코딩 에이전트로"
            print(f"\n지난번에 {HOSTS[project.agent].NAME}의 사용 한도에 걸렸습니다. 아직 풀리지 않았으면 1을 눌러 {instead} 바꿀 수 있습니다.")
        if opens("그대로 열기", "설정 바꾸기") or change(project):
            return
