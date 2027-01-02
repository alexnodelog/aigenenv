# Installs AIGenEnv on a Windows PC as a person would, tries every coding agent, and takes it off again.
# Windows PowerShell 5.1, run by .github/workflows/pc.yml. Not for a PC somebody uses. ASCII only: 5.1 reads a file
# without a byte order mark in the PC's own code page.
param([Parameter(Mandatory)][string]$Checkout, [string[]]$Agents = @('claude', 'opencode', 'codex', 'copilot'), [switch]$NoWinget, [string]$Folder = 'C:\projects')
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object Text.UTF8Encoding($false)
$source = Join-Path $Folder 'AIGenEnv'
$logs = Join-Path $env:USERPROFILE '.aigenenv\install-*.log'  # with the day in the name, and a day may end meanwhile
# On a PC without winget everything that comes from it is left out, except what is there already.
$tools = if ($NoWinget) { @() } else { 'pnpm', 'inno', 'postgresql', 'age' }
$failures = New-Object Collections.Generic.List[string]

function Write-Summary([string]$Text) {
    Write-Host $Text
    if ($env:GITHUB_STEP_SUMMARY) { [IO.File]::AppendAllText($env:GITHUB_STEP_SUMMARY, "$Text`n") }
}

function Assert-That([string]$Name, [bool]$Right, [string]$Detail = '') {
    Write-Summary "- $(if ($Right) { 'OK' } else { '**FAIL**' }) $Name$(if (-not $Right -and $Detail) { ": $Detail" })"
    if (-not $Right) { $failures.Add($Name) }
}

function Update-Environment {
    # What a new window would have.
    foreach ($scope in 'Machine', 'User') {
        $variables = [Environment]::GetEnvironmentVariables($scope)
        foreach ($name in $variables.Keys) { if ($name -notin 'Path', 'TEMP', 'TMP', 'USERNAME', 'PSModulePath', 'PROCESSOR_ARCHITECTURE') { Set-Item "env:$name" $variables[$name] } }
    }
    $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
}

function Install-All([switch]$Ask) {
    # The script shows its errors and returns, so its own log says how it went.
    Remove-Item -Path $logs -ErrorAction SilentlyContinue
    if ($Ask) { function Read-Host { 'y' } }  # the script's questions, answered
    $install = [scriptblock]::Create([IO.File]::ReadAllText("$source\install\windows.ps1"))
    & $install -Source $source -Scope $scope -Agents $Agents -Tools $tools -Folder $Folder -Yes:(-not $Ask) -AllowAdministrator | Out-Host
    Update-Environment
    if (-not (Test-Path $logs)) { return , @('the script stopped before it installed anything') }
    return , @(Get-Content -Path $logs -Encoding UTF8 | Where-Object { $_.StartsWith('! ') -and -not ($NoWinget -and $_.Contains('winget')) })
}

function Test-Program([string]$Name, [string[]]$Arguments) {
    $ErrorActionPreference = 'Continue'
    $global:LASTEXITCODE = 1
    # All of the output first: Select-Object -First stops the program, and its exit code is lost.
    try { $text = @(& $Name @Arguments 2>&1)[0] } catch { $text = $_.Exception.Message }
    Assert-That "$Name $Arguments" ($LASTEXITCODE -eq 0) "$text"
}

# GitHub's only Windows 11 is on ARM, where Windows runs x64 programs too. The install script supports x64 PCs only.
if ($env:PROCESSOR_ARCHITECTURE -eq 'ARM64') { $env:PROCESSOR_ARCHITECTURE = 'AMD64' }
$update = (Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion').UBR
Write-Summary "## Windows $([Environment]::OSVersion.Version.Build).$update, PowerShell $($PSVersionTable.PSVersion)"
New-Item -ItemType Directory -Force -Path $Folder | Out-Null
& git clone --quiet $Checkout $source
if ($LASTEXITCODE -ne 0) { throw 'git clone failed' }

# A folder for a policy that some program without administrator rights made first, and may change.
$policies = "$env:ProgramData\OpenAI\Codex"
New-Item -ItemType Directory -Force -Path $policies | Out-Null
& icacls.exe $policies /grant '*S-1-5-32-545:(OI)(CI)F' | Out-Null

$scope = 'everywhere'
Write-Host '::group::install'
$warnings = Install-All
Write-Host '::endgroup::'
Assert-That 'install' ($warnings.Count -eq 0) ($warnings -join ' / ')
foreach ($name in @($Agents | ForEach-Object { "$_.cmd" }) + @('uv', 'pre-commit') + $(if (-not $NoWinget) { 'pnpm', 'age', 'pg_dump' })) { Test-Program $name @('--version') }
if (-not $NoWinget) { Assert-That 'Inno Setup' (Test-Path "$env:ProgramFiles\Inno Setup 7\ISCC.exe") }

Write-Host '::group::install again'
$warnings = Install-All
Write-Host '::endgroup::'
# Without winget VS Code fails, and then the script asks to run it again instead of making the icon.
Assert-That 'the menu icon' ((Test-Path (Join-Path ([Environment]::GetFolderPath('Desktop')) 'AIGenEnv.lnk')) -ne [bool]$NoWinget)
if (-not $NoWinget) {
    # The install script opens the menu this way when a person runs it.
    & explorer.exe (Join-Path ([Environment]::GetFolderPath('Desktop')) 'AIGenEnv.lnk')
    $menu = $null
    foreach ($second in 1..30) {
        $menu = Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*\hosts\menu.py*' -and $_.Name -like 'python*' }
        if ($menu) { break }
        Start-Sleep -Seconds 1
    }
    Assert-That 'the menu opens from its icon' ([bool]$menu)
    $menu | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
}
Assert-That 'install again' ($warnings.Count -eq 0) ($warnings -join ' / ')

if ('codex' -in $Agents) {
    $changers = @("$env:ProgramData\OpenAI", $policies, "$policies\requirements.toml" | ForEach-Object { Get-Acl -LiteralPath $_ } | ForEach-Object {
        $_.GetOwner([Security.Principal.SecurityIdentifier]).Value
        $_.GetAccessRules($true, $true, [Security.Principal.SecurityIdentifier]) | Where-Object { "$($_.FileSystemRights)" -notmatch '^ReadAndExecute' } | ForEach-Object { $_.IdentityReference.Value }
    } | Where-Object { $_ -notin 'S-1-5-32-544', 'S-1-5-18' })
    Assert-That 'only administrators can change the Codex policy' ($changers.Count -eq 0) ($changers -join ' ')
}

# A person starts the agents without administrator rights, but every window here has them. runas takes them away.
$run = Join-Path $Folder 'as-a-person'
New-Item -ItemType Directory -Force -Path $run | Out-Null
& icacls.exe $run /grant "$($env:USERNAME):(OI)(CI)F" | Out-Null

function Test-Agents([string]$Name, [string]$Options, [int]$Minutes) {
    Remove-Item "$run\ended.txt", "$run\summary.md", "$run\output.txt" -ErrorAction SilentlyContinue
    [IO.File]::WriteAllText("$run\try.cmd", @"
@echo off
set GITHUB_STEP_SUMMARY=$run\summary.md
whoami /groups | findstr /C:"S-1-5-32-544" > $run\administrators.txt
uv run --no-project "$Checkout\tests\pc\try_agents.py" $run --agents $($Agents -join ',') $Options > $run\output.txt 2>&1
>$run\ended.txt echo %ERRORLEVEL%
"@)
    & runas.exe /trustlevel:0x20000 "cmd.exe /c $run\try.cmd" | Out-Host
    for ($i = 0; $i -lt $Minutes * 12 -and -not (Test-Path "$run\ended.txt"); $i++) { Start-Sleep 5 }
    if (Test-Path "$run\output.txt") { Get-Content -Encoding UTF8 "$run\output.txt" | Out-Host }
    if (Test-Path "$run\summary.md") { Write-Summary ([IO.File]::ReadAllText("$run\summary.md")) }
    Assert-That "no administrator rights while the agents run ($Name)" ([bool](Select-String -Quiet -Path "$run\administrators.txt" -Pattern 'deny only'))
    Assert-That "coding agents, $Name (the table above)" ((Test-Path "$run\ended.txt") -and (Get-Content "$run\ended.txt").Trim() -eq '0')
}

Test-Agents 'projects and other folders' '' 45
Write-Host '::group::nobody to ask'
$warnings = Install-All
Write-Host '::endgroup::'
Assert-That 'a project without the fence is named' (@($warnings | Where-Object { $_.Contains('light-left') }).Count -eq 1) ($warnings -join ' / ')
# The same PC in every direction, with "yes" to every question of the script: projects only, other folders too, and the
# light install without a fence.
$now = $scope
foreach ($step in @('projects', '--only-projects'), @('light', '--light'), @('everywhere', '--elsewhere'), @('light', ''), @('projects', ''), @('everywhere', '--elsewhere')) {
    $scope = $step[0]
    $name = "$now to $scope"
    $now = $scope
    Write-Host "::group::change $name"
    $warnings = Install-All -Ask
    Write-Host '::endgroup::'
    Assert-That "change $name" ($warnings.Count -eq 0) ($warnings -join ' / ')
    $records = @(Get-ChildItem "$env:USERPROFILE\.aigenenv\projects\*\here.json")
    $fenced = @($records | Where-Object { Select-String -Quiet -LiteralPath $_.FullName -Pattern '"isolated": true' })
    Assert-That "change ${name}: the projects" ($fenced.Count -eq $(if ($scope -eq 'light') { 0 } else { $records.Count })) "$($fenced.Count) of $($records.Count) have the fence"
    if ($scope -eq 'light') {
        $left = @('.codex\config.toml', '.claude\settings.json', '.copilot\settings.json') | ForEach-Object { Join-Path $env:USERPROFILE $_ } | Where-Object { (Test-Path $_) -and (Select-String -Quiet -LiteralPath $_ -Pattern 'permissions.elsewhere|GIT_BASH_PATH|only-projects|AIGENENV_WORKTREES') }
        $left = @($left) + @("$env:ProgramData\OpenAI\Codex\requirements.toml", "$env:ProgramFiles\GitHubCopilot\managed-settings.json", "$env:ProgramFiles\ClaudeCode\managed-settings.d\aigenenv.json" | Where-Object { Test-Path $_ })
        Assert-That "change ${name}: no settings of ours" ($left.Count -eq 0) ($left -join ', ')
    }
    if ($step[1]) { Test-Agents $name $step[1] 20 }
}

Write-Host '::group::uninstall'
& ([scriptblock]::Create([IO.File]::ReadAllText("$source\install\windows.ps1"))) -Source $source -Uninstall -Yes -AllowAdministrator
Write-Host '::endgroup::'
Assert-That 'uninstall: the menu icon' (-not (Test-Path (Join-Path ([Environment]::GetFolderPath('Desktop')) 'AIGenEnv.lnk')))
$mine = @('.codex\config.toml', '.claude\settings.json', '.copilot\settings.json', '.copilot\hooks\aigenenv.json') | ForEach-Object { Join-Path $env:USERPROFILE $_ } | Where-Object { Test-Path $_ }
$ours = @($mine | Where-Object { Select-String -Quiet -LiteralPath $_ -Pattern 'permissions.elsewhere|GIT_BASH_PATH|only-projects|AIGENENV_WORKTREES' })
Assert-That 'uninstall: my own settings' ($ours.Count -eq 0) ($ours -join ', ')
$skill = @(@('.agents\skills\project-setup', '.gemini\config\skills\project-setup', '.claude\plugins\cache\aigenenv', '.codex\plugins\cache\aigenenv') | ForEach-Object { Join-Path $env:USERPROFILE $_ } | Where-Object { Test-Path $_ })
$skill += @(@('.claude\settings.json', '.claude\plugins\installed_plugins.json', '.codex\config.toml', '.copilot\settings.json') | ForEach-Object { Join-Path $env:USERPROFILE $_ } | Where-Object { (Test-Path $_) -and (Select-String -Quiet -LiteralPath $_ -Pattern 'aigenenv@aigenenv') })
Assert-That 'uninstall: the project-setup skill' ($skill.Count -eq 0) ($skill -join ', ')
$fences = @(Get-ChildItem -Path "$run\*\.claude\settings.json", "$run\*\.codex\config.toml" -Force -ErrorAction SilentlyContinue)
Assert-That 'uninstall: the projects'' fence settings' ($fences.Count -eq 0) ($fences.FullName -join ', ')
Assert-That 'uninstall: programs' (-not (Test-Path "$env:ProgramFiles\AIGenEnv"))
Assert-That 'uninstall: Windows account' (-not (Get-LocalUser -Name 'srt-sandbox' -ErrorAction SilentlyContinue))
Assert-That 'uninstall: managed settings' (-not (Test-Path "$env:ProgramFiles\GitHubCopilot\managed-settings.json"))

if ($failures.Count) { Write-Host "::error::Failed: $($failures -join ', ')"; exit 1 }
exit 0
