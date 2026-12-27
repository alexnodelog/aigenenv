"""What the VS Code extensions of OpenCode, Antigravity and Copilot say about themselves. An experiment."""
import io, json, re, urllib.request, zipfile
def ask(text, kind):
    body = {"filters": [{"criteria": [{"filterType": 8, "value": "Microsoft.VisualStudio.Code"}, {"filterType": kind, "value": text}], "pageSize": 15}], "flags": 914}
    q = urllib.request.Request("https://marketplace.visualstudio.com/_apis/public/gallery/extensionquery", json.dumps(body).encode(), {"Content-Type": "application/json", "Accept": "application/json;api-version=7.2-preview.1"})
    return json.load(urllib.request.urlopen(q))["results"][0]["extensions"]
for text in ("opencode", "antigravity"):
    for e in ask(text, 10):
        n = next((s["value"] for s in e.get("statistics", []) if s["statisticName"] == "install"), 0)
        v = e["versions"][0]; print(f"{text}: {e['publisher']['publisherName']}.{e['extensionName']} | {e['publisher']['displayName']} verified={e['publisher'].get('isDomainVerified')} | installs {int(n)} | {v['version']} {v['lastUpdated'][:10]} | {e.get('shortDescription','')[:110]}")
for name in ("sst-dev.opencode-v2", "sst-dev.opencode", "koltyakov.varro", "Google.antigravity", "google.antigravity-vscode"):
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
    for f in z.namelist():
        if f.endswith("README.md") or f.lower().endswith("readme.md"): print("README", z.read(f).decode("utf-8", "replace")[:2500])
        if f.endswith(".js") and "node_modules" not in f and len(z.read(f)) < 40_000_000:
            t = z.read(f).decode("utf-8", "replace")
            for m in list(re.finditer(r"spawn\(|\"serve\"|OPENCODE_[A-Z_]+|\.gemini|GEMINI_[A-Z_]*(?:HOME|DIR)|ANTIGRAVITY_[A-Z_]+|--standalone|service", t))[:400:8]: print("   js", f[-30:], t[max(0, m.start()-90):m.end()+130].replace("\n", " "))
