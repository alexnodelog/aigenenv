param([string]$Checkout, [string]$Agent, [string]$Script)
$ErrorActionPreference = 'Stop'; [Console]::OutputEncoding = New-Object Text.UTF8Encoding($false)
if ($env:PROCESSOR_ARCHITECTURE -eq 'ARM64') { $env:PROCESSOR_ARCHITECTURE = 'AMD64' }
$source = 'C:\projects\AIGenEnv'; New-Item -ItemType Directory -Force C:\projects | Out-Null; git clone --quiet $Checkout $source
& ([scriptblock]::Create([IO.File]::ReadAllText("$source\install\windows.ps1"))) -Source $source -Scope everywhere -Agents ($Agent -split ",") -Tools @() -Folder 'C:\projects' -Yes -AllowAdministrator | Out-Host
foreach ($scope in 'Machine', 'User') { $v = [Environment]::GetEnvironmentVariables($scope); foreach ($n in $v.Keys) { if ($n -notin 'Path', 'TEMP', 'TMP', 'USERNAME', 'PSModulePath', 'PROCESSOR_ARCHITECTURE') { Set-Item "env:$n" $v[$n] } } }
$env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
$ErrorActionPreference = 'Continue'; $env:PYTHONUTF8 = '1'
& uv run --no-project "$Checkout\lab\$Script" $source 'C:\projects'
exit $LASTEXITCODE
