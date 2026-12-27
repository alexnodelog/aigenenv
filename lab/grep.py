import re, sys
from pathlib import Path
root = Path(sys.argv[1])
def show(f, w, before, after, most):
    t = (root / f).read_text(encoding="utf-8", errors="replace"); last = -9999; n = 0
    for m in re.finditer(w, t):
        if m.start() - last < after or n >= most: continue
        last = m.start(); n += 1; print(f"@@ {f} {w} {m.start()}\n{t[max(0, m.start()-before):m.start()+after]!r}")
A, S = "out/vs/platform/agentHost/node/agentHostMain.js", "out/vs/sessions/sessions.desktop.main.js"
show(S, r"function pqa\(", 1800, 2600, 1)
show(S, r"isNonDefaultProfile", 1200, 1500, 6)
for k in ("enabled", "allowUnsandboxedCommands", r"fileSystem\.userConfiguredPaths", r"fileSystem\.allowDevToolAccess", r"network\.allowNetwork", r"network\.allowedDomains"):
    show(S, r'"chat\.agent\.sandbox\.' + k + r'":\{', 10, 1500, 2)
show(A, r"function (dRe|EN)\(", 100, 1500, 3)
show(A, r"managedSettings|managed-settings", 300, 500, 8)
show(A, r"allowBypass", 900, 900, 5)
