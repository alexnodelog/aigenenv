@rem Codex on Windows starts a hook only by a path that has no space and needs no quotes.
@"{node}" "{hook}" %1
@if errorlevel 1 exit /b 2
