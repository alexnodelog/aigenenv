# Installs what AIGenEnv needs on a Windows PC, for every user of the PC. The human pastes one line in a
# normal PowerShell window (Windows PowerShell 5.1 or newer):
#   & ([scriptblock]::Create((Invoke-RestMethod https://raw.githubusercontent.com/alexnodelog/aigenenv/<tag>/install/windows.ps1)))
# From a copy of AIGenEnv already on the PC:
#   $s = 'C:\projects\AIGenEnv'; & ([scriptblock]::Create([IO.File]::ReadAllText("$s\install\windows.ps1"))) -Source $s
# It shows one table of what it will install and asks once. Windows then asks once for administrator rights.
param(
    [ValidateSet('', 'projects', 'everywhere', 'light')]
    [string]$Scope = '',
    [string[]]$Agents,
    [string[]]$Tools,
    [string]$Folder = 'C:\projects',
    [string]$Source = '',
    [switch]$Yes,
    [switch]$CloseLocalhost,
    [switch]$Uninstall,
    # For a PC where every window has administrator rights, such as the ones GitHub tests on.
    [switch]$AllowAdministrator,
    # Set by this script for its own second half, the one with administrator rights.
    $Elevated
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

$Repository = 'alexnodelog/aigenenv'
$Release = 'v0.1.0'

$Programs = Join-Path $env:ProgramFiles 'AIGenEnv'
$AgentFolder = Join-Path $Programs 'agents'
$Bin = Join-Path $Programs 'bin'
$Record = Join-Path $Programs 'installed.txt'
$ScopeFile = Join-Path $Programs 'scope.txt'
$HookFile = Join-Path $Programs 'only-projects.mjs'
$Outcome = Join-Path $Programs 'last-install.json'
$NodeFolder = Join-Path $env:ProgramFiles 'nodejs'
$InnoFolder = Join-Path $env:ProgramFiles 'Inno Setup 7'
$PostgresFolder = Join-Path $env:ProgramFiles 'PostgreSQL\18\bin'
$Utf8 = New-Object Text.UTF8Encoding($false)

$AgentNames = [ordered]@{
    claude = 'Claude Code'; opencode = 'OpenCode'; codex = 'Codex CLI'; copilot = 'GitHub Copilot CLI'; antigravity = 'Antigravity CLI'
}
$ToolNames = [ordered]@{
    pnpm       = '웹 화면·Electron·모바일 앱을 만들 때'
    inno       = '파이썬 PC 앱을 설치 파일로 만들 때'
    postgresql = '데이터를 PostgreSQL에 두는 웹 앱을 만들 때(백업 명령)'
    age        = '백업 파일을 암호로 잠글 때'
}
$Policies = [ordered]@{
    copilot     = @(
        @{ From = 'hosts/copilot/managed-settings.json'; To = Join-Path $env:ProgramFiles 'GitHubCopilot\managed-settings.json' }
        @{ From = 'hosts/copilot/keep-projects-fenced.json'; To = Join-Path $env:ProgramData 'GitHub\Copilot\policy.d\aigenenv.json' }
    )
    codex       = @(@{ From = 'hosts/codex/requirements.toml'; To = Join-Path $env:ProgramData 'OpenAI\Codex\requirements.toml' })
}
# The same places, and two more, on a PC where the agents work only in AIGenEnv projects.
$OnlyProjects = [ordered]@{
    claude      = @(@{ From = 'hosts/only_projects/claude.json'; To = Join-Path $env:ProgramFiles 'ClaudeCode\managed-settings.d\aigenenv.json' })
    opencode    = @(@{ From = 'hosts/only_projects/opencode.js'; To = Join-Path $env:ProgramData 'opencode\plugins\aigenenv-only-projects.js' })
    copilot     = @(
        @{ From = 'hosts/only_projects/copilot-settings.json'; To = $Policies.copilot[0].To }
        @{ From = 'hosts/only_projects/copilot-hook.json'; To = $Policies.copilot[1].To }
    )
    codex       = @(
        @{ From = 'hosts/only_projects/only-projects.cmd'; To = Join-Path $env:ProgramData 'AIGenEnv\only-projects.cmd' }
        @{ From = 'hosts/only_projects/codex.toml'; To = $Policies.codex[0].To }
    )
}
# What the half with administrator rights reads from AIGenEnv.
$ElevatedSources = @(
    'install/windows.ps1', 'install/versions.json', 'hosts/windows-shell/bash.cs', 'hosts/windows-shell/sitecustomize.py',
    'hosts/codex/gitconfig-fenced', 'hosts/copilot/managed-settings.json', 'hosts/copilot/keep-projects-fenced.json', 'hosts/codex/requirements.toml',
    'hosts/only_projects/only-projects.mjs', 'hosts/only_projects/only-projects.cmd', 'hosts/only_projects/claude.json', 'hosts/only_projects/opencode.js',
    'hosts/only_projects/copilot-settings.json', 'hosts/only_projects/copilot-hook.json', 'hosts/only_projects/codex.toml'
)

function Test-Administrator {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    return ([Security.Principal.WindowsPrincipal]$identity).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Get-Sha256([byte[]]$Bytes) {
    $hash = [Security.Cryptography.SHA256]::Create().ComputeHash($Bytes)
    return [BitConverter]::ToString($hash).Replace('-', '').ToLowerInvariant()
}

function Get-Download([string]$Address) {
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    $client = New-Object Net.WebClient
    try { return , $client.DownloadData($Address) }
    finally { $client.Dispose() }
}

function Get-SourceText([string]$Name) {
    if ($Elevated) { return $Elevated.sources.$Name }
    if ($Source) { $bytes = [IO.File]::ReadAllBytes((Join-Path $Source $Name)) }
    else { $bytes = Get-Download "https://raw.githubusercontent.com/$Repository/$Release/$Name" }
    return $Utf8.GetString($bytes)
}

function Invoke-Native([string]$File, [string[]]$Arguments) {
    # Windows PowerShell turns a native program's error stream into errors; only the exit code counts here.
    $ErrorActionPreference = 'Continue'
    $before = [Console]::OutputEncoding
    [Console]::OutputEncoding = $Utf8
    try { & $File @Arguments 2>&1 | ForEach-Object { Write-Host "    $_" } }
    finally { [Console]::OutputEncoding = $before }
    if ($LASTEXITCODE -ne 0) { throw "$(Split-Path -Leaf $File) 종료 코드 $LASTEXITCODE" }
}

function Get-CommandPath([string]$Name) {
    $found = Get-Command $Name -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($found) { return $found.Source }
    return ''
}

function Test-Age {
    # Older versions can neither lock nor open with the keys that 1.4 makes.
    $program = Get-CommandPath 'age.exe'
    if (-not $program) { return $false }
    return ("$(& $program --version)" -match '^v?(\d+\.\d+)') -and ([version]$Matches[1] -ge [version]'1.4')
}

function Test-AnyPath([string[]]$Paths) {
    return [bool]($Paths | Where-Object { $_ -and (Test-Path -LiteralPath $_) })
}

function Update-Path {
    # A program installed a moment ago is on the PC's Path, not yet on this window's.
    $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
}

function Get-PackageVersion([string]$Package) {
    $file = Join-Path $AgentFolder "node_modules\$Package\package.json"
    if (-not (Test-Path -LiteralPath $file)) { return '' }
    return [string]([IO.File]::ReadAllText($file) | ConvertFrom-Json).version
}

function Test-SandboxAccount {
    $ErrorActionPreference = 'Continue'
    & net.exe user srt-sandbox *> $null
    return $LASTEXITCODE -eq 0
}

# ---------------------------------------------------------------- what to install

function New-Row([string]$Id, [string]$Name, [string]$Version, [string]$Why, [string]$Command, [bool]$Present, [string]$Note = '', [bool]$Admin = $true, [string]$Manual = '00') {
    return [pscustomobject]@{ id = $Id; name = $Name; version = $Version; why = $Why; command = $Command; present = $Present; note = $Note; admin = $Admin; manual = $Manual }
}

function Get-Plan([string[]]$Chosen, [string[]]$Extra, $Versions) {
    $wrapped = @($Chosen | Where-Object { $_ -in 'claude', 'opencode' })
    $rows = New-Object Collections.Generic.List[object]
    $rows.Add((New-Row 'git' 'Git for Windows' '최신' '소스 코드 기록. 에이전트의 명령도 여기 든 Git Bash에서 실행' 'winget install Git.Git' (Test-Path "$env:ProgramFiles\Git\bin\bash.exe") -Manual '01'))
    $rows.Add((New-Row 'gh' 'GitHub CLI' '최신' '터미널에서 GitHub 쓰기' 'winget install GitHub.cli' ([bool](Get-CommandPath 'gh.exe')) -Manual '02'))
    $code = @("$env:ProgramFiles\Microsoft VS Code\Code.exe", "$env:LOCALAPPDATA\Programs\Microsoft VS Code\Code.exe")
    $rows.Add((New-Row 'vscode' 'VS Code' '최신' '코드 보기와 터미널' 'winget install Microsoft.VisualStudioCode' (Test-AnyPath $code) -Manual '03'))
    $rows.Add((New-Row 'node' 'Node.js LTS' '최신' '코딩 에이전트와 보호 장치를 실행' 'winget install OpenJS.NodeJS.LTS' (Test-Path "$NodeFolder\node.exe") -Manual '05'))
    $python = @(Get-ChildItem "$Programs\python" -Directory -Filter "cpython-$($Versions.python).*" -ErrorAction SilentlyContinue).Count -gt 0
    $rows.Add((New-Row 'uv' 'uv, Python, pre-commit' "$($Versions.uv.version), $($Versions.python), $($Versions.preCommit)" '파이썬과 점검 스크립트 실행' "GitHub 릴리스 파일을 받아 확인한 뒤 $Bin 에 풀기" ((Test-Path "$Bin\uv.exe") -and $python -and (Test-Path "$Bin\pre-commit.exe")) 'PC 전체 환경 변수 셋(UV_…)을 만듦' -Manual '04'))
    foreach ($agent in $Chosen) {
        $pinned = $Versions.agents.$agent
        if ($agent -eq 'antigravity') {
            $rows.Add((New-Row $agent $AgentNames[$agent] '최신' '코딩 에이전트' 'antigravity.google의 공식 설치 명령' (Test-Path "$env:LOCALAPPDATA\agy\bin") "시험한 버전은 $($pinned.version). 내 계정에만 설치됨" $false))
            continue
        }
        $rows.Add((New-Row $agent $AgentNames[$agent] $pinned.version '코딩 에이전트' "npm install $($pinned.package)" ((Get-PackageVersion $pinned.package) -eq $pinned.version) '시험을 통과한 버전으로 고정. 자동 업데이트 끔'))
    }
    if ($wrapped -and $Scope -ne 'light') {
        $srt = ((Get-PackageVersion $Versions.srt.package) -eq $Versions.srt.version) -and (Test-SandboxAccount) -and ((Test-Path "$Programs\localhost-open") -ne [bool]$CloseLocalhost)
        $rows.Add((New-Row 'srt' '보호 장치 srt' $Versions.srt.version '에이전트의 명령이 내 파일을 못 보게 함' 'npm install, srt windows-install' $srt 'Windows 계정 srt-sandbox와 방화벽 규칙을 만듦. 보호 안에서 이 PC의 localhost에 접속할 수 있음'))
        $rows.Add((New-Row 'wrapper' '셸 감싸기 프로그램' $Release '에이전트의 명령을 보호 장치로 넘김' '이 PC에서 컴파일' $false 'AIGenEnv 프로젝트 폴더에서만 보호함(아래 주의)'))
    }
    if ('copilot' -in $Chosen) {
        $have = (Test-Path "$Programs\pwsh\pwsh.exe") -and (Get-Content -LiteralPath $Record -ErrorAction SilentlyContinue) -contains "powershell|$($Versions.powershell.version)"
        $rows.Add((New-Row 'powershell' 'PowerShell 7' $Versions.powershell.version 'Copilot이 명령을 실행하는 셸' "GitHub 릴리스 파일을 받아 확인한 뒤 $Programs\pwsh 에 풀기" $have))
    }
    if ($Scope -eq 'light') { $rows.Add((New-Row 'policy' '관리 설정 파일' $Release '내 PC 보호를 끔' 'AIGenEnv가 쓴 설정 파일 지우기' $false '이 PC의 모든 사용자에게 적용됨')) }
    else { $rows.Add((New-Row 'policy' '관리 설정 파일' $Release '에이전트를 쓰는 곳을 정하고, 보호를 끄고 쓰지 못하게 함' '설정 파일 쓰기' $false '이 PC의 모든 사용자에게 적용됨')) }
    if ('pnpm' -in $Extra) { $rows.Add((New-Row 'pnpm' 'pnpm' '최신' $ToolNames.pnpm 'winget install pnpm.pnpm' ([bool](Get-CommandPath 'pnpm.exe')) -Manual '05')) }
    if ('inno' -in $Extra) { $rows.Add((New-Row 'inno' 'Inno Setup 7' '최신' $ToolNames.inno 'winget install JRSoftware.InnoSetup.7' (Test-Path "$InnoFolder\ISCC.exe") -Manual '06')) }
    if ('postgresql' -in $Extra) { $rows.Add((New-Row 'postgresql' 'PostgreSQL 명령 도구' '18' $ToolNames.postgresql 'winget install PostgreSQL.PostgreSQL.18 (서버는 빼고)' (Test-Path "$PostgresFolder\pg_dump.exe") -Manual '09')) }
    if ('age' -in $Extra) { $rows.Add((New-Row 'age' 'age' '최신' $ToolNames.age 'winget install FiloSottile.age' (Test-Age) -Manual '10')) }
    if (-not $Source) {
        $rows.Add((New-Row 'aigenenv' 'AIGenEnv' $Release '룰·스킬·설정 틀' "git clone, $Folder\AIGenEnv" $false '' $false))
    }
    if ($Chosen) { $rows.Add((New-Row 'skill' 'project-setup 스킬' $Release '프로젝트 준비를 에이전트에게 물어보기' '에이전트마다 플러그인 또는 파일로' $false '' $false)) }
    if (Test-Path "$env:USERPROFILE\.aigenenv\projects") {
        $rows.Add((New-Row 'scope' '이미 만든 프로젝트' $Release '고른 방식에 맞춤' '프로젝트마다 준비를 다시 하고 커밋' $false '열어 둔 에이전트와 VS Code를 먼저 닫으세요' $false))
    }
    return $rows
}

function Show-Plan($Rows) {
    Write-Host ''
    Write-Host '설치 전 안내' -ForegroundColor Cyan
    foreach ($row in $Rows) {
        $state = if ($row.present) { '이미 있음, 건드리지 않음' } else { "$(if ($row.id -eq 'policy' -and $Scope -eq 'light') { '지움' } else { '설치' })$(if ($row.admin) { ' (관리자 권한)' })" }
        Write-Host "- $($row.name) [$($row.version)]: $state"
        if (-not $row.present) {
            Write-Host "    왜: $($row.why)"
            Write-Host "    방법: $($row.command)"
            if ($row.note) { Write-Host "    주의: $($row.note)" -ForegroundColor Yellow }
        }
    }
}

function Show-Cautions([string[]]$Chosen, [string]$Here) {
    Write-Host ''
    Write-Host '알아 둘 것' -ForegroundColor Yellow
    if ($Scope -eq 'light') {
        Write-Host '- 내 PC 보호가 꺼집니다. 에이전트의 명령이 이 PC의 내 파일을 볼 수 있으니, 에이전트가 묻는 승인을 직접 읽고 판단해야 합니다.'
        Write-Host '- 내 계정의 에이전트 설정에서 AIGenEnv가 더한 보호 설정을 뺍니다. 직접 정한 설정은 그대로입니다.'
        Write-Host '- 오픈소스 모델 전용으로 쓰던 프로젝트는 오픈소스 모델로 바뀝니다. 상용 AI 모델로도 바꿀 수 있는 상태가 됩니다.'
        Write-Host '- 프로젝트의 코드, 룰, 스킬과 설치된 프로그램은 그대로입니다. 보호를 다시 켜려면 이 설치를 다시 실행해 1번이나 2번을 고릅니다.'
        return
    }
    $places = @{ claude = '.claude'; opencode = '.config\opencode'; codex = '.codex'; copilot = '.copilot'; antigravity = '.gemini' }
    # Copilot inside VS Code leaves no sign that can be read here.
    $used = @($Chosen | Where-Object { -not (Test-Path $Record) -and (Test-Path (Join-Path $env:USERPROFILE $places[$_])) } | ForEach-Object { $AgentNames[$_] })
    if ($used) { Write-Host "- 이 PC에서 이미 쓰던 흔적이 있습니다: $($used -join ', '). 아래 제한이 지금 쓰는 방식에도 적용됩니다." }
    if ('claude' -in $Chosen) { Write-Host '- Claude Code: 프로젝트에서는 묻지 않고 알아서 실행하는 방식(auto mode)을 쓸 수 없습니다.' }
    if ('opencode' -in $Chosen) { Write-Host '- OpenCode: VS Code에서는 확장을 설치하면 파일이 열리는 자리 옆에 OpenCode 화면이 열립니다(매뉴얼 03).' }
    if ('codex' -in $Chosen) { Write-Host '- Codex: 전체 접근 방식을 쓸 수 없습니다.' }
    if ('copilot' -in $Chosen) { Write-Host '- Copilot: 승인을 모두 건너뛰는 방식(--yolo)을 쓸 수 없습니다. VS Code에서 쓰려면 프로젝트를 만들 때 여는 화면으로 VS Code를 고릅니다.' }
    if ('antigravity' -in $Chosen) { Write-Host '- Antigravity: 보호 밖에서 명령을 실행할 수 없습니다.' }
    if ($Scope -eq 'projects') {
        Write-Host '- 고른 에이전트는 AIGenEnv 프로젝트가 아닌 폴더에서 일하지 않습니다. 이 PC에서 전에 만들던 다른 앱도 마찬가지입니다.'
        if ('antigravity' -in $Chosen) { Write-Host '- Antigravity의 이 제한은 내 계정 설정에만 넣을 수 있습니다. 그 설정을 지우면 풀립니다.' }
    }
    else {
        Write-Host '- 다른 폴더에는 AIGenEnv의 보호가 없습니다. 에이전트가 묻는 승인을 직접 읽고 판단해야 합니다.'
        if ('opencode' -in $Chosen) { Write-Host '- OpenCode는 자체 보호 기능이 없어서 다른 폴더의 명령이 이 PC의 내 파일을 모두 볼 수 있습니다.' }
        if ('codex' -in $Chosen) { Write-Host '- Codex는 다른 폴더에서도 자체 보호 기능을 쓰고, 막힌 명령은 하나씩 승인해 실행합니다.' }
        if ('copilot' -in $Chosen) { Write-Host '- Copilot으로 만드는 AIGenEnv 프로젝트는 꼭 바탕 화면의 아이콘으로 엽니다. copilot만 치거나 VS Code를 따로 열면 보호가 없어 명령이 거절됩니다.' }
        if ('antigravity' -in $Chosen) { Write-Host '- Antigravity로 만드는 AIGenEnv 프로젝트는 꼭 바탕 화면의 아이콘으로 엽니다. agy만 치거나 VS Code를 따로 열면 보호가 없어 명령이 거절됩니다.' }
        if ($Chosen | Where-Object { $_ -in 'copilot', 'antigravity' }) {
            Write-Host "  터미널에서 열고 싶으면 프로젝트 폴더에서 이 줄을 실행합니다: uv run --no-project `"$Here\hosts\start.py`" ."
        }
    }
    Write-Host '- 프로젝트를 준비할 때 고른 에이전트의 내 계정 설정에 보호 설정을 더합니다. 처음 한 번 원래 파일을 .before-aigenenv로 남깁니다.'
    Write-Host '- 프로젝트는 C:\Users 아래에 둘 수 없습니다. 보호 장치가 그 폴더를 열지 못합니다.'
}

# ---------------------------------------------------------------- with administrator rights

function Add-Record([string]$Line) {
    if ((Get-Content -LiteralPath $Record -Encoding UTF8 -ErrorAction SilentlyContinue) -notcontains $Line) { Add-Content -LiteralPath $Record -Value $Line -Encoding UTF8 }
}

function Install-Winget([string]$Id, [string[]]$Options) {
    $winget = Get-CommandPath 'winget.exe'
    if (-not $winget) { throw 'winget이 없습니다. 매뉴얼의 "winget이 막힌 PC"대로 직접 설치하세요.' }
    Invoke-Native $winget (@('install', '--id', $Id, '--exact', '--source', 'winget', '--accept-source-agreements', '--accept-package-agreements', '--disable-interactivity') + $Options)
    Add-Record "winget|$Id"
}

function Expand-Download([string]$Address, [string]$Sha256, [string]$Target) {
    $bytes = Get-Download $Address
    if ((Get-Sha256 $bytes) -ne $Sha256) { throw "받은 파일의 해시가 공개된 값과 다릅니다: $Address" }
    # In the folder only an administrator can write, so nothing replaces it before it is unpacked.
    $archive = Join-Path $Programs 'download.zip'
    [IO.File]::WriteAllBytes($archive, $bytes)
    try {
        New-Item -ItemType Directory -Force -Path $Target | Out-Null
        Invoke-Native "$env:SystemRoot\System32\tar.exe" @('-xf', $archive, '-C', $Target)
    }
    finally { Remove-Item -LiteralPath $archive }
}

function Set-MachineVariable([string]$Name, [string]$Value) {
    [Environment]::SetEnvironmentVariable($Name, $Value, 'Machine')
    [Environment]::SetEnvironmentVariable($Name, $Value, 'Process')
    Add-Record "variable|$Name"
}

function Add-MachinePath([string]$Entry) {
    # Read and written without expanding %SystemRoot% and the like, which other programs put there.
    $key = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey('SYSTEM\CurrentControlSet\Control\Session Manager\Environment', $true)
    try {
        $now = [string]$key.GetValue('Path', '', [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
        if ($now.Split(';') -contains $Entry) { return }
        $key.SetValue('Path', "$($now.TrimEnd(';'));$Entry", [Microsoft.Win32.RegistryValueKind]::ExpandString)
    }
    finally { $key.Close() }
    Add-Record "path|$Entry"
    # Setting any variable tells Windows that the environment changed.
    [Environment]::SetEnvironmentVariable('AIGENENV_PROGRAMS', $Programs, 'Machine')
    Add-Record 'variable|AIGENENV_PROGRAMS'
}

function Export-RootCertificates([string]$File) {
    # An office network that inspects HTTPS signs with its own root, which Windows trusts and Git, curl and Node do not.
    $seen = @{}
    $text = New-Object Text.StringBuilder
    foreach ($store in 'Root', 'CA') {
        foreach ($certificate in Get-ChildItem "Cert:\LocalMachine\$store") {
            if ($seen[$certificate.Thumbprint] -or $certificate.NotAfter -lt (Get-Date)) { continue }
            $seen[$certificate.Thumbprint] = $true
            $body = [Convert]::ToBase64String($certificate.RawData, 'InsertLineBreaks').Replace("`r`n", "`n")
            [void]$text.Append("-----BEGIN CERTIFICATE-----`n$body`n-----END CERTIFICATE-----`n")
        }
    }
    [IO.File]::WriteAllText($File, $text.ToString())
}

function Install-Packages([string[]]$Packages) {
    $env:NODE_OPTIONS = '--use-system-ca'
    $env:PATH = "$NodeFolder;$env:PATH"
    # npm 12 runs no package install script unless it is named here; these two need theirs.
    Invoke-Native "$NodeFolder\npm.cmd" (@('install', '--global', '--prefix', $AgentFolder, '--allow-scripts=@anthropic-ai/claude-code,@opencode/cli') + $Packages)
}

function Install-Srt($Versions) {
    Install-Packages @("$($Versions.srt.package)@$($Versions.srt.version)")
    $marker = Join-Path $Programs 'localhost-open'
    $arguments = @('windows-install', '--skip-profile-grant', '--force')
    if (-not $Elevated.closeLocalhost) { $arguments += '--allow-loopback' }
    Invoke-Native "$AgentFolder\srt.cmd" $arguments
    # hosts/pc.py reads this file: a project's fence settings must say the same as the installed fence.
    if (-not $Elevated.closeLocalhost) { New-Item -ItemType File -Force -Path $marker | Out-Null }
    elseif (Test-Path $marker) { Remove-Item -LiteralPath $marker }
    Add-Record 'srt|windows-install'
}

function Install-Wrapper {
    New-Item -ItemType Directory -Force -Path "$Programs\shell", "$Programs\fenced-python" | Out-Null
    $target = "$Programs\shell\bash.exe"
    $new = "$Programs\shell\bash-new.exe"
    if (Test-Path $new) { Remove-Item -LiteralPath $new }
    Add-Type -TypeDefinition (Get-SourceText 'hosts/windows-shell/bash.cs') -OutputAssembly $new -OutputType ConsoleApplication
    Move-Item -LiteralPath $new -Destination $target -Force
    [IO.File]::WriteAllText("$Programs\fenced-python\sitecustomize.py", (Get-SourceText 'hosts/windows-shell/sitecustomize.py'), $Utf8)
}

function Install-Uv($Versions) {
    Expand-Download "https://github.com/astral-sh/uv/releases/download/$($Versions.uv.version)/uv-x86_64-pc-windows-msvc.zip" $Versions.uv.sha256.'windows-x64' $Bin
    Set-MachineVariable 'UV_PYTHON_INSTALL_DIR' "$Programs\python"
    Set-MachineVariable 'UV_TOOL_DIR' "$Programs\uv-tools"
    Set-MachineVariable 'UV_TOOL_BIN_DIR' $Bin
    Add-MachinePath $Bin
    $env:UV_SYSTEM_CERTS = 'true'
    $env:UV_CACHE_DIR = Join-Path $Programs 'install-cache'
    try {
        Invoke-Native "$Bin\uv.exe" @('python', 'install', '--no-bin', '--no-registry', $Versions.python)
        Invoke-Native "$Bin\uv.exe" @('tool', 'install', '--force', '--link-mode', 'copy', '--python', $Versions.python, "pre-commit==$($Versions.preCommit)")
    }
    finally { if (Test-Path $env:UV_CACHE_DIR) { Remove-Item -Recurse -Force -LiteralPath $env:UV_CACHE_DIR } }
}

function Protect-PolicyFolder([string]$Folder) {
    # In ProgramData every account may make a folder, and keeps the right to change what is in it. So the folder is
    # made the administrators' own before a policy goes in. Program Files needs none of this.
    if (-not $Folder.StartsWith("$env:ProgramData\")) { return }
    $parent = Split-Path $Folder
    if ($parent -ne $env:ProgramData) { Protect-PolicyFolder $parent }
    New-Item -ItemType Directory -Force -Path $Folder | Out-Null
    if ((Get-Item -LiteralPath $Folder -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "다른 곳으로 이어지는 폴더라 쓰지 않았습니다: $Folder" }
    $administrators = New-Object Security.Principal.SecurityIdentifier 'S-1-5-32-544'
    $rules = New-Object Security.AccessControl.DirectorySecurity
    $rules.SetOwner($administrators)
    $rules.SetAccessRuleProtection($true, $false)
    foreach ($right in @(@('S-1-5-32-544', 'FullControl'), @('S-1-5-18', 'FullControl'), @('S-1-5-32-545', 'ReadAndExecute'))) {
        $who = New-Object Security.Principal.SecurityIdentifier $right[0]
        $rules.AddAccessRule((New-Object Security.AccessControl.FileSystemAccessRule $who, $right[1], 'ContainerInherit, ObjectInherit', 'None', 'Allow'))
    }
    Set-Acl -LiteralPath $Folder -AclObject $rules
}

function Write-Policies([string[]]$Chosen) {
    # The choice holds for every agent this script put on the PC, not only for those named in this run.
    $ours = @($AgentNames.Keys | Where-Object { $_ -in $Chosen -or (Test-Path "$AgentFolder\$_.cmd") })
    $none = [ordered]@{}
    $set, $other = switch ($Elevated.scope) { 'projects' { $OnlyProjects, $Policies } 'light' { $none, $OnlyProjects } default { $Policies, $OnlyProjects } }
    if ($Elevated.scope -eq 'projects') { [IO.File]::WriteAllText($HookFile, (Get-SourceText 'hosts/only_projects/only-projects.mjs'), $Utf8) }
    $wanted = @($ours | Where-Object { $set.Contains($_) } | ForEach-Object { $set[$_] })
    $recorded = @(Get-Content -LiteralPath $Record -Encoding UTF8 -ErrorAction SilentlyContinue)
    $kept = @($set.Values | ForEach-Object { $_ } | ForEach-Object { $_.To })
    foreach ($policy in $other.Values | ForEach-Object { $_ }) {
        if ($policy.To -notin $kept -and $recorded -contains "policy|$($policy.To)" -and (Test-Path $policy.To)) { Remove-Item -Force -LiteralPath $policy.To }
    }
    $command = Join-Path $env:ProgramData 'AIGenEnv\only-projects.cmd'
    foreach ($policy in $wanted) {
        $file = $policy.To
        $text = (Get-SourceText $policy.From).Replace('{node}', "$NodeFolder\node.exe".Replace('\', '/')).Replace('{hook}', $HookFile.Replace('\', '/')).Replace('{command}', $command).Replace('{folder}', (Split-Path $command).Replace('\', '/'))
        $ours = (Get-Content -LiteralPath $Record -Encoding UTF8 -ErrorAction SilentlyContinue) -contains "policy|$file"
        if ((Test-Path $file) -and -not $ours -and [IO.File]::ReadAllText($file) -ne $text) {
            throw "다른 곳에서 만든 관리 설정이 이미 있어 고치지 않았습니다. PC 관리자와 확인하세요: $file"
        }
        Protect-PolicyFolder (Split-Path $file)
        New-Item -ItemType Directory -Force -Path (Split-Path $file) | Out-Null
        # A new file: one that is only written over stays the property of the account that made it.
        if (Test-Path $file) { Remove-Item -Force -LiteralPath $file }
        [IO.File]::WriteAllText($file, $text, $Utf8)
        Add-Record "policy|$file"
    }
    [IO.File]::WriteAllText($ScopeFile, $Elevated.scope, $Utf8)
}

function Install-Row([string]$Id, $Versions) {
    switch ($Id) {
        'git' { Install-Winget 'Git.Git' @('--scope', 'machine') }
        'gh' { Install-Winget 'GitHub.cli' @('--scope', 'machine') }
        'vscode' { Install-Winget 'Microsoft.VisualStudioCode' @('--scope', 'machine') }
        'node' { Install-Winget 'OpenJS.NodeJS.LTS' @('--scope', 'machine') }
        'pnpm' { Install-Winget 'pnpm.pnpm' @('--scope', 'machine') }
        'age' { Install-Winget 'FiloSottile.age' @('--scope', 'machine') }
        'inno' { Install-Winget 'JRSoftware.InnoSetup.7' @('--scope', 'machine'); Add-MachinePath $InnoFolder }
        'postgresql' {
            Install-Winget 'PostgreSQL.PostgreSQL.18' @('--override', '--mode unattended --unattendedmodeui minimal --disable-components server,pgAdmin,stackbuilder --enable-components commandlinetools')
            Add-MachinePath $PostgresFolder
        }
        'uv' { Install-Uv $Versions }
        'powershell' {
            $version = $Versions.powershell.version
            Expand-Download "https://github.com/PowerShell/PowerShell/releases/download/v$version/PowerShell-$version-win-x64.zip" $Versions.powershell.sha256.'windows-x64' "$Programs\pwsh"
            Add-Record "powershell|$version"
        }
        'srt' { Install-Srt $Versions }
        'wrapper' { Install-Wrapper }
        'policy' { Write-Policies $Elevated.agents }
        default { Install-Packages @("$($Versions.agents.$Id.package)@$($Versions.agents.$Id.version)"); Add-MachinePath $AgentFolder }
    }
}

function Invoke-ElevatedPart {
    New-Item -ItemType Directory -Force -Path $Programs, $Bin, $AgentFolder | Out-Null
    if (-not (Test-Path $Record)) { New-Item -ItemType File -Path $Record | Out-Null }
    $versions = (Get-SourceText 'install/versions.json') | ConvertFrom-Json
    Export-RootCertificates "$Programs\certificates.pem"
    [IO.File]::WriteAllText("$Programs\gitconfig-fenced", (Get-SourceText 'hosts/codex/gitconfig-fenced'), $Utf8)
    $results = @()
    foreach ($id in $Elevated.items) {
        Write-Host "== $id" -ForegroundColor Cyan
        try { Install-Row $id $versions; $results += @{ id = $id; ok = $true; message = '' } }
        catch { Write-Host "    실패: $($_.Exception.Message)" -ForegroundColor Red; $results += @{ id = $id; ok = $false; message = $_.Exception.Message } }
    }
    [IO.File]::WriteAllText($Outcome, (ConvertTo-Json @{ run = $Elevated.run; results = $results } -Depth 4), $Utf8)
}

function Invoke-ElevatedUninstall {
    $lines = @(Get-Content -LiteralPath $Record -Encoding UTF8)
    if (Test-Path "$AgentFolder\srt.cmd") { Invoke-Native "$AgentFolder\srt.cmd" @('windows-uninstall') }
    foreach ($line in $lines) {
        $kind, $value = $line -split '\|', 2
        if ($kind -eq 'policy' -and (Test-Path $value)) { Remove-Item -LiteralPath $value }
        if ($kind -eq 'variable') { [Environment]::SetEnvironmentVariable($value, $null, 'Machine') }
        if ($kind -eq 'path' -and $value.StartsWith($Programs)) {
            $key = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey('SYSTEM\CurrentControlSet\Control\Session Manager\Environment', $true)
            $now = [string]$key.GetValue('Path', '', [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
            $key.SetValue('Path', (($now.Split(';') | Where-Object { $_ -ne $value }) -join ';'), [Microsoft.Win32.RegistryValueKind]::ExpandString)
            $key.Close()
        }
    }
    foreach ($folder in $Programs, "$env:ProgramData\sandbox-runtime") {
        if (Test-Path $folder) { Remove-Item -Recurse -Force -LiteralPath $folder }
    }
}

function Start-Elevated([string]$Step, [string[]]$Items, [string[]]$Chosen) {
    $sources = @{}
    foreach ($name in $ElevatedSources) { $sources[$name] = Get-SourceText $name }
    $run = [guid]::NewGuid().ToString()
    $plan = @{ step = $Step; run = $run; items = @($Items); agents = @($Chosen); scope = $Scope; closeLocalhost = [bool]$CloseLocalhost; sources = $sources }
    $bytes = $Utf8.GetBytes((ConvertTo-Json $plan -Depth 5))
    $file = Join-Path ([IO.Path]::GetTempPath()) "aigenenv-$run.json"
    [IO.File]::WriteAllBytes($file, $bytes)
    # The administrator window runs only what was just approved: it checks the plan's hash before using it.
    $code = @"
`$ErrorActionPreference = 'Stop'
try {
    `$bytes = [IO.File]::ReadAllBytes('$($file.Replace("'", "''"))')
    `$hash = [BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash(`$bytes)).Replace('-', '').ToLowerInvariant()
    if (`$hash -ne '$(Get-Sha256 $bytes)') { throw 'The install plan was changed.' }
    `$plan = [Text.Encoding]::UTF8.GetString(`$bytes) | ConvertFrom-Json
    & ([scriptblock]::Create(`$plan.sources.'install/windows.ps1')) -Elevated `$plan
} catch { Write-Host `$_.Exception.Message -ForegroundColor Red; Read-Host 'Enter'; exit 1 }
"@
    $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($code))
    $powershell = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"
    try {
        $process = Start-Process -FilePath $powershell -Verb RunAs -Wait -PassThru -ArgumentList '-NoProfile', '-EncodedCommand', $encoded
        if ($process.ExitCode -ne 0) { throw "관리자 창이 오류로 끝났습니다(종료 코드 $($process.ExitCode))." }
    }
    catch [InvalidOperationException] { throw '관리자 승인을 받지 못해 아무것도 설치하거나 지우지 않았습니다.' }
    finally { Remove-Item -LiteralPath $file -ErrorAction SilentlyContinue }
    if ($Step -eq 'uninstall') { return @() }
    $outcome = [IO.File]::ReadAllText($Outcome) | ConvertFrom-Json
    if ($outcome.run -ne $run) { throw '관리자 창의 결과를 찾지 못했습니다.' }
    return $outcome.results
}

# ---------------------------------------------------------------- as this person

function Install-AIGenEnv {
    $target = Join-Path $Folder 'AIGenEnv'
    $git = Join-Path $env:ProgramFiles 'Git\cmd\git.exe'
    if (Test-Path (Join-Path $target '.git')) {
        Invoke-Native $git @('-C', $target, 'fetch', '--quiet', '--tags', 'origin')
        Invoke-Native $git @('-C', $target, 'checkout', '--quiet', $Release)
        return
    }
    New-Item -ItemType Directory -Force -Path $Folder | Out-Null
    Invoke-Native $git @('clone', '--quiet', '--config', 'advice.detachedHead=false', '--branch', $Release, "https://github.com/$Repository.git", $target)
}

function Install-Antigravity {
    # Google's own installer; there is no npm or winget package.
    & ([scriptblock]::Create((Invoke-RestMethod 'https://antigravity.google/cli/install.ps1')))
}

function Add-CodexProfile([string]$Home_) {
    # The managed file allows only this profile, and Codex does not start where the name is unknown.
    $file = Join-Path $env:USERPROFILE '.codex\config.toml'
    $now = if (Test-Path $file) { [IO.File]::ReadAllText($file) } else { '' }
    if ($now.Contains('[permissions.elsewhere]')) { return }
    if ($now -and -not (Test-Path "$file.before-aigenenv")) { Copy-Item -LiteralPath $file -Destination "$file.before-aigenenv" }
    New-Item -ItemType Directory -Force -Path (Split-Path $file) | Out-Null
    # In TOML what belongs to no table comes first, so our first line goes above the person's own settings.
    $default, $profiles = [IO.File]::ReadAllText((Join-Path $Home_ 'hosts\codex\user-config.toml')).Replace("`r`n", "`n") -split "`n`n", 2
    if ($now -match '(?m)^\s*default_permissions') { $default = '' }
    [IO.File]::WriteAllText($file, "$default`n`n$($now.Trim())`n`n$profiles".TrimStart(), $Utf8)
}

function Install-Skill([string[]]$Chosen, [string]$Home_) {
    $failed = @()
    foreach ($agent in $Chosen) {
        try {
            switch ($agent) {
                { $_ -in 'claude', 'copilot', 'codex' } {
                    $program = Join-Path $AgentFolder "$agent.cmd"
                    try { Invoke-Native $program @('plugin', 'marketplace', 'add', $Home_) } catch { Write-Host '    이미 등록되어 있으면 그대로 씁니다.' }
                    Invoke-Native $program @('plugin', $(if ($agent -eq 'codex') { 'add' } else { 'install' }), 'aigenenv@aigenenv')
                }
                default {
                    $folder = Join-Path $env:USERPROFILE $(if ($agent -eq 'opencode') { '.agents\skills' } else { '.gemini\config\skills' })
                    New-Item -ItemType Directory -Force -Path "$folder\project-setup" | Out-Null
                    Copy-Item -Force -LiteralPath (Join-Path $Home_ 'skills\project-setup\SKILL.md') -Destination "$folder\project-setup"
                }
            }
        }
        catch { $failed += "$($AgentNames[$agent]): $($_.Exception.Message)" }
    }
    if ($failed) { throw ($failed -join ' / ') }
}

function Test-CodexNetwork {
    # Codex answers only when several addresses are reachable; an office network may block one of them.
    $blocked = @()
    foreach ($address in 'https://chatgpt.com', 'https://api.openai.com', 'https://auth.openai.com') {
        $request = [Net.WebRequest]::Create($address)
        $request.Timeout = 10000
        try { $request.GetResponse().Close() }
        catch [Net.WebException] { if (-not $_.Exception.Response) { $blocked += $address } }
    }
    return $blocked
}

function Show-Choices {
    Write-Host @'

AIGenEnv 설치

먼저 볼 것 1: 무료 계정
  Claude Code는 무료 계정으로 쓸 수 없습니다.
  나머지 넷은 무료로 쓸 수 있고, 사용량 제한이 있습니다.

먼저 볼 것 2: 코딩 에이전트를 쓰는 곳
  1. AIGenEnv 전용 (기본)
     AIGenEnv 프로젝트에서만 코딩 에이전트를 씁니다. 다른 폴더에서는 일하지 않습니다. 가장 안전합니다.
     프로젝트는 바탕 화면의 아이콘으로 엽니다. 코딩 에이전트 창에서 열지, VS Code에서 열지는 프로젝트를 만들 때 고릅니다.
  2. AIGenEnv + 일반 폴더 함께 사용
     다른 폴더에서도 코딩 에이전트를 쓸 수 있습니다. 단, 그곳은 AIGenEnv가 보호하지 않습니다.
     AIGenEnv 프로젝트를 여는 방법은 1번과 같습니다.
'@
}

function Read-Scope {
    $now = if (Test-Path $ScopeFile) { [IO.File]::ReadAllText($ScopeFile).Trim() } else { '' }
    $number = switch ($now) { 'everywhere' { '2' } 'light' { '3' } default { '1' } }
    $numbers = '1/2'
    if ($now) {
        Write-Host "지금은 $($number)번입니다."
        $numbers = '1/2/3'
        Write-Host "  3. 가벼운 설치로 바꾸기 (내 PC 보호 없음)"
        Write-Host '     룰과 스킬만 쓰고, 승인과 차단은 코딩 에이전트의 내 설정을 따릅니다. 이미 만든 프로젝트의 보호도 꺼집니다.'
    }
    while ($true) {
        $answer = (Read-Host "코딩 에이전트를 어디에 쓸까요? 나중에 이 설치를 다시 실행해 바꿀 수 있습니다. ($numbers, 그냥 Enter는 $number)").Trim()
        if (-not $answer) { $answer = $number }
        if ($answer -eq '1') { return 'projects' }
        if ($answer -eq '2') { return 'everywhere' }
        if ($answer -eq '3' -and $now) { return 'light' }
        Write-Host "$numbers 중에서 쓰세요."
    }
}

function Read-Choice([string]$Question, $Names, [bool]$Required, [string[]]$Now = @()) {
    Write-Host ''
    Write-Host $Question -ForegroundColor Cyan
    $keys = @($Names.Keys)
    for ($i = 0; $i -lt $keys.Count; $i++) { Write-Host "  $($i + 1). $($Names[$keys[$i]])" }
    $nowNumbers = (1..$keys.Count | Where-Object { $keys[$_ - 1] -in $Now }) -join ','
    while ($true) {
        $answer = (Read-Host $(if ($nowNumbers) { "번호(여러 개는 1,3처럼, 그냥 Enter는 지금 설치된 $nowNumbers)" } elseif ($Required) { '번호(여러 개는 1,3처럼)' } else { '번호(여러 개는 1,3처럼, 없으면 Enter)' })).Trim()
        if (-not $answer) { $answer = $nowNumbers }
        if (-not $answer -and -not $Required) { return @() }
        $picked = @($answer -split '[,\s]+' | Where-Object { $_ })
        if ($picked -and -not ($picked | Where-Object { $_ -notmatch '^\d$' -or [int]$_ -lt 1 -or [int]$_ -gt $keys.Count })) {
            return @($picked | ForEach-Object { $keys[[int]$_ - 1] } | Select-Object -Unique)
        }
        Write-Host '목록에 있는 번호만 쓰세요.'
    }
}

function Get-InstalledAgents {
    if (-not (Test-Path $Record)) { return @() }
    return @($AgentNames.Keys | Where-Object { (Test-Path "$AgentFolder\$_.cmd") -or ($_ -eq 'antigravity' -and (Test-Path "$env:LOCALAPPDATA\agy\bin")) })
}

function Assert-Pc([string[]]$Chosen) {
    $build = [Environment]::OSVersion.Version.Build
    if ($env:PROCESSOR_ARCHITECTURE -ne 'AMD64') { throw 'ARM PC와 32비트 Windows는 지원하지 않습니다.' }
    if ($build -lt 26100) { throw "Windows 11 24H2 이상이 필요합니다. 지금은 빌드 $build 입니다. Windows 업데이트를 먼저 하세요." }
    # Windows' own sandbox came with an update. The same numbers are in hosts/fence.py.
    $needed = @{ 26100 = 9278; 26200 = 9278; 26300 = 9550; 28000 = 2804 }[$build]
    $update = (Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion').UBR
    if ($Scope -ne 'light' -and $needed -and $update -lt $needed -and ($Chosen | Where-Object { $_ -in 'codex', 'copilot', 'antigravity' })) {
        throw "Codex, Copilot, Antigravity의 보호 장치에는 Windows 업데이트가 필요합니다. 지금 빌드는 $build.$update 이고 $build.$needed 이상이어야 합니다. 업데이트를 하거나 이 에이전트들을 빼고 설치하세요."
    }
    if ($Folder.StartsWith((Split-Path $env:USERPROFILE), [StringComparison]::OrdinalIgnoreCase)) { throw 'AIGenEnv와 프로젝트는 C:\Users 아래에 둘 수 없습니다. 예: C:\projects' }
    if (($Chosen | Where-Object { $_ -in 'claude', 'opencode' }) -and (Get-Service seclogon).StartType -eq 'Disabled') {
        throw '보호 장치에 필요한 Windows 서비스 "보조 로그온"이 꺼져 있습니다. PC 관리자에게 켜 달라고 하세요.'
    }
}

function Write-Log([string[]]$Lines) {
    $folder = Join-Path $env:USERPROFILE '.aigenenv'
    New-Item -ItemType Directory -Force -Path $folder | Out-Null
    [IO.File]::AppendAllText((Join-Path $folder "install-$(Get-Date -Format 'yyyy-MM-dd').log"), (($Lines -join "`r`n") + "`r`n"), $Utf8)
}

function Start-Install {
    Write-Host 'AIGenEnv 설치' -ForegroundColor Cyan
    if ((Test-Administrator) -and -not $AllowAdministrator) { throw '일반 PowerShell 창에서 실행하세요. 관리자 권한은 필요할 때 한 번 묻습니다.' }
    # Adding a tool or an agent keeps the choice made before.
    if (-not $Scope -and $Agents -and (Test-Path $ScopeFile)) { $Scope = [IO.File]::ReadAllText($ScopeFile).Trim() }
    if (-not $Scope -or -not $Agents) { Show-Choices }
    if (-not $Scope) { $Scope = Read-Scope }
    $Chosen = if ($Agents) { $Agents } else { Read-Choice '어떤 코딩 에이전트를 쓸까요?' $AgentNames $true (Get-InstalledAgents) }
    $extra = if ($PSBoundParameters.ContainsKey('Tools') -or $Agents) { $Tools } else { Read-Choice '함께 설치할 도구가 있나요? 나중에 다시 실행해 더할 수도 있습니다.' $ToolNames $false }
    $unknown = @($Chosen | Where-Object { -not $AgentNames.Contains($_) }) + @($extra | Where-Object { $_ -and -not $ToolNames.Contains($_) })
    if ($unknown) { throw "모르는 이름입니다: $($unknown -join ', ')" }
    Assert-Pc $Chosen
    $versions = (Get-SourceText 'install/versions.json') | ConvertFrom-Json
    $rows = @(Get-Plan $Chosen $extra $versions)
    Show-Plan $rows
    $here = if ($Source) { $Source } else { Join-Path $Folder 'AIGenEnv' }
    Show-Cautions $Chosen $here
    if (-not $Yes -and (Read-Host "`n이대로 설치할까요? (y/n)") -ne 'y') { Write-Host '아무것도 설치하지 않았습니다.'; return }

    $results = @{}
    $byAdmin = @($rows | Where-Object { $_.admin -and -not $_.present } | ForEach-Object { $_.id })
    if ($byAdmin) {
        Write-Host "`n곧 Windows가 관리자 권한을 묻습니다. 새 창이 열리고, 끝나면 저절로 닫힙니다. 10분쯤 걸릴 수 있습니다."
        foreach ($result in Start-Elevated 'install' $byAdmin $Chosen) { $results[$result.id] = $result }
        Update-Path
    }
    $env:NODE_OPTIONS = '--use-system-ca'
    $mine = [ordered]@{
        aigenenv    = { Install-AIGenEnv }
        antigravity = { Install-Antigravity }
        skill       = { if ('codex' -in $Chosen) { Add-CodexProfile $here }; Install-Skill $Chosen $here }
        scope       = { Invoke-Native "$Bin\uv.exe" @('run', '--no-project', (Join-Path $here 'hosts\scope.py')) }
    }
    foreach ($id in $mine.Keys) {
        if (-not ($rows | Where-Object { $_.id -eq $id -and -not $_.present })) { continue }
        Write-Host "== $id" -ForegroundColor Cyan
        try { & $mine[$id]; $results[$id] = @{ ok = $true; message = '' } }
        catch { $results[$id] = @{ ok = $false; message = $_.Exception.Message } }
    }
    Show-Results $rows $results $Chosen $here (Request-Fence $here)
}

function Invoke-Scope([string]$Here, [string]$Option) {
    $ErrorActionPreference = 'Continue'
    $before = [Console]::OutputEncoding
    [Console]::OutputEncoding = $Utf8
    try { $lines = @(& "$Bin\uv.exe" run --no-project "$Here\hosts\scope.py" $Option 2>&1 | ForEach-Object { "$_" }) }
    finally { [Console]::OutputEncoding = $before }
    if ($LASTEXITCODE -ne 0) { return , @('! 보호 없이 쓰는 프로젝트를 확인하거나 바꾸다가 멈췄습니다. 이 설치를 다시 실행하세요.') }
    return , $lines
}

# A project made before this script ran has no fence, and the coding agent in it says nothing of that.
# Returns the lines for the top of the results.
function Request-Fence([string]$Here) {
    if ($Scope -eq 'light' -or -not (Test-Path "$env:USERPROFILE\.aigenenv\projects")) { return , @() }
    $lines = Invoke-Scope $Here '--without-fence'
    $can = @($lines | Where-Object { $_.StartsWith('? ') } | ForEach-Object { $_.Substring(2) })
    if ($can -and -not $Yes) {
        Write-Host "`n보호 없이 룰과 스킬만 쓰는 프로젝트가 있습니다." -ForegroundColor Cyan
        $can | ForEach-Object { Write-Host "- $_" }
        Write-Host '보호를 켜면 에이전트의 명령이 프로젝트 밖의 내 파일을 보거나 고치지 못하고, 정해 둔 사이트에만 접속합니다. 프로젝트의 코드는 바뀌지 않습니다.'
        Write-Host '이 프로젝트를 열어 둔 에이전트와 VS Code는 먼저 닫으세요.'
        if ((Read-Host '이 프로젝트의 보호를 켤까요? (y/n)') -eq 'y') {
            $can = @()
            $lines = Invoke-Scope $Here '--fence'
            $lines | Where-Object { $_ -match '^(보호를 켰습니다|직접 만든 설정)' } | ForEach-Object { Write-Host $_ }
        }
    }
    return , @(@($lines | Where-Object { $_.StartsWith('! ') } | ForEach-Object { $_.Substring(2) }) +
        @($can | ForEach-Object { "보호 없이 쓰는 프로젝트: $_. 보호를 켜려면 바탕 화면의 AIGenEnv에서 `"코딩 에이전트나 도구 더 설치하기`"를 고르고, 끝날 때 나오는 질문에 y를 쓰세요." }))
}

function New-MenuShortcut([string]$Here) {
    # This window does not have the variables of a uv installed a moment ago. The icon runs the Python that uv finds.
    $env:UV_PYTHON_INSTALL_DIR = "$Programs\python"
    try { Invoke-Native "$Bin\uv.exe" @('run', '--no-project', "$Here\hosts\menu.py", '--make-shortcut'); return $true }
    catch { return $false }
}

function Show-Results($Rows, $Results, [string[]]$Chosen, [string]$Here, [string[]]$Unfenced) {
    $failed = @($Rows | Where-Object { -not $_.present -and -not ($Results[$_.id] -and $Results[$_.id].ok) })
    $warnings = @($failed | ForEach-Object { "$($_.name): $(if ($Results[$_.id]) { $Results[$_.id].message } else { '실행되지 않음' }) (매뉴얼 $($_.manual))" }) + @($Unfenced | Where-Object { $_ })
    if ('codex' -in $Chosen) {
        foreach ($address in Test-CodexNetwork) { $warnings += "Codex가 쓰는 주소에 접속할 수 없습니다: $address. 네트워크 담당자에게 허용을 요청하세요." }
    }
    $table = foreach ($row in $Rows) {
        $state = if ($row.present) { '이미 있음' } elseif ($row -in $failed) { "실패, 매뉴얼 $($row.manual)" } elseif ($row.id -eq 'policy' -and $Scope -eq 'light') { '지움' } else { '설치함' }
        "- $($row.name) [$($row.version)]: $state"
    }
    Write-Host ''
    if ($warnings) {
        Write-Host '먼저 볼 것' -ForegroundColor Red
        $warnings | ForEach-Object { Write-Host "- $_" }
        Write-Host ''
    }
    Write-Host '설치 결과' -ForegroundColor Cyan
    $table | ForEach-Object { Write-Host $_ }
    Write-Log (@("$(Get-Date -Format s) install/windows.ps1 $Release scope=$Scope agents=$($Chosen -join ',')") + ($warnings | ForEach-Object { "! $_" }) + $table)
    if ($failed) { Write-Host "`n고친 뒤 같은 명령을 다시 실행하면 실패한 것만 다시 설치합니다."; return }
    Write-Host "`n다음에 할 일" -ForegroundColor Cyan
    if (New-MenuShortcut $Here) {
        Write-Host '1. 바탕 화면의 "AIGenEnv" 바로가기를 두 번 누르고 "새 프로젝트 만들기"를 고릅니다.'
        Write-Host '2. 프로젝트를 만들면 그 프로젝트의 바로가기가 따로 생깁니다. 그것으로 열고, 처음 한 번 에이전트에 로그인합니다.'
        Write-Host '이미 만든 프로젝트는 그 프로젝트의 바로가기로 이어서 합니다. 코딩 에이전트를 바꿀 때도 그 바로가기를 씁니다. 이 창은 닫아도 됩니다.'
        if (-not $Source -and -not $Yes) {
            # Through Explorer: a program it starts has the new Path. This window does not.
            Write-Host "`n메뉴를 엽니다."
            & explorer.exe (Join-Path ([Environment]::GetFolderPath('Desktop')) 'AIGenEnv.lnk')
        }
        return
    }
    Write-Host '바탕 화면에 바로가기를 만들지 못했습니다. PowerShell 일반 창(관리자 아님)을 새로 열고 아래 줄을 붙여 넣으면 같은 메뉴가 열립니다.'
    Write-Host "uv run --no-project `"$Here\hosts\menu.py`""
}

function Start-Uninstall {
    if (-not (Test-Path $Record)) { throw "AIGenEnv가 설치한 기록이 없습니다: $Record" }
    $left = Get-Content -LiteralPath $Record -Encoding UTF8 | Where-Object { $_ -like 'winget|*' } | ForEach-Object { $_.Substring(7) }
    Write-Host '지울 것' -ForegroundColor Cyan
    Write-Host "- $Programs (코딩 에이전트, uv, Python, 셸 감싸기 프로그램)"
    Write-Host '- 보호 장치의 Windows 계정 srt-sandbox와 방화벽 규칙, 관리 설정 파일, PC 전체 환경 변수'
    Write-Host '되돌릴 것' -ForegroundColor Cyan
    Write-Host '- 내 계정의 에이전트 설정과 프로젝트의 보호 설정에서 AIGenEnv가 더한 것, 에이전트에 넣은 project-setup 스킬. 직접 정한 설정은 그대로 둡니다.'
    Write-Host '남겨 둘 것' -ForegroundColor Cyan
    Write-Host "- 프로젝트 폴더, AIGenEnv 폴더, 에이전트 로그인, 설치 기록($env:USERPROFILE\.aigenenv)"
    if (Test-Path "$env:LOCALAPPDATA\agy") { Write-Host "- Antigravity CLI: 구글이 내 계정에 따로 설치합니다. 지우려면 $env:LOCALAPPDATA\agy 폴더를 지우세요." }
    if ($left) { Write-Host "- winget으로 설치한 프로그램: $($left -join ', ')" }
    if (-not $Yes -and (Read-Host "`n지울까요? (y/n)") -ne 'y') { return }
    $hosts = Join-Path $(if ($Source) { $Source } else { Join-Path $Folder 'AIGenEnv' }) 'hosts'
    $env:UV_PYTHON_INSTALL_DIR = "$Programs\python"
    $had = @('claude', 'opencode', 'codex', 'copilot' | Where-Object { Test-Path "$AgentFolder\$_.cmd" }) + @('antigravity' | Where-Object { Test-Path "$env:USERPROFILE\.gemini\config\skills\project-setup" })
    # Needs the Python and the agents that go next.
    $returned = try { Invoke-Native "$Bin\uv.exe" @('run', '--no-project', "$hosts\give_back.py"); $true } catch { $false }
    try { Start-Elevated 'uninstall' @() @() | Out-Null }
    catch {
        # Nothing was removed, so the projects get their fence again, and the agents the skill.
        try { Install-Skill $had (Split-Path $hosts) } catch { Write-Host $_.Exception.Message }
        try { Invoke-Native "$Bin\uv.exe" @('run', '--no-project', "$hosts\scope.py") } catch { Write-Host $_.Exception.Message }
        throw
    }
    if (Test-Path "$env:LOCALAPPDATA\sandbox-runtime") { Remove-Item -Recurse -Force -LiteralPath "$env:LOCALAPPDATA\sandbox-runtime" }
    $icon = Join-Path ([Environment]::GetFolderPath('Desktop')) 'AIGenEnv.lnk'
    if (Test-Path -LiteralPath $icon) { Remove-Item -LiteralPath $icon }
    Write-Host '지웠습니다.'
    if ($returned) { Write-Host '에이전트 설정도 되돌렸습니다. 남은 프로젝트를 에이전트로 열면 보호 없이 그 에이전트의 평소 설정으로 열립니다.' }
    else { Write-Host '에이전트 설정은 되돌리지 못했습니다. Claude Code는 되돌리기 전까지 명령을 실행하지 못합니다. AIGenEnv를 다시 설치한 뒤 다시 지우면 되돌립니다.' -ForegroundColor Red }
}

if ($Elevated) {
    if ($Elevated.step -eq 'uninstall') { Invoke-ElevatedUninstall } else { Invoke-ElevatedPart }
    return
}
try { if ($Uninstall) { Start-Uninstall } else { Start-Install } }
catch { Write-Host "오류: $($_.Exception.Message)" -ForegroundColor Red }
