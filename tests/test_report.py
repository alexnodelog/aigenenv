"""The report that a human puts in a public issue names neither the person nor their work."""

import getpass
import json

import pc
import report


def test_nothing_private_is_left(tmp_path, monkeypatch, capsys):
    home = tmp_path / "home" / "hong"
    monkeypatch.setattr(pc, "HOME", home)
    monkeypatch.setattr(pc, "PRIVATE", home / ".aigenenv")
    monkeypatch.setattr(report, "git_value", lambda name: {"user.name": "홍길동", "user.email": "hong@agency.example"}[name])
    repo = tmp_path / "work" / "payroll-2027"
    (pc.PRIVATE / "projects" / "abc").mkdir(parents=True)
    (pc.PRIVATE / "projects" / "abc" / "here.json").write_text(json.dumps({"repo": str(repo), "isolated": True}), encoding="utf-8")
    now = report.datetime.now().astimezone()
    (pc.PRIVATE / f"install-{now:%Y-%m-%d}.log").write_text("\n".join([
        f"{now:%Y-%m-%dT%H:%M:%S} install linux v0.1.0 scope=projects agents=claude",
        "! uv: curl https://hong:pw@proxy.agency.example failed, API_KEY=abcd1234, sk-abcDEF1234567890abcDEF1234",
        r"! C:\Users\Hong\Desktop\x.txt, /home/other/y.txt, " + str(home / "z.txt"),
        r"! D:\급여 자료\김철수 명단.hwp, /mnt/data/김철수, /etc/codex/requirements.toml, C:\Program Files\AIGenEnv\shell",
        "- Node.js [26.15.1]: 설치함",
        f"{now:%Y-%m-%dT%H:%M:%S} set_up_project {repo} agent=claude isolated=True",
        "  written docs/salary-table.md",
    ]), encoding="utf-8")

    assert report.main() == 0
    text = next(pc.PRIVATE.glob("report-*.md")).read_text(encoding="utf-8")
    for private in ("hong", "홍길동", "payroll", "salary", "abcd1234", "sk-abc", "other", "김철수", "급여", str(tmp_path), f"/{getpass.getuser()}/"):
        assert private.lower() not in text.lower(), private
    for useful in ("scope=projects agents=claude", "Node.js [26.15.1]: 설치함", "프로젝트 1", "운영체제", "/etc/codex/requirements.toml", r"C:\Program Files\AIGenEnv\shell"):
        assert useful in text, useful
    assert "아무 데도 보내지 않았습니다" in capsys.readouterr().out
