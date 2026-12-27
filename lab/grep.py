import re, sys
from pathlib import Path
root = Path(sys.argv[1])
def show(f, w, before, after, most):
    t = (root / f).read_text(encoding="utf-8", errors="replace"); last = -9999; n = 0
    for m in re.finditer(w, t):
        if m.start() - last < after or n >= most: continue
        last = m.start(); n += 1; print(f"@@ {f} {w} {m.start()}\n{t[max(0, m.start()-before):m.start()+after]!r}")
A, S = "out/vs/platform/agentHost/node/agentHostMain.js", "out/vs/sessions/sessions.desktop.main.js"
show(A, r"enableHostHooks|enableRepositoryHooks", 700, 700, 6)
show(A, r"enableConfigDiscovery", 500, 500, 6)
show(A, r"requestSandboxBypass", 400, 600, 6)
show(A, r"policy\.d|policyHooks|onPreToolUse|preToolUse", 300, 500, 8)
