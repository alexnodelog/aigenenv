"""What the VS Code extensions of OpenCode, Antigravity and Copilot say about themselves. An experiment."""
import io, json, re, urllib.request, zipfile
def ask(text, kind):
    body = {"filters": [{"criteria": [{"filterType": 8, "value": "Microsoft.VisualStudio.Code"}, {"filterType": kind, "value": text}], "pageSize": 15}], "flags": 914}
    q = urllib.request.Request("https://marketplace.visualstudio.com/_apis/public/gallery/extensionquery", json.dumps(body).encode(), {"Content-Type": "application/json", "Accept": "application/json;api-version=7.2-preview.1"})
    return json.load(urllib.request.urlopen(q))["results"][0]["extensions"]
import sys
for name in ("sst-dev.opencode-v2", "Google.google-antigravity", "GitHub.copilot-chat"):
    found = ask(name, 7)
    if not found: print("##### none", name); continue
    v = found[0]["versions"][0]; plat = v.get("targetPlatform")
    url = next(f["source"] for f in v["files"] if f["assetType"] == "Microsoft.VisualStudio.Services.VSIXPackage")
    data = urllib.request.urlopen(url).read()
    try: z = zipfile.ZipFile(io.BytesIO(data))
    except Exception:
        import gzip; z = zipfile.ZipFile(io.BytesIO(gzip.decompress(data)))
    p = json.loads(z.read("extension/package.json"))
    print("#####", name, p["version"], plat, p.get("license"), p.get("repository"))
    c = p.get("contributes", {})
    print("views", json.dumps(c.get("views"))[:500]); print("commands", [x["command"] for x in c.get("commands", [])][:40])
    conf = c.get("configuration"); conf = conf if isinstance(conf, list) else [conf or {}]
    for part in conf:
        for k, x in part.get("properties", {}).items(): print("  setting", k, x.get("type"), x.get("scope"), json.dumps(x.get("default"), ensure_ascii=False)[:80], (x.get("description") or x.get("markdownDescription") or "")[:200].replace("\n", " "))
    names = z.namelist(); print("files", len(names), sorted(((z.getinfo(f).file_size, f) for f in names), reverse=True)[:12])
    for f in names:
        if z.getinfo(f).file_size > 150_000_000 or f.endswith((".png", ".svg", ".map", ".md")): continue
        t = z.read(f).decode("latin-1"); words = set(re.findall(r"\b(?:ANTIGRAVITY|AGY|GEMINI|OPENCODE|JETSKI|CASCADE|COPILOT)_[A-Z_0-9]{3,60}\b", t))
        if words: print("env", f[-50:], sorted(words)[:120])
        if f.endswith("extension.js") or f.endswith("main.js"):
            seen = set()
            for m in re.finditer(r"spawn\(|execFile\(|\.gemini|homedir\(\)|userSettings|--?gemini_dir|app_data_dir|\"serve\"", t):
                piece = t[max(0, m.start()-140):m.end()+200].replace("\n", " ")
                if piece[:60] not in seen and len(seen) < 45: seen.add(piece[:60]); print("   js", m.group(), "|", piece)
