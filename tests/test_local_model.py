"""A model on this PC: who may have it, what the project then gets, and what stops the start. The agents themselves run in tests/pc."""

import json

import give_back
import local_model
import menu
import pc
import pytest
import set_up_project as setup
import start
import window
from test_menu import answers  # noqa: F401  (a fixture)
from test_set_up_project import home, repo, set_up  # noqa: F401  (the fixtures)

MODEL = "gpt-oss:20b"


@pytest.fixture(autouse=True)
def ollama(monkeypatch):
    """What Ollama says on this PC. A test changes it."""
    here = {
        "/api/tags": {"models": [{"name": MODEL}, {"name": "far:cloud", "remote_host": "https://ollama.com"}, {"name": "embed", "capabilities": ["embedding"]}]},
        "/api/ps": {"models": [{"name": MODEL, "context_length": 64_000}]}, "/api/generate": {"done": True},
    }

    def ask(path, question=None, seconds=5):
        if path not in here:
            raise ConnectionRefusedError
        return here[path]
    monkeypatch.setattr(local_model, "ask", ask)
    return here


def test_only_models_of_this_pc_that_use_tools_are_offered(ollama):
    assert local_model.models() == [MODEL]
    ollama.clear()
    assert local_model.models() == []


CHOSEN = ("--use", "only", "--pc-model", MODEL)


@pytest.mark.parametrize(("use", "options"), [("pc", ()), ("only", ()), ("pc", ("--not-isolated",))])
@pytest.mark.parametrize("agent", local_model.AGENTS)
def test_the_choice_stays_and_going_back_leaves_nothing_of_it(repo, agent, use, options):  # noqa: F811
    set_up(repo, "--agent", agent, *options)
    before = {path: path.read_bytes() for path in repo.rglob("*") if path.is_file() and ".git" not in path.parts}
    plain = setup.HOSTS[agent].start(setup.load_project(repo)) if agent != "copilot" else None
    set_up(repo, "--use", use, "--pc-model", MODEL, *options)
    set_up(repo, *options)
    project = setup.load_project(repo)
    assert (project.local, project.only) == (MODEL, use == "only")
    command, environment = setup.HOSTS[agent].start(project)
    settings = "".join(setup.as_text(value) for value in setup.HOSTS[agent].files(project).values())
    assert MODEL in " ".join(command) + json.dumps(environment) + settings
    assert setup.git(repo, "status", "--porcelain") == ""
    set_up(repo, "--use", "company", *options)
    assert (setup.load_project(repo).local, setup.load_project(repo).model) == ("", MODEL)
    assert {path: path.read_bytes() for path in repo.rglob("*") if path.is_file() and ".git" not in path.parts} == before
    assert plain is None or setup.HOSTS[agent].start(setup.load_project(repo)) == plain


def test_it_goes_along_to_another_agent_but_not_to_antigravity(repo):  # noqa: F811
    set_up(repo, "--agent", "claude", *CHOSEN)
    set_up(repo, "--agent", "codex")
    assert setup.load_project(repo).only
    with pytest.raises(pc.SetupError, match="상용 AI만 쓸 수 있습니다"):
        set_up(repo, "--agent", "antigravity")
    assert setup.load_project(repo).agent == "codex"
    set_up(repo, "--agent", "antigravity", "--use", "company")
    assert setup.load_project(repo).agent == "antigravity"


def refused_by(project):
    host = setup.HOSTS[project.agent]
    return "".join([*map(setup.as_text, host.files(project).values()), *map(str, host.start(project))])


@pytest.mark.parametrize(("agent", "mark"), [
    ("opencode", "enabled_providers"), ("copilot", "COPILOT_OFFLINE"), ("codex", "analytics.enabled"), ("claude", "WebFetch"),
])
def test_only_the_last_choice_closes_the_way_out(repo, agent, mark):  # noqa: F811
    set_up(repo, "--agent", agent, "--use", "pc", "--pc-model", MODEL)
    assert mark not in refused_by(setup.load_project(repo))
    set_up(repo, "--use", "only")
    assert mark in refused_by(setup.load_project(repo))


@pytest.mark.parametrize(("arguments", "reason"), [
    (("--not-isolated",), "전체 설치에서만"), (("--place", "vscode"), "에이전트 화면에서만"),
])
def test_nothing_is_promised_that_would_not_hold(repo, arguments, reason):  # noqa: F811
    with pytest.raises(pc.SetupError, match=reason):
        set_up(repo, "--agent", "claude", *CHOSEN, *arguments)


@pytest.mark.parametrize("model", ["far:cloud", "missing:1b"])
def test_a_model_that_is_not_on_this_pc_is_refused(repo, model):  # noqa: F811
    with pytest.raises(pc.SetupError, match="이 PC에 없습니다"):
        set_up(repo, "--agent", "claude", "--use", "pc", "--pc-model", model)


def test_it_does_not_open_in_vscode(repo, capsys):  # noqa: F811
    set_up(repo, "--agent", "claude", "--place", "vscode")
    set_up(repo, "--use", "pc", "--pc-model", MODEL)
    assert setup.load_project(repo).opens_in == "terminal"
    with pytest.raises(pc.SetupError, match="에이전트 화면에서만"):
        setup.change_place(repo, "vscode")
    assert window.main([str(repo)]) == 1
    assert "에이전트 화면에서만" in capsys.readouterr().err
    set_up(repo, "--use", "company")
    assert setup.load_project(repo).opens_in == "vscode"


def test_every_tier_runs_on_the_local_model_and_the_humans_table_stays(repo):  # noqa: F811
    set_up(repo, "--agent", "opencode")
    tiers = repo / setup.TIERS
    tiers.write_text("light: opencode/some-model\n", encoding="utf-8")
    set_up(repo, *CHOSEN)
    assert "model:" not in (repo / ".opencode/agents/builder-light.md").read_text(encoding="utf-8")
    assert tiers.read_text(encoding="utf-8") == "light: opencode/some-model\n"


def test_no_start_without_ollama(repo, ollama, capsys):  # noqa: F811
    set_up(repo, "--agent", "claude", *CHOSEN)
    ollama.clear()
    assert start.main([str(repo)]) == 1
    assert "Ollama가 켜져 있지 않거나" in capsys.readouterr().err


@pytest.mark.parametrize("answer", ["", "y"])
def test_without_ollama_the_human_may_go_on_with_a_companys_model(repo, ollama, answers, monkeypatch, capsys, answer):  # noqa: F811
    set_up(repo, "--agent", "claude", "--use", "pc", "--pc-model", MODEL)
    ollama.clear()
    monkeypatch.setattr(start.sys.stdin, "isatty", lambda: True, raising=False)
    answers(answer)
    project, _ = start.ready_model(setup.load_project(repo))
    assert "Ollama가 켜져 있지 않거나" in capsys.readouterr().out
    assert setup.load_project(repo).use == ("company" if answer else "pc")
    assert project == (setup.load_project(repo) if answer else None)


def test_a_model_that_was_chosen_once_is_remembered(repo, ollama, answers):  # noqa: F811
    ollama["/api/tags"]["models"].append({"name": "other:7b"})
    answers("")
    assert setup.ask_pc_model(local_model.models(), "other:7b") == "other:7b"


@pytest.mark.parametrize(("listed", "right"), [
    (f"ollama/{MODEL}\n", True), (f"ollama/{MODEL}\nopencode/free\n", False), ("", False),
])
def test_opencode_does_not_start_while_it_sees_a_companys_model(repo, monkeypatch, listed, right):  # noqa: F811
    set_up(repo, "--agent", "opencode", *CHOSEN)
    host, project = setup.HOSTS["opencode"], setup.load_project(repo)
    monkeypatch.setattr(host.subprocess, "run", lambda *_, **__: type("Ended", (), {"stdout": listed, "stderr": ""}))
    if right:
        host.check_local(project, "opencode", {})
    else:
        with pytest.raises(pc.SetupError, match="시작하지 않았습니다"):
            host.check_local(project, "opencode", {})


def test_the_organisations_proxy_is_not_asked_for_this_pc(monkeypatch):
    monkeypatch.setenv("NO_PROXY", "intranet.example")
    assert local_model.environment()["NO_PROXY"] == "intranet.example,127.0.0.1,localhost"


def test_the_question_comes_only_where_it_can_work(repo, ollama, answers, capsys):  # noqa: F811
    project = pc.Project(repo, "claude")
    answers("9", "3")
    assert setup.ask_model(project) == ("only", MODEL)
    answers("")
    assert setup.ask_model(project) == ("company", "")
    answers("3", "2")  # without the fence there is no third answer
    assert setup.ask_model(pc.Project(repo, "claude", isolated=False)) == ("pc", MODEL)
    answers()  # an answer asked for would be an error
    assert setup.ask_model(pc.Project(repo, "antigravity")) == ("company", "")
    ollama.clear()
    assert setup.ask_model(project) == ("company", "")


@pytest.fixture
def started(monkeypatch):
    runs = []
    monkeypatch.setattr(menu, "run", lambda arguments: not runs.append(arguments))
    return runs


def test_one_question_in_the_menu_for_every_change(repo, answers, started, ollama, capsys):  # noqa: F811
    set_up(repo, "--agent", "claude")
    for answer in ("2", "3"):
        answers("1", answer)
        assert menu.change_model()
    set_up(repo, *CHOSEN)
    ollama.clear()  # going back needs no Ollama
    answers("1", "1")
    assert menu.change_model()
    answers("1", "2")
    assert not menu.change_model()
    assert [(each.use, each.pc_model) for each in started] == [("pc", MODEL), ("only", MODEL), ("company", None)]
    assert "(지금 내 PC의 오픈 모델만)" in capsys.readouterr().out


def test_the_menu_says_why_antigravity_has_no_choice(repo, answers, started, monkeypatch, capsys):  # noqa: F811
    monkeypatch.setattr(menu, "installed_agents", lambda: ["claude", "antigravity"])
    monkeypatch.setattr(menu.fence, "problem", lambda _agent: "")
    set_up(repo, "--agent", "claude", *CHOSEN)
    answers("1", "1", "1")
    assert not menu.change_agent()
    answers("1", "1", "2")
    assert menu.change_agent()
    assert [(each.agent, each.use) for each in started] == [("antigravity", "company")]
    set_up(repo, "--agent", "antigravity", "--use", "company")
    answers("1")
    assert not menu.change_model()
    assert "상용 AI만 쓸 수 있습니다" in capsys.readouterr().out


def test_opencode_does_not_come_back_with_the_model_picked_in_its_window(repo, home, monkeypatch):  # noqa: F811
    monkeypatch.delenv("XDG_STATE_HOME", raising=False)
    file = pc.HOME / ".local/state/opencode/model.json"
    file.parent.mkdir(parents=True)
    other = {"providerID": "opencode", "modelID": "free"}
    both = json.dumps({"recent": [{"providerID": "ollama", "modelID": MODEL}, other], "favorite": []})
    for options, left in ((("--agent", "opencode"), 2), (CHOSEN, 2), (("--use", "company"), 1)):  # who never chose is left alone
        file.write_text(both, encoding="utf-8")
        set_up(repo, *options)
        setup.HOSTS["opencode"].start(setup.load_project(repo))
        assert len(json.loads(file.read_text(encoding="utf-8"))["recent"]) == left


@pytest.mark.parametrize("use", ["pc", "only"])
def test_the_uninstall_says_which_project_loses_its_promise(repo, capsys, use):  # noqa: F811
    set_up(repo, "--agent", "claude", "--use", use, "--pc-model", MODEL)
    give_back.project_settings(repo)
    assert not (repo / ".claude/settings.json").exists()
    assert ("상용 AI가 답합니다" in capsys.readouterr().out) == (use == "only")
