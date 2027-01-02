"""What the project's own icon asks, and what the project is afterwards. The sign-ins themselves need a person."""

import base64
import json
import os
import sqlite3
import time

import account
import limit
import open_project
import pc
import project_screen as screen
import pytest
import set_up_project as setup
import start
import window
from test_local_model import CHOSEN, MODEL, ollama  # noqa: F401  (a fixture)
from test_menu import answers  # noqa: F401
from test_set_up_project import home, repo, set_up  # noqa: F401

ALL = list(setup.HOSTS)


@pytest.fixture(autouse=True)
def this_pc(monkeypatch):
    for name in ("CLAUDE_CONFIG_DIR", "CODEX_HOME", "XDG_DATA_HOME"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(screen, "installed_agents", lambda: ALL)
    monkeypatch.setattr(screen.fence, "problem", lambda _agent: "")
    monkeypatch.setattr(window, "find_code", lambda: "code")


@pytest.fixture
def signed_in(monkeypatch):
    done = []
    monkeypatch.setattr(account, "sign_in", lambda project: not done.append(project.agent))
    return done


def other(agent, now="claude"):
    return str([name for name in ALL if name != now].index(agent) + 1)


def now(repo):  # noqa: F811
    project = setup.load_project(repo)
    return project.agent, project.use, project.opens_in


def test_enter_opens_it_as_last_time(repo, answers, capsys):  # noqa: F811
    set_up(repo, "--agent", "claude")
    before = setup.git(repo, "rev-parse", "HEAD")
    answers("")
    screen.ask(repo)
    said = capsys.readouterr().out
    assert all(line in said for line in ("코딩 에이전트: Claude Code", "AI 모델: 상용 AI 모델", "계정: 지금 로그인한 계정", "여는 화면: 코딩 에이전트 창", "1: 설정 바꾸기"))
    assert (now(repo), setup.git(repo, "rev-parse", "HEAD")) == (("claude", "company", "terminal"), before)


def test_enter_at_every_step_changes_nothing(repo, answers, signed_in):  # noqa: F811
    set_up(repo, "--agent", "claude")
    before = setup.git(repo, "rev-parse", "HEAD")
    answers("1", "", "", "", "", "")
    screen.ask(repo)
    assert (now(repo), setup.git(repo, "rev-parse", "HEAD"), signed_in) == (("claude", "company", "terminal"), before, [])


def test_every_step_counts_once_the_project_opens(repo, answers, signed_in, capsys):  # noqa: F811
    set_up(repo, "--agent", "claude")
    left = answers("1", other("codex"), "", "1", "1", "1", "", "not asked")  # looks at it, and goes back
    screen.ask(repo)
    assert (now(repo), signed_in, list(left)) == (("claude", "company", "terminal"), [], ["not asked"])
    answers("1", "9", other("codex"), "", "1", "1", "")
    screen.ask(repo)
    assert (now(repo), signed_in) == (("codex", "company", "vscode"), ["codex"])
    assert "이어서 하자" in capsys.readouterr().out
    assert setup.git(repo, "status", "--porcelain") == ""


def test_a_model_on_this_pc_skips_what_does_not_apply(repo, answers, capsys):  # noqa: F811
    set_up(repo, "--agent", "claude", "--place", "vscode")
    answers("1", "", "2", "")
    screen.ask(repo)
    said = capsys.readouterr().out
    assert now(repo) == ("claude", "only", "terminal")
    assert "[3/4] 계정: 건너뜁니다" in said
    assert "[4/4] 여는 화면: 건너뜁니다" in said
    assert "전에 상용 AI 모델로 보낸 내용은 되돌릴 수 없습니다." in said
    answers("1", "", "2", "")
    screen.ask(repo)
    assert now(repo) == ("claude", "pc", "terminal")
    assert "이제 상용 AI 모델로도 바꿀 수 있는 상태입니다." in capsys.readouterr().out
    answers("1", "", "1", "", "", "")
    screen.ask(repo)
    assert now(repo) == ("claude", "company", "vscode")  # as it was before


def test_antigravity_goes_back_to_a_companys_model_and_says_so(repo, answers, capsys):  # noqa: F811
    set_up(repo, "--agent", "claude", *CHOSEN)
    answers("1", other("antigravity"), "", "", "")
    screen.ask(repo)
    said = capsys.readouterr().out
    assert now(repo) == ("antigravity", "company", "terminal")
    assert "[2/4] AI 모델: 건너뜁니다" in said
    assert "회사 서버로 갑니다" in said


def test_what_cannot_be_chosen_says_why_and_asks_again(repo, answers, ollama, monkeypatch, capsys):  # noqa: F811
    monkeypatch.setattr(screen, "installed_agents", lambda: ["claude"])
    set_up(repo, "--agent", "claude", "--not-isolated")
    answers("1", other("codex"), "", "2", "1", "")
    screen.ask(repo)
    said = capsys.readouterr().out
    assert "Codex CLI은(는) 이 PC에 없습니다" in said
    assert "보호가 있는 프로젝트에서만" in said
    assert (now(repo), setup.load_project(repo).isolated) == (("claude", "pc", "terminal"), False)
    set_up(repo, "--use", "company", "--not-isolated")
    ollama.clear()
    answers("1", "", "1", "", "", "", "")
    screen.ask(repo)
    assert "매뉴얼 11을 보고 준비한 뒤" in capsys.readouterr().out
    assert now(repo)[1] == "company"


def test_an_agent_without_its_fence_takes_the_promise_away(repo, answers, monkeypatch, capsys):  # noqa: F811
    set_up(repo, "--agent", "claude", *CHOSEN)
    monkeypatch.setattr(screen.fence, "problem", lambda agent: "격리 장치가 없습니다." if agent == "codex" else "")
    answers("1", other("codex"), "1", "", "")
    screen.ask(repo)
    project = setup.load_project(repo)
    assert (project.agent, project.use, project.isolated) == ("codex", "pc", False)
    assert "보호가 있는 프로젝트에서만" in capsys.readouterr().out


def test_another_model_of_the_same_kind(repo, answers, ollama):  # noqa: F811
    ollama["/api/tags"]["models"].append({"name": "other:7b"})
    set_up(repo, "--agent", "claude", "--use", "pc", "--pc-model", MODEL)
    answers("1", "", "3", "2", "")
    screen.ask(repo)
    assert setup.load_project(repo).local == "other:7b"


def test_without_vscode_the_place_stays(repo, answers, monkeypatch, capsys):  # noqa: F811
    def none():
        raise pc.SetupError("VS Code가 없습니다.")
    monkeypatch.setattr(window, "find_code", none)
    set_up(repo, "--agent", "claude")
    answers("1", "", "", "", "1", "", "")
    screen.ask(repo)
    assert "VS Code가 없습니다." in capsys.readouterr().out
    assert now(repo)[2] == "terminal"


def test_an_error_goes_back_to_the_first_screen(repo, answers, capsys):  # noqa: F811
    set_up(repo, "--agent", "claude")
    (repo / "GLOBAL_RULES.md").write_text("mine", encoding="utf-8")
    answers("1", other("codex"), "", "", "", "", "")
    screen.ask(repo)
    assert "오류: 커밋하지 않은 변경이 있습니다." in capsys.readouterr().out
    assert now(repo)[0] == "claude"


def test_a_program_that_opens_it_is_asked_nothing(repo, monkeypatch):  # noqa: F811
    set_up(repo, "--agent", "claude")
    monkeypatch.setattr(screen, "ask", lambda _repo: pytest.fail("asked"))
    monkeypatch.setattr(start, "main", lambda arguments: arguments)
    monkeypatch.setattr("sys.stdin.isatty", lambda: False, raising=False)
    assert open_project.main([str(repo)]) == [str(repo)]


def write(file, value):
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(value if isinstance(value, str) else json.dumps(value), encoding="utf-8")


def test_the_account_is_named_where_the_agent_tells_it(home):  # noqa: F811
    assert account.name("claude") == account.name("codex") == account.name("copilot") == account.NOW
    write(pc.HOME / ".claude.json", {"oauthAccount": {"emailAddress": "a@example.invalid"}})
    middle = base64.urlsafe_b64encode(json.dumps({"email": "b@example.invalid"}).encode()).decode().rstrip("=")
    write(pc.HOME / ".codex/auth.json", {"tokens": {"id_token": f"x.{middle}.y"}})
    write(pc.HOME / ".copilot/config.json", "// a line of comment\n" + json.dumps({"lastLoggedInUser": {"login": "octo"}}))
    assert [account.name(agent) for agent in ("claude", "codex", "copilot")] == ["a@example.invalid", "b@example.invalid", "octo"]
    write(pc.HOME / ".codex/auth.json", {"tokens": None})
    assert account.name("codex") == account.NOW


def records(agent, limited):
    if agent == "claude":
        said = [{"type": "assistant", "error": "rate_limit"}, {"type": "system"}] if limited else [{"type": "assistant", "error": "rate_limit"}, {"type": "assistant"}]
        write(pc.HOME / ".claude/projects/x/1.jsonl", "\n".join(map(json.dumps, said)))
    elif agent == "codex":
        error = {"codex_error_info": "usage_limit_exceeded"} if limited else None
        write(pc.HOME / ".codex/sessions/2027/01/02/rollout-1.jsonl", {"type": "event_msg", "payload": {"type": "task_complete", "error": error}})
    elif agent == "copilot":
        last = {"type": "session.error", "data": {"errorType": "quota"}} if limited else {"type": "assistant.message", "data": {}}
        write(pc.HOME / ".copilot/session-state/1/events.jsonl", last)
    else:
        file = pc.HOME / ".local/share/opencode/opencode.db"
        file.parent.mkdir(parents=True, exist_ok=True)
        file.unlink(missing_ok=True)
        opened = sqlite3.connect(file)
        opened.execute("create table session_message (type text, time_created integer, data text)")
        error = {"error": {"type": "provider.free-limit"}} if limited else {}
        opened.execute("insert into session_message values ('idle', ?, ?)", [int(time.time() * 1000), json.dumps(error)])
        opened.commit()
        opened.close()


@pytest.mark.parametrize("agent", ALL)
def test_a_used_up_limit_is_told_once_it_was_the_last_answer(repo, agent, answers, capsys):  # noqa: F811
    set_up(repo, "--agent", agent)
    project = setup.load_project(repo)
    assert not limit.reached(project)
    if agent == "antigravity":
        return
    records(agent, limited=True)
    answers("")
    screen.ask(repo)
    assert "사용 한도에 걸렸습니다" in capsys.readouterr().out
    records(agent, limited=False)
    assert not limit.reached(project)


def test_an_old_limit_and_a_broken_record_say_nothing(repo):  # noqa: F811
    set_up(repo, "--agent", "codex")
    project = setup.load_project(repo)
    records("codex", limited=True)
    file = pc.HOME / ".codex/sessions/2027/01/02/rollout-1.jsonl"
    os.utime(file, (time.time() - limit.RECENT - 60,) * 2)
    assert not limit.reached(project)
    write(file, '{"payload": {"type": "task_complete", "error": "text"}}\nnot json')
    assert not limit.reached(project)
