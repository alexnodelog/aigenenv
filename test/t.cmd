@echo off
rem AIGenEnv test kit. Usage in PowerShell:  C:\aigenenv-test\t <step> [arguments]
setlocal
rem Windows PowerShell must not see the module folders of PowerShell 7.
set "PSModulePath="
if "%~1"=="" (
  echo Usage: %~dp0t check ^| install ^| prepare ^| baseline ^| start ^| ask ^| after ^| shell ^| scenario ^| collect ^| clean ^| uninstall
  exit /b 1
)
for %%v in (check install install-powershell open-localhost close-localhost codex-policy antigravity-policy uninstall) do if /i "%~1"=="%%v" goto setup
where node >nul 2>nul
if errorlevel 1 (
  echo Node.js was not found. Run "%~dp0t install" in an administrator window, then open a new window.
  exit /b 1
)
node "%~dp0kit\main.mjs" %*
exit /b %errorlevel%
:setup
rem The execution policy blocks script files, so the script's text is run instead.
powershell -NoProfile -Command "& ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 -LiteralPath '%~dp0kit\windows\setup.ps1'))) -Step '%~1' -Root '%~dp0'"
exit /b %errorlevel%
