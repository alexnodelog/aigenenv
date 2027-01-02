"""The desktop menu: what a person answers, and what it does with that."""

import sys

import menu
import pc
import pytest
import shortcut
from test_set_up_project import home, repo, set_up  # noqa: F401  (the fixtures)


@pytest.fixture
def answers(monkeypatch):
    def give(*lines: str) -> None:
        left = iter(lines)
        monkeypatch.setattr("builtins.input", lambda _="": next(left))
        return left
    return give


@pytest.fixture
def runs(monkeypatch):
    started = []
    monkeypatch.setattr(menu, "run", lambda project: not started.append(project))
    monkeypatch.setattr(menu, "installed_agents", lambda: ["claude", "codex"])
    monkeypatch.setattr(menu.fence, "problem", lambda _agent: "")
    monkeypatch.setattr(menu.new_version, "versions", lambda seconds: ("v0.1.0", "v0.1.0"))
    return started


def test_a_new_project_goes_beside_aigenenv(answers, runs, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(pc, "AIGENENV", tmp_path / "AIGenEnv")
    (tmp_path / "taken").mkdir()
    left = answers("1", "내 앱", "../x", "taken", "my-app", "9", "2", "", "not asked")
    menu.main()
    assert list(left) == ["not asked"]  # the work is done, so the menu does not ask what else to do
    assert [(each.project, each.agent) for each in runs] == [(str(tmp_path / "my-app"), "codex")]
    assert "이미 있습니다" in capsys.readouterr().out


def test_a_project_changes_its_agent(answers, runs, repo, home):  # noqa: F811
    set_up(repo, "--agent", "claude")
    answers("2", "1", "1", "")
    menu.main()
    assert [(each.project, each.agent) for each in runs] == [(str(repo), "codex")]


def test_a_project_opens_in_another_place(answers, runs, repo, home, capsys, monkeypatch, tmp_path):  # noqa: F811
    monkeypatch.setattr(shortcut, "desktop", lambda: tmp_path)
    set_up(repo, "--agent", "claude")
    answers("3", "1", "2", "")
    menu.main()
    answers("3", "", "")
    menu.main()
    assert menu.load_project(repo).place == "vscode"
    said = capsys.readouterr().out
    assert "(지금 에이전트 화면)" in said and "(지금 VS Code)" in said
    assert runs == []


def test_without_the_fence_the_human_decides(answers, runs, tmp_path, monkeypatch):
    monkeypatch.setattr(pc, "AIGENENV", tmp_path / "AIGenEnv")
    monkeypatch.setattr(menu.fence, "problem", lambda _agent: "격리 장치가 없습니다.")
    answers("1", "first", "1", "1", "1", "second", "1", "2", "")
    menu.main()
    assert [(each.project, each.not_isolated) for each in runs] == [(str(tmp_path / "second"), True)]


def test_enter_goes_back_and_nothing_runs(answers, runs, repo, home):  # noqa: F811
    set_up(repo, "--agent", "claude")
    answers("1", "", "2", "", "2", "1", "", "x", "")
    menu.main()
    assert runs == []


def test_after_an_update_every_project_is_set_up_again(runs, repo, home, monkeypatch, tmp_path):  # noqa: F811
    set_up(repo, "--agent", "claude")
    monkeypatch.setattr(pc, "PROGRAMS", tmp_path / "none")
    menu.after_update()
    assert [(each.project, each.agent, each.not_isolated) for each in runs] == [(str(repo), None, not menu.load_project(repo).isolated)]


def test_an_app_made_ready_is_started(answers, runs, repo, home, capsys):  # noqa: F811
    set_up(repo, "--agent", "claude")
    answers("6", "6", "")
    script = repo / ".aigenenv/scripts/try_app.py"
    script.write_text("import sys, pathlib; pathlib.Path('ran').write_text(' '.join(sys.argv[1:]))", encoding="utf-8")
    copy = repo.with_name(f"{repo.name}.worktrees") / "try-0123456789ab/.try-it"
    real = menu.try_app

    def later() -> bool:
        done = real()
        copy.mkdir(parents=True, exist_ok=True)
        return done

    menu.WORK["만든 앱 써 보기"], kept = later, menu.WORK["만든 앱 써 보기"]
    try:
        menu.main()
    finally:
        menu.WORK["만든 앱 써 보기"] = kept
    assert "써 볼 앱이 없습니다" in capsys.readouterr().out
    assert (repo / "ran").read_text(encoding="utf-8") == "run 0123456789ab"


def test_the_menu_says_what_enter_does_and_which_version_this_is(runs, monkeypatch, capsys):
    asked = []
    monkeypatch.setattr("builtins.input", lambda text: asked.append(text) or "")
    menu.main()
    assert asked == ["번호 (그냥 Enter: 닫기): "]
    assert "최신 버전입니다(v0.1.0)" in capsys.readouterr().out


def test_an_error_does_not_close_the_window(answers, runs, monkeypatch, capsys):
    def fails() -> None:
        raise pc.SetupError("커밋하지 않은 변경이 있습니다.")

    monkeypatch.setitem(menu.WORK, "새 프로젝트 만들기", fails)
    answers("1", "7")
    menu.main()
    assert "오류: 커밋하지 않은 변경이 있습니다." in capsys.readouterr().out


@pytest.mark.skipif(sys.platform != "linux", reason="a .desktop file")
def test_the_icon_runs_the_menu(tmp_path, monkeypatch):
    monkeypatch.setattr(shortcut, "desktop", lambda: tmp_path)
    file = shortcut.make_link("AIGenEnv", tmp_path / "menu.py", [])
    assert f'"{tmp_path / "menu.py"}"\n' in file.read_text()
