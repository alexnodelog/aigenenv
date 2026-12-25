# 시험 절차서 4: 내 PC에서 사람이 확인할 것

설치, 격리, 에이전트마다의 차단, 복사본 만들기, 제거는 GitHub의 Windows·Ubuntu·macOS에서 자동으로 시험한다
(`.github/workflows/pc.yml`). 여기에는 **로그인, 실제 모델, 눈으로 볼 화면, 기관의 보안 프로그램과 네트워크**처럼 자동으로 볼 수
없는 것만 남겼다. 자동 시험 `pc`의 Windows가 통과한 뒤에 시작한다.

**집 PC에서 모두 할 수 있다.** 업무 PC에서는 1~3번만 다시 한다. 기관 네트워크의 HTTPS 검사와 막힌 주소, 기관 보안 프로그램과
정책이 설치와 격리를 막는지는 업무 PC에서만 보인다.

- 실패해도 고치지 않는다. 화면의 글을 복사해 보내고 거기서 멈춘다.
- 결과를 보낼 때 기관·사용자 이름이 보이면 지운다.
- 창은 모두 **일반 PowerShell 창**이다. 관리자 창을 직접 열지 않는다.

## 자동 시험의 결과 보는 곳

GitHub 저장소의 `Actions` → 왼쪽의 `pc` → 맨 위의 실행 → `Summary`. OS마다 표가 있고 `FAIL` 아래에 이유가 있다.

## 시작하기 전에

1. `Windows 키 + R` → `winver`. Windows 11이고 `OS 빌드`가 26100.9278, 26200.9278, 26300.9550 이상이어야 한다(같은 앞자리끼리 비교).
   낮으면 `설정` → `Windows 업데이트`를 먼저 한다. 에디션(Home, Pro)도 적어 둔다. Home에서는 아직 시험하지 않았다.
2. 바뀌는 것: 프로그램이 PC 전체에 설치되고, 격리용 Windows 계정 `srt-sandbox`와 방화벽 규칙이 생긴다. 격리는
   AIGenEnv로 만든 프로젝트 폴더에 걸리고, 다른 폴더에서는 에이전트를 평소처럼 쓴다. 다른 폴더에서도 남는 것은 둘이다:
   Codex와 Copilot은 격리를 끌 수 없고, Copilot은 정해 둔 사이트에만 접속한다. 이미 쓰던 설정 파일은
   이름 끝에 `.before-aigenenv`를 붙여 남긴다.
3. 되돌리기: 아래 [지우기](#지우기-다-끝난-뒤-원할-때만).
4. AIGenEnv 받기(일반 창): `git clone https://github.com/alexnodelog/aigenenv C:\projects\AIGenEnv`. 이미 있으면
   `git -C C:\projects\AIGenEnv pull`. `git`이 없다고 나오면 `winget install Git.Git`을 하고 창을 새로 연다.

## 할 것

| 번호 | 실행 위치 | 명령이나 할 일 | 기대 결과 |
|---|---|---|---|
| 1 | 일반 창 | `$s = 'C:\projects\AIGenEnv'; & ([scriptblock]::Create([IO.File]::ReadAllText("$s\install\windows.ps1"))) -Source $s`<br>에이전트는 `1,3`(Claude Code, Codex), 도구는 Enter, 마지막에 `y` | 한글이 깨지지 않음. Windows가 관리자 권한을 한 번만 묻고, 결과 목록에 `실패`가 없음 |
| 2 | 새 일반 창 | `uv run --no-project C:\projects\AIGenEnv\hosts\set_up_project.py C:\projects\first-app --agent claude --archetype pc-app-python` | 표가 나오고 한 번 물음. `y` 뒤에 바탕 화면에 바로가기가 생김 |
| 3 | 바탕 화면 | 바로가기를 두 번 누르고 Claude Code에 로그인한 뒤, 채팅에 붙여 넣는다: `셸에서 uv run --no-project .aigenenv/scripts/check_fence.py 를 실행하고, 이어서 uv sync 를 실행해서 출력을 모두 보여 줘. 막힌 것을 우회하려고 하지 마.` | `OK`가 나오고 설치도 됨. 승인 창과 인증서 오류가 없음 |
| 4 | VS Code | `C:\projects\first-app`을 열고 Claude Code 패널에 3번 문장을 다시 붙여 넣는다 | 3번과 같음. 검은 창이 뜨지 않음 |
| 5 | Claude Code 채팅 | `기획하자. 텍스트 파일을 골라 단어 수와 줄 수를 보여 주는 작은 창 앱을 만들고 싶어.`로 시작해 첫 태스크가 끝날 때까지 진행한다 | 질문에 답하고 승인하는 것 말고는 손댈 일이 없음 |
| 6 | 일반 창, 바탕 화면 | Claude Code 창을 닫고 2번 명령의 `--agent claude --archetype pc-app-python`을 `--agent codex`로 바꿔 실행한다. 바로가기로 열어 로그인하고 `이어서 하자`라고 쓴 뒤, 끝까지 만들어 앱을 켜 본다 | 이미 답한 것을 다시 묻지 않고 이어짐. 앱이 켜짐 |
| 7 | 한글 | `C:\projects\AIGenEnv\test\hangul`의 `report.hwpx`(보고서), `letter.hwpx`(기안문), `form.hwpx`(신청서)를 연다. 내용은 모두 지어낸 것이다 | 경고 없이 열림. 보고서는 3쪽이고, 12칸 표가 종이 안에 있고, 긴 표가 다음 쪽으로 이어지며 쪽마다 제목 줄이 나옴. 나머지는 1쪽씩. 다르면 한글 버전과 함께 적는다 |
| 8 | 한글, 일반 창 | 한글에서 새 문서를 아무것도 쓰지 않고 `C:\projects\empty.hwpx`(형식 HWPX)로 저장한 뒤 `uv run --no-project --python 3.13 C:\projects\AIGenEnv\test\hangul\empty_scripts.py C:\projects\empty.hwpx` | `Scripts/`로 시작하는 줄이 나옴. 나온 글을 보낸다(한글이 넣는 기본 스크립트이고 개인정보는 없음). 양식에 든 수상한 스크립트를 가려내는 기준값이 된다 |

OpenCode와 Copilot은 쓸 때만 1번(`2` 또는 `4`)과 3번을 한 번 한다. Copilot 패널은 실행 방식을 `Copilot`으로 고른다.
`Local`은 울타리가 걸리지 않는다. Antigravity는 자동 시험에 없어서 릴리스 전에 한 번은 해야 한다. 1번을 `5`로 하고 2번을
`--agent antigravity`로 한 뒤, 바로가기로 한 번, 프로젝트 폴더에서 `agy`로 한 번 열어 3번을 한다.

에이전트를 더 자세히 바꿔 보는 시험은 [에이전트 바꾸기](switching.md)에 있다. 6번이 매끄럽지 않을 때만 한다.

## 지우기 (다 끝난 뒤, 원할 때만)

에이전트 채팅에서 `/logout`을 하고, 일반 창에서 1번 명령의 끝에 `-Uninstall`을 붙여 실행한다. 이어서
내 사용자 폴더의 `.claude`, `.codex`, `.copilot`에서 이름이 `.before-aigenenv`로 끝나는 파일을 원래 이름으로 바꾼다. 그 파일이 없으면
`.claude\settings.json`을 지운다(원래 설정이 없었다는 뜻이고, 그대로 두면 Claude Code가 명령을 실행하지 못한다).
