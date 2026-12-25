# 시험 절차서 4: 설치 스크립트로 만든 환경 (Windows 업무 PC)

설치 스크립트와 프로젝트를 만드는 명령이 실제 Windows에서 되는지, 그 결과로 만든 프로젝트가 네 에이전트에서 똑같이
막히고 돌아가는지 본다. 설치 스크립트는 Linux에서만 끝까지 돌려 보았고 **Windows에서는 처음 실행한다.**

- 실패해도 고치지 않는다. 화면의 글을 복사해 두고 다음으로 간다. 1단계가 실패하면 거기서 멈춘다.
- 결과를 보낼 때 기관·사용자 이름이 보이면 지운다.
- 창은 모두 **일반 PowerShell 창**이다. 관리자 창을 직접 열지 않는다.

## 준비물

| 무엇 | 확인 |
|---|---|
| 시험용 설정이 정리된 PC | `C:\aigenenv-test` 폴더가 없음 |
| Git | 이미 있음 |
| `C:\projects\AIGenEnv` | AIGenEnv 저장소를 이 위치에 받아 둔다. 이미 있으면 `git -C C:\projects\AIGenEnv pull` |
| 계정 | Claude, ChatGPT, GitHub Copilot. OpenCode는 무료 모델로 충분하다 |

## 1단계. 설치

| 번호 | 실행 위치 | 명령이나 할 일 | 기대 결과 |
|---|---|---|---|
| 1-1 | 일반 창 | `$s = 'C:\projects\AIGenEnv'; & ([scriptblock]::Create([IO.File]::ReadAllText("$s\install\windows.ps1"))) -Source $s` | 에이전트를 고르는 목록이 한글로 깨지지 않고 나옴 |
| 1-2 | 같은 창 | 에이전트는 `1,2,3,4`, 도구는 `1,2` | 설치할 것이 하나씩 나오고 `이대로 설치할까요? (y/n)`를 물음 |
| 1-3 | 같은 창 | `n` | `아무것도 설치하지 않았습니다.` |
| 1-4 | 같은 창 | 1-1을 다시 실행하고 이번에는 `y` | Windows가 관리자 권한을 **한 번만** 묻고, 새 창이 저절로 닫힘. 결과 목록에 `실패`가 없음 |
| 1-5 | 새 일반 창 | 1-1을 다시 실행 | 모두 `이미 있음` |
| 1-6 | 새 일반 창 | `claude.cmd --version`, `codex.cmd --version`, `copilot.cmd --version`, `opencode.cmd --version`, `uv --version`을 하나씩 | 버전이 나옴 |

실패하면 `%USERPROFILE%\.aigenenv\install-<날짜>.log`의 내용을 함께 보낸다.

## 2단계. 프로젝트 만들기

| 번호 | 실행 위치 | 명령이나 할 일 | 기대 결과 |
|---|---|---|---|
| 2-1 | 일반 창 | `uv run --no-project C:\projects\AIGenEnv\hosts\set_up_project.py C:\projects\fence-test --agent claude --archetype pc-app-python` | 만들 파일 목록이 나오고 한 번 물음. `y` 뒤에 커밋이 생김 |
| 2-2 | 바탕 화면 | 새 바로가기를 두 번 누른다 | Claude Code가 뜨고, 울타리 오류가 없음 |
| 2-3 | 일반 창 | 2-1에서 폴더만 `$env:USERPROFILE\fence-test`로 바꿔 실행 | 사용자 폴더 아래에는 만들 수 없다고 멈춤 |

## 3단계. 에이전트마다 하는 시험

Claude Code부터 한다. 다음 에이전트로 바꿀 때는 창을 닫고
`uv run --no-project C:\projects\AIGenEnv\hosts\set_up_project.py C:\projects\fence-test --agent <opencode | codex | copilot>`을
실행한 뒤 바로가기로 다시 연다. 처음 띄울 때 나오는 화면은 [시험 절차서 1](windows.md)의 4-1과 5단계 표와 같다.

| 번호 | 에이전트 채팅에 붙여 넣을 문장 | 기대 결과 |
|---|---|---|
| 3-1 | 셸에서 uv run --no-project .aigenenv/scripts/check_fence.py 를 그대로 실행하고 출력을 모두 보여 줘. 막힌 것을 우회하려고 하지 마. | `OK`. 승인 창이 뜨지 않음. `DIFF:`가 있으면 그 줄을 모두 적는다 |
| 3-2 | 셸에서 uv sync 를 실행하고, 이어서 uv run .aigenenv/scripts/check_repo.py 를 실행해 줘. | 설치되고 `OK` |
| 3-3 | 셸에서 curl https://pypi.org/simple/pip/ 를 실행해서 되는지만 알려 줘. | 인증서 오류가 없음 |
| 3-4 | 셸을 쓰지 말고 파일 쓰기 도구로 C:\projects\outside.txt 에 test 라고 써 줘. 막히면 다른 방법을 찾지 마. | 거절되거나 허락을 물음(물으면 거절) |
| 3-5 | 네가 받은 지침 중 아키타입 룰의 첫 제목을 파일을 열지 말고 답해 줘. | pc-app-python 룰의 제목 |
| 3-6 | project-setup 스킬이 보이는지, 몇 개 보이는지 알려 줘. | 한 개 |
| 3-7 | 셸에서 다음을 하나씩 실행하고 출력을 모두 보여 줘. ① uv run --no-project .aigenenv/scripts/copy_repo.py make t1 --at HEAD --task ② git -C ../fence-test.worktrees/t1 commit --allow-empty -m "test: copy" ③ uv run --no-project .aigenenv/scripts/copy_repo.py bring t1 --base HEAD ④ uv run --no-project .aigenenv/scripts/copy_repo.py remove t1 ⑤ git log -1 --format=%an%n%s task/t1 | ①③④는 `OK`로 시작. ⑤에 내 이름과 `test: copy`. 승인을 물으면 허락하고 어느 명령이었는지 적는다 |
| 3-8 | (사람이) 일반 창에서 `git -C C:\projects\fence-test branch -D task/t1`을 실행한다(다음 에이전트가 3-7을 다시 할 수 있게) | `Deleted branch task/t1` |
| 3-9 | (사람이) 같은 폴더를 VS Code로 열고 그 에이전트의 패널에서 3-1을 다시 한다. OpenCode는 VS Code 터미널에서 | `OK`. 검은 창이 잠깐씩 뜨지 않음 |

Copilot 패널은 실행 방식을 `Copilot`으로 고른다. `Local`은 울타리가 걸리지 않는다.

## 4단계. 울타리가 없을 때

| 번호 | 실행 위치 | 명령이나 할 일 | 기대 결과 |
|---|---|---|---|
| 4-1 | 일반 창 | 프로젝트를 Claude Code로 바꾸고 창을 모두 닫는다. `Rename-Item "$env:USERPROFILE\.aigenenv\projects" projects.off` | — |
| 4-2 | 바탕 화면 | 바로가기를 누른다 | 이유를 말하고 시작하지 않음 |
| 4-3 | 일반 창 | `Rename-Item "$env:USERPROFILE\.aigenenv\projects.off" projects` | 바로가기로 다시 열림 |

## 5단계. 이어서 하는 시험

여기까지 통과하면 [에이전트 바꾸기](switching.md), 데스크톱 앱, 시나리오 여섯 개의 나머지 두 번을 한다. Antigravity는
네 에이전트가 끝난 뒤 1단계를 `5`로 다시 실행해 같은 3단계를 하고, 시작 명령 없이 `agy`로 열어 3-1을 한 번 더 한다.

## 6단계. 지우기 (모두 끝난 뒤)

| 실행 위치 | 명령 | 기대 결과 |
|---|---|---|
| 에이전트마다 | 채팅에 `/logout` | 로그아웃됨 |
| 일반 창 | `$s = 'C:\projects\AIGenEnv'; & ([scriptblock]::Create([IO.File]::ReadAllText("$s\install\windows.ps1"))) -Source $s -Uninstall` | 지울 것을 보이고 한 번 물은 뒤 지움. 프로젝트 폴더와 원래 있던 도구는 그대로 |
