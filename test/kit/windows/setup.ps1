# AIGenEnv test kit: the Windows steps that look at the PC or need administrator rights.
# Run through t.cmd:  t check | t install | t install-powershell | t open-localhost | t close-localhost | t codex-policy | t antigravity-policy | t uninstall   (Windows PowerShell 5.1)
param(
    [Parameter(Mandatory = $true)][ValidateSet('check', 'install', 'install-powershell', 'open-localhost', 'close-localhost', 'codex-policy', 'antigravity-policy', 'uninstall')][string]$Step,
    [Parameter(Mandatory = $true)][string]$Root
)
$ErrorActionPreference = 'Stop'
$Root = $Root.TrimEnd('\')
$Kit = Join-Path $Root 'kit'
$Programs = Join-Path $env:ProgramFiles 'aigenenv-test'
$Agents = Join-Path $Programs 'agents'
$Record = Join-Path $Programs 'installed.txt'
$CopilotPolicy = Join-Path $env:ProgramFiles 'GitHubCopilot\managed-settings.json'
$CodexPolicy = Join-Path $env:ProgramData 'OpenAI\Codex\requirements.toml'
$AntigravityPolicy = Join-Path $env:ProgramData 'Antigravity\admin_settings.json'
$Results = Join-Path $Root 'results'
$Versions = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $Kit 'versions.json') | ConvertFrom-Json

function Test-Administrator {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    return ([Security.Principal.WindowsPrincipal]$identity).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Get-CommandPath([string]$Name) {
    $found = Get-Command $Name -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($found) { return $found.Source }
    return ''
}

function Get-FirstLine([string]$File, [string[]]$Arguments) {
    if (-not $File) { return '없음' }
    $ErrorActionPreference = 'Continue'
    return [string](& $File @Arguments 2>&1 | Select-Object -First 1)
}

function Get-CertificateIssuer([string]$HostName) {
    $client = New-Object Net.Sockets.TcpClient
    try {
        $client.Connect($HostName, 443)
        $stream = New-Object Net.Security.SslStream($client.GetStream())
        $stream.AuthenticateAsClient($HostName)
        return $stream.RemoteCertificate.Issuer
    }
    catch { return "확인 못 함: $($_.Exception.Message)" }
    finally { $client.Close() }
}

function Test-SandboxAccount {
    $ErrorActionPreference = 'Continue'
    & net.exe user srt-sandbox *> $null
    return $LASTEXITCODE -eq 0
}

function Save-Text([string]$Name, [string[]]$Lines) {
    New-Item -ItemType Directory -Force -Path $Results | Out-Null
    $file = Join-Path $Results ("{0}-{1}.txt" -f $Name, (Get-Date -Format 'yyyyMMdd-HHmmss'))
    [IO.File]::WriteAllLines($file, $Lines)
    Write-Host "저장: $file"
}

function Invoke-Native([string]$File, [string[]]$Arguments) {
    # Windows PowerShell turns a native program's error stream into errors; only the exit code counts here.
    $ErrorActionPreference = 'Continue'
    $before = [Console]::OutputEncoding
    [Console]::OutputEncoding = [Text.Encoding]::UTF8
    try { & $File @Arguments 2>&1 | ForEach-Object { Write-Host "    $_" } }
    finally { [Console]::OutputEncoding = $before }
    if ($LASTEXITCODE -ne 0) { throw "$File 종료 코드 $LASTEXITCODE" }
}

function Show-Check {
    $windows = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'
    $antivirus = try { (Get-CimInstance -Namespace root/SecurityCenter2 -ClassName AntiVirusProduct).displayName -join ', ' } catch { '확인 못 함' }
    $variables = Get-ChildItem Env: | Where-Object { $_.Name -match '^(CLAUDE|CODEX|COPILOT|OPENCODE|UV_|NODE_|GIT_SSL|SSL_CERT|HTTPS?_PROXY)' } | ForEach-Object { $_.Name }
    $listeners = [Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties().GetActiveTcpListeners()
    $busy = @($listeners | Where-Object { $_.Port -ge 60080 -and $_.Port -le 60089 } | ForEach-Object { $_.Port } | Sort-Object -Unique)
    $lines = @(
        "Windows: $((Get-CimInstance Win32_OperatingSystem).Caption) $($windows.DisplayVersion) 빌드 $($windows.CurrentBuild).$($windows.UBR)"
        "관리자 창인가: $(Test-Administrator)"
        "보조 로그온 서비스: $((Get-Service seclogon).Status) / $((Get-Service seclogon).StartType)"
        "실행 정책: $(Get-ExecutionPolicy)"
        "PowerShell: $($PSVersionTable.PSVersion) / pwsh: $(Get-FirstLine (Get-CommandPath 'pwsh.exe') @('--version')) / 시험용 pwsh 있음: $(Test-Path "$Programs\pwsh\pwsh.exe")"
        "Git: $(Get-FirstLine (Get-CommandPath 'git.exe') @('--version')) / $(Get-CommandPath 'git.exe')"
        "Git Bash 있음: $(Test-Path (Join-Path $env:ProgramFiles 'Git\bin\bash.exe'))"
        "Node: $(Get-FirstLine (Get-CommandPath 'node.exe') @('--version')) / $(Get-CommandPath 'node.exe')"
        "gh: $(Get-FirstLine (Get-CommandPath 'gh.exe') @('--version'))"
        "winget: $(Get-FirstLine (Get-CommandPath 'winget.exe') @('--version'))"
        "원래 쓰던 Claude Code: $(Get-CommandPath 'claude.exe')"
        "WSL의 bash: $(Test-Path (Join-Path $env:SystemRoot 'System32\bash.exe'))"
        "백신: $antivirus"
        "npm 저장소 인증서 발급자: $(Get-CertificateIssuer 'registry.npmjs.org')"
        "pypi 인증서 발급자: $(Get-CertificateIssuer 'pypi.org')"
        "이미 있는 관련 환경 변수: $(if ($variables) { $variables -join ', ' } else { '없음' })"
        "Copilot 관리 설정 파일 있음: $(Test-Path $CopilotPolicy)"
        "Codex 관리 요구사항 파일 있음: $(Test-Path $CodexPolicy)"
        "srt가 쓸 포트 60080~60089 사용 중: $(if ($busy) { $busy -join ', ' } else { '없음' })"
        "시험용 프로그램 설치됨: $(Test-Path $Record)"
    )
    $lines | ForEach-Object { Write-Host $_ }
    Save-Text 'pc' $lines
}

function Export-RootCertificates([string]$File) {
    $seen = @{}
    $text = New-Object Text.StringBuilder
    foreach ($store in 'LocalMachine\Root', 'LocalMachine\CA', 'CurrentUser\Root', 'CurrentUser\CA') {
        foreach ($certificate in Get-ChildItem "Cert:\$store") {
            if ($seen[$certificate.Thumbprint] -or $certificate.NotAfter -lt (Get-Date)) { continue }
            $seen[$certificate.Thumbprint] = $true
            $body = [Convert]::ToBase64String($certificate.RawData, 'InsertLineBreaks')
            [void]$text.Append("-----BEGIN CERTIFICATE-----`n$($body.Replace("`r`n", "`n"))`n-----END CERTIFICATE-----`n")
        }
    }
    [IO.File]::WriteAllText($File, $text.ToString())
}

function Expand-Download([string]$Address, [string]$Sha256, [string]$Folder) {
    $archive = Join-Path $env:TEMP 'aigenenv-download.zip'
    [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
    (New-Object Net.WebClient).DownloadFile($Address, $archive)
    $hash = [Security.Cryptography.SHA256]::Create().ComputeHash([IO.File]::ReadAllBytes($archive))
    $actual = [BitConverter]::ToString($hash).Replace('-', '').ToLowerInvariant()
    if ($actual -ne $Sha256) { throw "받은 파일의 해시가 공개된 값과 다름: $Address" }
    New-Item -ItemType Directory -Force -Path $Folder | Out-Null
    Invoke-Native "$env:SystemRoot\System32\tar.exe" @('-xf', $archive, '-C', $Folder)
    Remove-Item -LiteralPath $archive
}

function Install-Uv {
    # Not uv's own install script: it stops when the execution policy blocks script files.
    Expand-Download "https://github.com/astral-sh/uv/releases/download/$($Versions.uv)/uv-x86_64-pc-windows-msvc.zip" $Versions.uvSha256 "$Programs\bin"
}

function Install-PowerShell {
    # Not winget: its package is MSIX, which a PC-wide install refused with "Access is denied" (0x80070005).
    $name = "PowerShell-$($Versions.powershell)-win-x64.zip"
    Expand-Download "https://github.com/PowerShell/PowerShell/releases/download/v$($Versions.powershell)/$name" $Versions.powershellSha256 "$Programs\pwsh"
    Write-Host "    설치됨: $(Get-FirstLine "$Programs\pwsh\pwsh.exe" @('--version'))"
}

function Write-Policy([string]$File, [string]$ExportName) {
    $ours = (Get-Content -LiteralPath $Record) -contains "policy|$File"
    if ((Test-Path $File) -and -not $ours) { throw "이 도구가 만들지 않은 파일이 이미 있어서 건드리지 않음: $File" }
    New-Item -ItemType Directory -Force -Path (Split-Path $File) | Out-Null
    # Printed by the kit's own settings module, so the policy has one source.
    $address = ([Uri](Join-Path $Kit 'settings.mjs')).AbsoluteUri
    $code = "import('$address').then(m=>{const v=m.$ExportName;process.stdout.write(typeof v==='string'?v:JSON.stringify(v,null,2))})"
    $text = (& (Join-Path $env:ProgramFiles 'nodejs\node.exe') -e $code) -join "`n"
    if ($LASTEXITCODE -ne 0 -or -not $text) { throw '설정 내용을 만들지 못함' }
    [IO.File]::WriteAllText($File, "$text`n")
    if (-not $ours) { Add-Content -LiteralPath $Record -Value "policy|$File" }
}

function Install-Kit {
    if (-not (Test-Administrator)) { throw '관리자 창에서 실행하세요. 시작 단추를 오른쪽 클릭하고 "터미널(관리자)"를 고릅니다.' }
    $bash = Join-Path $env:ProgramFiles 'Git\bin\bash.exe'
    if (-not (Test-Path $bash)) { throw "Git for Windows가 $bash 에 없습니다. 매뉴얼 01대로 먼저 설치하세요." }
    $node = Join-Path $env:ProgramFiles 'nodejs\node.exe'
    $npm = Join-Path $env:ProgramFiles 'nodejs\npm.cmd'
    $needNode = -not (Test-Path $node)
    $packages = @($Versions.srt, $Versions.claude, $Versions.opencode, $Versions.codex, $Versions.copilot)

    Write-Host "설치할 것 (모두 시험이 끝나면 ""$Root\t"" uninstall 로 지웁니다)"
    Write-Host "  Node.js LTS            $(if ($needNode) { 'winget, PC 전체용' } else { '이미 있음, 건드리지 않음' })"
    Write-Host "  PowerShell 7           $Programs\pwsh ($($Versions.powershell), Copilot에 필요)"
    Write-Host "  에이전트 네 종과 srt   $Agents"
    $packages | ForEach-Object { Write-Host "                           $_" }
    Write-Host "  uv, Python $($Versions.python)        $Programs"
    Write-Host "  셸 감싸기 프로그램     $Programs\shell\bash.exe (이 PC에서 컴파일)"
    Write-Host '  srt 격리 장치          Windows 계정 srt-sandbox와 방화벽 규칙을 만듦'
    Write-Host "  관리 설정 파일 두 개   $CopilotPolicy"
    Write-Host "                         $CodexPolicy"
    Write-Host '  원래 쓰던 Git과 Claude Code는 건드리지 않습니다.'
    if ((Read-Host '설치할까요? (y/n)') -ne 'y') { Write-Host '설치하지 않았습니다.'; return }

    New-Item -ItemType Directory -Force -Path $Programs, "$Programs\bin", "$Programs\shell" | Out-Null
    if (-not (Test-Path $Record)) { New-Item -ItemType File -Path $Record | Out-Null }
    $outcome = New-Object Collections.Generic.List[string]
    $steps = [ordered]@{
        'Node.js' = {
            if ($needNode) {
                Invoke-Native 'winget' @('install', '--id', 'OpenJS.NodeJS.LTS', '--exact', '--scope', 'machine', '--accept-source-agreements', '--accept-package-agreements')
                Add-Content -LiteralPath $Record -Value 'winget|OpenJS.NodeJS.LTS'
            }
        }
        'PowerShell 7' = { Install-PowerShell }
        '인증서 묶음' = { Export-RootCertificates "$Programs\certificates.pem" }
        '에이전트와 srt' = {
            $env:NODE_OPTIONS = '--use-system-ca'
            $env:PATH = "$env:ProgramFiles\nodejs;$env:PATH"
            # npm 12 runs no package install script unless it is named here; these two need theirs.
            Invoke-Native $npm (@('install', '--global', '--prefix', $Agents, '--allow-scripts=@anthropic-ai/claude-code,@opencode/cli') + $packages)
        }
        'uv와 Python' = {
            Install-Uv
            $env:UV_PYTHON_INSTALL_DIR = "$Programs\python"
            $env:UV_SYSTEM_CERTS = 'true'
            Invoke-Native "$Programs\bin\uv.exe" @('python', 'install', '--no-bin', '--no-registry', $Versions.python)
        }
        '셸 감싸기 프로그램' = {
            $target = "$Programs\shell\bash.exe"
            if (Test-Path $target) { Remove-Item -LiteralPath $target }
            $source = Get-Content -Raw -Encoding UTF8 -LiteralPath (Join-Path $Kit 'windows\bash.cs')
            Add-Type -TypeDefinition $source -OutputAssembly $target -OutputType ConsoleApplication
        }
        'srt 격리 장치' = { Set-Localhost $true }
        'Copilot 관리 설정' = { Write-Policy $CopilotPolicy 'COPILOT_MANAGED' }
        'Codex 관리 요구사항' = { Write-Policy $CodexPolicy 'CODEX_REQUIREMENTS' }
    }
    foreach ($name in $steps.Keys) {
        Write-Host "== $name"
        try { & $steps[$name]; $outcome.Add("성공  $name") }
        catch { $outcome.Add("실패  $name : $($_.Exception.Message)") }
    }
    Write-Host ''
    $sorted = @($outcome | Where-Object { $_ -like '실패*' }) + @($outcome | Where-Object { $_ -like '성공*' })
    foreach ($name in 'claude', 'opencode', 'codex', 'copilot', 'srt') { $sorted += "판    $name : $(Get-FirstLine "$Agents\$name.cmd" @('--version'))" }
    $sorted += "판    uv : $(Get-FirstLine "$Programs\bin\uv.exe" @('--version'))"
    $sorted | ForEach-Object { Write-Host $_ }
    Save-Text 'install' $sorted
    Write-Host '이 관리자 창을 닫고, 일반 PowerShell 창을 새로 열어 다음 단계로 가세요.'
}

# Whether commands inside the fence may connect to localhost is one setting for the whole PC.
# The marker file tells the kit which way srt was installed; only an administrator can change it.
function Set-Localhost([bool]$Open) {
    $marker = Join-Path $Programs 'localhost-open'
    $arguments = @('windows-install', '--skip-profile-grant', '--force')
    if ($Open) { $arguments += '--allow-loopback' }
    Invoke-Native "$Agents\srt.cmd" $arguments
    if ($Open) { New-Item -ItemType File -Force -Path $marker | Out-Null }
    elseif (Test-Path $marker) { Remove-Item -LiteralPath $marker }
}

function Switch-Localhost([bool]$Open) {
    if (-not (Test-Administrator)) { throw '관리자 창에서 실행하세요.' }
    if (-not (Test-Path "$Agents\srt.cmd")) { throw "먼저 ""$Root\t"" install 을 실행하세요." }
    Set-Localhost $Open
    Write-Host ''
    Write-Host "성공: 울타리 안에서 이 PC의 localhost 접속을 $(if ($Open) { '열었습니다' } else { '막았습니다' })."
    Write-Host '이 관리자 창을 닫고, 일반 PowerShell 창에서 prepare 부터 다시 하세요. 예전 저장소의 울타리 설정은 맞지 않아 명령이 실행되지 않습니다.'
}

function Update-CodexPolicy {
    if (-not (Test-Administrator)) { throw '관리자 창에서 실행하세요.' }
    if (-not (Test-Path $Record)) { throw "먼저 ""$Root\t"" install 을 실행하세요." }
    Write-Policy $CodexPolicy 'CODEX_REQUIREMENTS'
    Write-Host "성공: Codex가 우리 울타리(aigenenv)만 쓰게 했습니다. $CodexPolicy"
    Write-Host '이 관리자 창을 닫고 일반 PowerShell 창에서 이어서 하세요.'
}

function Install-AntigravityPolicy {
    if (-not (Test-Administrator)) { throw '관리자 창에서 실행하세요.' }
    if (-not (Test-Path $Record)) { throw "먼저 ""$Root\t"" install 을 실행하세요." }
    Write-Policy $AntigravityPolicy 'ANTIGRAVITY_MANAGED'
    Write-Host "성공: Antigravity의 기본 권한을 '승인 받기'로 정했습니다. $AntigravityPolicy"
    Write-Host '이 관리자 창을 닫고 일반 PowerShell 창에서 이어서 하세요.'
}

function Uninstall-Kit {
    if (-not (Test-Administrator)) { throw '관리자 창에서 실행하세요.' }
    if (-not (Test-Path $Record)) { throw "설치 기록이 없습니다: $Record" }
    $items = @(Get-Content -LiteralPath $Record)
    Write-Host '지울 것:'
    Write-Host "  $Programs, srt 격리 장치(계정 srt-sandbox, 방화벽 규칙)"
    $items | ForEach-Object { Write-Host "  $_" }
    if ((Read-Host '지울까요? (y/n)') -ne 'y') { return }
    if (Test-Path "$Agents\srt.cmd") { Invoke-Native "$Agents\srt.cmd" @('windows-uninstall') }
    foreach ($item in $items) {
        $kind, $value = $item -split '\|', 2
        if ($kind -eq 'policy' -and (Test-Path $value)) {
            Remove-Item -LiteralPath $value
            $folder = Split-Path $value
            if (-not (Get-ChildItem -Force -LiteralPath $folder)) { Remove-Item -LiteralPath $folder }
        }
        if ($kind -eq 'winget') { Invoke-Native 'winget' @('uninstall', '--id', $value, '--exact') }
    }
    foreach ($folder in $Programs, "$env:ProgramData\sandbox-runtime", "$env:LOCALAPPDATA\sandbox-runtime") {
        if (Test-Path $folder) { Remove-Item -Recurse -Force -LiteralPath $folder }
    }
    $lines = @(
        "프로그램 폴더 남음: $(Test-Path $Programs)"
        "Copilot 관리 설정 남음: $(Test-Path $CopilotPolicy)"
        "Codex 관리 요구사항 남음: $(Test-Path $CodexPolicy)"
        "Antigravity 관리 설정 남음: $(Test-Path $AntigravityPolicy)"
        "srt-sandbox 계정 남음: $(Test-SandboxAccount)"
        "원래 쓰던 Git 있음: $(Test-Path (Join-Path $env:ProgramFiles 'Git\bin\git.exe'))"
        "원래 쓰던 Claude Code 있음: $(Test-Path (Join-Path $env:USERPROFILE '.local\bin\claude.exe'))"
    )
    $lines | ForEach-Object { Write-Host $_ }
    Save-Text 'uninstall' $lines
}

try {
    switch ($Step) {
        'check' { Show-Check }
        'install' { Install-Kit }
        'install-powershell' {
            if (-not (Test-Administrator)) { throw '관리자 창에서 실행하세요.' }
            Install-PowerShell
        }
        'open-localhost' { Switch-Localhost $true }
        'close-localhost' { Switch-Localhost $false }
        'codex-policy' { Update-CodexPolicy }
        'antigravity-policy' { Install-AntigravityPolicy }
        'uninstall' { Uninstall-Kit }
    }
}
catch {
    Write-Host "오류: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
