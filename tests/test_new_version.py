"""Telling the human about a newer AIGenEnv: against a repository made here, with versions of its own."""

import subprocess

import pytest

import new_version
import pc


def g(folder, *a):
    subprocess.run(["git", "-C", folder, "-c", "user.name=a", "-c", "user.email=a@example.invalid", *a], check=True, capture_output=True)


@pytest.fixture
def aigenenv(tmp_path, monkeypatch):
    far, near = tmp_path / "far", tmp_path / "near"
    (far / "rules").mkdir(parents=True)
    g(far, "init", "-b", "main")
    for name in ("web-ts", "mobile", "module-rag"):
        (far / f"rules/{name}.md").write_text("1", encoding="utf-8")
    (far / "CHANGES.md").write_text("## v0.1.0\n", encoding="utf-8")
    g(far, "add", "-A")
    g(far, "commit", "-m", "1")
    g(far, "tag", "v0.1.0")
    subprocess.run(["git", "clone", "-q", "--branch", "v0.1.0", far, near], check=True, capture_output=True)
    monkeypatch.setattr(pc, "AIGENENV", near)
    return far, near


def release(far, tag="v0.10.0"):
    for name in ("web-ts", "mobile", "module-rag"):
        (far / f"rules/{name}.md").write_text(tag, encoding="utf-8")
    (far / "CHANGES.md").write_text(
        f"## {tag}\n\n| 파일 | 바뀐 것 | 위험 | 할 일 |\n|---|---|---|---|\n| `rules/web-ts.md` | 비밀번호 길이 | 보안 영향 높음 | 로그인 코드 수정 |\n| `rules/mobile.md` | x | 없음 | 없음 |\n\n## v0.1.0\n| `rules/web-ts.md` | 옛것 | - | - |\n",
        encoding="utf-8",
    )
    g(far, "commit", "-am", tag)
    g(far, "tag", tag)


USED = ["rules/web-ts.md", "rules/module-rag.md", "scripts/"]


def test_nothing_new(aigenenv, capsys):
    assert new_version.offer(USED) is True
    assert capsys.readouterr().out == ""


def test_later(aigenenv, capsys, monkeypatch):
    release(aigenenv[0], "v0.2.0")
    release(aigenenv[0])
    monkeypatch.setattr("builtins.input", lambda _: "2")
    assert new_version.offer(USED) is True
    out = capsys.readouterr().out
    assert "v0.10.0 (지금 v0.1.0)" in out and "로그인 코드 수정" in out and "옛것" not in out and "mobile" not in out and "module-rag.md: 설명 없음" in out
    assert (aigenenv[1] / "rules/web-ts.md").read_text(encoding="utf-8") == "1"


def test_now(aigenenv, monkeypatch):
    release(aigenenv[0])
    monkeypatch.setattr("builtins.input", lambda _: "1")
    assert new_version.offer(USED) is False
    assert (aigenenv[1] / "rules/web-ts.md").read_text(encoding="utf-8") == "v0.10.0"


def test_own_changes_are_kept(aigenenv, monkeypatch):
    release(aigenenv[0])
    monkeypatch.setattr("builtins.input", lambda _: "1")
    (aigenenv[1] / "rules/web-ts.md").write_text("mine", encoding="utf-8")
    with pytest.raises(pc.SetupError):
        new_version.offer(USED)
    assert (aigenenv[1] / "rules/web-ts.md").read_text(encoding="utf-8") == "mine"


def test_offline(aigenenv, capsys):
    g(aigenenv[1], "remote", "set-url", "origin", "/nowhere")
    new_version.offer(USED)
    assert "확인하지 못했습니다" in capsys.readouterr().out
