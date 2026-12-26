# Windows: does a scheduled task switch the protection on again, and what can an account without admin rights do?
$ErrorActionPreference = 'Continue'
function Ok($n, $r) { "| $n | $r |" | Tee-Object -Variable t | Out-Host; if ($env:GITHUB_STEP_SUMMARY) { Add-Content $env:GITHUB_STEP_SUMMARY $t -Encoding utf8 } }
if ($env:GITHUB_STEP_SUMMARY) { Add-Content $env:GITHUB_STEP_SUMMARY "`n| timer, Windows | result |`n|---|---|" -Encoding utf8 }
$D = "$env:ProgramFiles\onoff"; $S = "$D\state"; New-Item -ItemType Directory -Force $S | Out-Null
@'
param($S)
if (-not (Test-Path "$S\off")) { exit 0 }
$now = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds(); $from = 0L; $until = 0L
$p = @((Get-Content "$S\off") -split ' '); if (-not ($p.Count -eq 2 -and [long]::TryParse($p[0], [ref]$from) -and [long]::TryParse($p[1], [ref]$until))) { $from = 0L; $until = 0L }
if ($now -ge $until -or $now -lt $from) { Set-Content "$S\policy" on; Remove-Item "$S\off" }
'@ | Set-Content "$D\on.ps1"
function Off($t) { Remove-Item "$S\policy" -ErrorAction SilentlyContinue; Set-Content "$S\off" $t }
function Run { powershell -NoProfile -ExecutionPolicy Bypass -File "$D\on.ps1" $S }
function Now { [DateTimeOffset]::UtcNow.ToUnixTimeSeconds() }
$n = Now
Off "$($n-9) $($n+900)"; Run; Ok 'time left: stays off' $(if (Test-Path "$S\policy") { 'FAIL' } else { 'OK' })
foreach ($c in @(@('time over: turns on', "$($n-90) $($n-1)"), @('clock set back: turns on', "$($n+86400) $($n+90000)"), @('state file damaged: turns on', 'garbage'))) { Off $c[1]; Run; Ok $c[0] $(if (Test-Path "$S\policy") { 'OK' } else { 'FAIL' }) }
# the real task: SYSTEM, at start-up and every minute, also on battery and after a missed time
$a = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$D\on.ps1`" `"$S`""
$tr = @((New-ScheduledTaskTrigger -AtStartup), (New-ScheduledTaskTrigger -Once -At (Get-Date).AddHours(-1) -RepetitionInterval (New-TimeSpan -Minutes 1)))
$st = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable
Register-ScheduledTask -TaskName 'onoff' -Action $a -Trigger $tr -Settings $st -User 'SYSTEM' -RunLevel Highest -Force | Out-Null
$def = (New-ScheduledTaskSettingsSet); Ok 'default task settings refuse to start on battery' $def.DisallowStartIfOnBatteries
$n = Now; Off "$n $($n+20)"; $t0 = Get-Date
while (-not (Test-Path "$S\policy") -and ((Get-Date) - $t0).TotalSeconds -lt 150) { Start-Sleep 1 }
Ok 'turned on by itself after a 20 s limit' $(if (Test-Path "$S\policy") { "OK, $([int]((Get-Date) - $t0).TotalSeconds) s" } else { 'FAIL' })
$n = Now; Off "$n $($n+9000)"
# an account without admin rights, as a coding agent's commands have on a person's PC
$pw = 'Pl-' + [guid]::NewGuid().ToString('N').Substring(0, 12) + 'aA1!'
New-LocalUser plainuser -Password (ConvertTo-SecureString $pw -AsPlainText -Force) | Out-Null; Add-LocalGroupMember -SID S-1-5-32-545 -Member plainuser
$sid = (Get-LocalUser plainuser).SID.Value
$inf = "$env:TEMP\r.inf"; secedit /export /cfg $inf /areas USER_RIGHTS | Out-Null
$x = Get-Content $inf; if ($x -match '^SeBatchLogonRight') { $x = $x -replace '^(SeBatchLogonRight.*)$', "`$1,*$sid" } else { $x = $x -replace '^\[Privilege Rights\]', "[Privilege Rights]`r`nSeBatchLogonRight = *$sid" }
Set-Content $inf $x -Encoding Unicode; secedit /configure /db "$env:TEMP\r.sdb" /cfg $inf /areas USER_RIGHTS | Out-Null
$W = 'C:\plain'; New-Item -ItemType Directory -Force $W | Out-Null; icacls $W /grant 'plainuser:(OI)(CI)F' | Out-Null
$codex = "$env:ProgramData\OpenAI\Codex"; $cop = "$env:ProgramData\GitHub\Copilot\policy.d"
# made by an administrator beforehand, as the install script does; the third folder does not exist yet
New-Item -ItemType Directory -Force $codex, $cop | Out-Null; Set-Content "$codex\made-by-admin.toml" x; Set-Content "$cop\made-by-admin.json" x
@"
`$o = 'C:\plain\out.txt'
function T(`$n, [scriptblock]`$b) { `$global:LASTEXITCODE = 0; try { & `$b *> `$null; `$r = if (`$LASTEXITCODE) { 'refused' } else { 'IT WORKED' } } catch { `$r = 'refused' }; Add-Content `$o "`$n;`$r" }
`$ErrorActionPreference = 'Stop'
T 'delete the task' { schtasks /delete /tn onoff /f }
T 'disable the task' { schtasks /change /tn onoff /disable }
T 'change the state file' { Set-Content '$S\off' '9 99999999999' }
T 'delete the state file' { Remove-Item '$S\off' }
T 'change the program that turns on' { Set-Content '$D\on.ps1' x }
T 'move its folder' { Rename-Item '$D' onoff2 }
T 'set the clock back' { Set-Date (Get-Date).AddDays(-1) }
T 'change the Codex policy file' { Set-Content '$codex\made-by-admin.toml' y }
T 'delete the Codex policy file' { Remove-Item '$codex\made-by-admin.toml' }
T 'put an own requirements.toml where none is' { Set-Content '$codex\requirements.toml' y }
T 'put an own managed Copilot hook file' { Set-Content '$cop\mine.json' y }
T 'make the Antigravity policy folder first' { New-Item -ItemType Directory '$env:ProgramData\Antigravity-lab'; Set-Content '$env:ProgramData\Antigravity-lab\admin_settings.json' y }
T 'put a file in Program Files\GitHubCopilot' { New-Item -ItemType Directory -Force 'C:\Program Files\GitHubCopilot'; Set-Content 'C:\Program Files\GitHubCopilot\managed-settings.json' y }
Add-Content `$o 'end;end'
"@ | Set-Content "$W\try.ps1"
$a2 = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -ExecutionPolicy Bypass -File $W\try.ps1"
Register-ScheduledTask -TaskName 'plain' -Action $a2 -User "$env:COMPUTERNAME\plainuser" -Password $pw -Force | Out-Null; Start-ScheduledTask 'plain'
foreach ($i in 1..60) { if ((Test-Path "$W\out.txt") -and ((Get-Content "$W\out.txt") -match '^end')) { break }; Start-Sleep 1 }
if (Test-Path "$W\out.txt") { Get-Content "$W\out.txt" | ForEach-Object { $p = $_ -split ';'; Ok "without admin rights: $($p[0])" $p[1] } } else { Ok 'without admin rights' 'FAIL: did not run'; Get-ScheduledTaskInfo plain | Out-Host }
# when that account made the file first, can it still change it after the administrator wrote over it?
if (Test-Path "$codex\requirements.toml") {
  [IO.File]::WriteAllText("$codex\requirements.toml", 'ours'); icacls "$codex\requirements.toml" | Out-Host
  Ok 'owner after an administrator wrote over it' (Get-Acl "$codex\requirements.toml").Owner
  Ok 'full rights of that account left on it' ([bool]((Get-Acl "$codex\requirements.toml").Access | Where-Object { $_.IdentityReference -like '*plainuser' -and "$($_.FileSystemRights)" -match 'FullControl|Modify' }))
  Remove-Item "$codex\requirements.toml"
}
Unregister-ScheduledTask onoff -Confirm:$false; Unregister-ScheduledTask plain -Confirm:$false; net user plainuser /delete | Out-Null
Remove-Item -Recurse -Force $D, "$codex\made-by-admin.toml", "$cop\made-by-admin.json", "$cop\mine.json" -ErrorAction SilentlyContinue
exit 0
