# The same try as tests/pc/windows.ps1, but without administrator rights, as on a person's PC.
param([string]$Checkout, [string]$Agents, [string]$Old)
$ErrorActionPreference = 'Stop'; [Console]::OutputEncoding = New-Object Text.UTF8Encoding($false)
if ($env:PROCESSOR_ARCHITECTURE -eq 'ARM64') { $env:PROCESSOR_ARCHITECTURE = 'AMD64' }
$source = 'C:\projects\AIGenEnv'; New-Item -ItemType Directory -Force C:\projects | Out-Null
if ($Old -eq 'yes') {
    $file = "$Checkout\hosts\pc.py"; $text = [IO.File]::ReadAllText($file)
    $new = $text.Replace('hidden = [PRIVATE] if WINDOWS else [HOME]', 'hidden = [PRIVATE, HOME] if WINDOWS else [HOME]')
    if ($new -eq $text) { throw 'nothing replaced' }; [IO.File]::WriteAllText($file, $new)
}
git clone --quiet $Checkout $source
& ([scriptblock]::Create([IO.File]::ReadAllText("$source\install\windows.ps1"))) -Source $source -Agents ($Agents -split ',') -Tools @() -Folder 'C:\projects' -Yes -AllowAdministrator | Out-Host
foreach ($scope in 'Machine', 'User') { $v = [Environment]::GetEnvironmentVariables($scope); foreach ($n in $v.Keys) { if ($n -notin 'Path', 'TEMP', 'TMP', 'USERNAME', 'PSModulePath', 'PROCESSOR_ARCHITECTURE') { Set-Item "env:$n" $v[$n] } } }
$env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
$ErrorActionPreference = 'Continue'
& icacls.exe C:\Users | Out-Host
$run = 'C:\lab'; New-Item -ItemType Directory -Force $run | Out-Null; & icacls.exe $run /grant "$($env:USERNAME):(OI)(CI)F" | Out-Null
[IO.File]::WriteAllText("$run\inner.cmd", @"
@echo off
set GITHUB_STEP_SUMMARY=
(whoami /groups | findstr /C:S-1-5-32-544 & mkdir C:\projects\plain & git config --global --add safe.directory * & uv run --no-project "$Checkout\tests\pc\try_agents.py" C:\projects\plain --agents $Agents) > $run\out.txt 2>&1
echo %ERRORLEVEL% > $run\done.txt
"@)
& runas.exe /trustlevel:0x20000 "cmd.exe /c $run\inner.cmd" | Out-Host
for ($i = 0; $i -lt 300 -and -not (Test-Path "$run\done.txt"); $i++) { Start-Sleep 5 }
Get-Content -Encoding UTF8 "$run\out.txt" | Out-Host
if (Test-Path "$run\done.txt") { "ended: $(Get-Content "$run\done.txt")" } else { 'no end' }
