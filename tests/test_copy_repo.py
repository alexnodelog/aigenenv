"""Copies of the repository, made and brought back as an orchestrator does it."""

import pytest
from test_check_scripts import commit, git, repo, run, write  # noqa: F401 - repo is a fixture


@pytest.fixture
def app(repo):  # noqa: F811
    git(repo, "config", "user.name", "Someone")
    git(repo, "config", "user.email", "someone@example.invalid")
    git(repo, "remote", "add", "origin", "https://example.invalid/app.git")
    return repo


def copies(repo):  # noqa: F811
    return repo.with_name("app.worktrees")


def start(app, name="t1"):
    base = git(app, "rev-parse", "HEAD")
    code, output = run(app, "copy_repo.py", "make", name, "--at", base, "--task")
    assert (code, output) == (0, f"OK {copies(app) / name}\n")
    return base, copies(app) / name


def bring(app, base, name="t1"):
    return run(app, "copy_repo.py", "bring", name, "--base", base)


def test_a_task_from_start_to_end(app):
    base, copy = start(app)
    assert git(copy, "remote") == ""
    assert git(copy, "config", "--local", "user.name") == "Someone"
    write(copy, "src/app/new.py", "n = 1\n")
    commit(copy)
    head = git(copy, "rev-parse", "HEAD")
    assert git(app, "rev-parse", "task/t1") == base
    assert run(app, "copy_repo.py", "remove", "t1") == (1, "DIFF: t1: HEAD has commits that are only in the copy\n")
    assert bring(app, base) == (0, f"OK {head}\n")
    assert bring(app, base) == (0, f"OK {head}\n")
    assert git(app, "rev-parse", "task/t1") == head
    assert git(app, "status", "--porcelain") == ""

    code, _ = run(app, "copy_repo.py", "make", "review-t1-abc", "--at", head)
    assert code == 0
    assert run(app, "copy_repo.py", "list")[1] == f"review-t1-abc (no branch) {head} clean\nt1 task/t1 {head} clean\nOK\n"
    git(app, "merge", "--no-ff", "-q", "task/t1", "-m", "merge")
    assert run(app, "copy_repo.py", "remove", "review-t1-abc") == (0, "OK review-t1-abc\n")
    assert run(app, "copy_repo.py", "remove", "t1") == (0, "OK t1\n")
    assert list(copies(app).iterdir()) == []


def test_rework_brings_only_what_is_added(app):
    base, copy = start(app)
    for text in ("n = 1\n", "n = 2\n"):
        write(copy, "src/app/new.py", text)
        commit(copy)
        assert bring(app, base)[0] == 0
    git(copy, "reset", "-q", "--hard", "HEAD~1")
    code, output = bring(app, base)
    assert code == 1 and "no longer in its history" in output


@pytest.mark.parametrize("key", ["core.fsmonitor", "core.hooksPath", "filter.x.clean", "include.path", "alias.status"])
def test_a_changed_setting_stops_every_use(app, key):
    base, copy = start(app)
    git(copy, "config", key, "touch ran")
    for result in (bring(app, base), run(app, "copy_repo.py", "remove", "t1"), run(app, "copy_repo.py", "list")):
        assert result[0] == 1 and key.lower() in result[1]
    assert not list(app.parent.rglob("ran"))


def test_hooks_are_the_repositorys_own(app):
    write(app, ".git/hooks/pre-commit", "#!/bin/sh\n")
    base, copy = start(app)
    assert (copy / ".git/hooks/pre-commit").read_text() == "#!/bin/sh\n"
    write(copy, ".git/hooks/post-commit", "#!/bin/sh\n")
    assert bring(app, base) == (1, "DIFF: t1: git hooks differ from the repository's\n")


def test_unfinished_work_is_never_removed(app):
    _, copy = start(app)
    write(copy, "src/app/new.py", "n = 1\n")
    assert run(app, "copy_repo.py", "remove", "t1") == (1, "DIFF: t1: uncommitted changes\n")
    git(copy, "add", "-A")
    git(copy, "stash", "-q")
    assert "refs/stash has commits that are only in the copy" in run(app, "copy_repo.py", "remove", "t1")[1]
    assert copy.is_dir()


def test_what_is_already_there_is_not_touched(app):
    base, copy = start(app)
    assert run(app, "copy_repo.py", "make", "t1", "--at", base)[0] == 2
    git(app, "branch", "task/t2")
    code, output = run(app, "copy_repo.py", "make", "t2", "--at", base, "--task")
    assert code == 2 and "already exists" in output and not (copies(app) / "t2").exists()
    for name in ("../app", ".tmp", "a/b"):
        assert run(app, "copy_repo.py", "remove", name)[0] == 2
    assert run(copy, "copy_repo.py", "list")[1] == "ERROR: run this in the repository, not in a copy\n"
