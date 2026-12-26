param([string]$Checkout)
$ErrorActionPreference = 'Stop'; [Console]::OutputEncoding = New-Object Text.UTF8Encoding($false)
if ($env:PROCESSOR_ARCHITECTURE -eq 'ARM64') { $env:PROCESSOR_ARCHITECTURE = 'AMD64' }
$source = 'C:\projects\AIGenEnv'; New-Item -ItemType Directory -Force C:\projects | Out-Null; git clone --quiet $Checkout $source
& ([scriptblock]::Create([IO.File]::ReadAllText("$source\install\windows.ps1"))) -Source $source -Agents @('codex', 'copilot') -Tools @() -Folder 'C:\projects' -Yes -AllowAdministrator | Out-Host
foreach ($scope in 'Machine', 'User') { $v = [Environment]::GetEnvironmentVariables($scope); foreach ($n in $v.Keys) { if ($n -notin 'Path', 'TEMP', 'TMP', 'USERNAME', 'PSModulePath', 'PROCESSOR_ARCHITECTURE') { Set-Item "env:$n" $v[$n] } } }
$env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
icacls "$env:ProgramData\OpenAI\Codex" "$env:ProgramData\OpenAI\Codex\requirements.toml" | Out-Host
$ErrorActionPreference = 'Continue'
& uv run --no-project "$Checkout\tests\onoff\try_onoff.py" $source 'C:\projects' 'codex,copilot'
exit $LASTEXITCODE
