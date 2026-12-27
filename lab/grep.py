import re, sys
from pathlib import Path
root = Path(sys.argv[1]); seen = 0
for f in sorted(root.rglob("*.js")):
    if f.stat().st_size < 2000: continue
    t = f.read_text(encoding="utf-8", errors="replace")
    for w in ("chat.agent.sandbox.allowUnsandboxedCommands", "sandbox.allowUnsandboxedCommands", "allowUnsandboxedCommands", "allowBypass", "COPILOT_HOME", "copilotHome"):
        last = -5000
        for n, m in enumerate(re.finditer(re.escape(w), t)):
            if m.start() - last < 700 or n > 14: continue
            last = m.start(); print(f"@@ {f.relative_to(root)} {w} {m.start()}\n{t[max(0, m.start()-450):m.start()+650]!r}")
