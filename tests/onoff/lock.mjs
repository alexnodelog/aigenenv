// Lock: refuses work in an AIGenEnv project (a folder with .aigenenv/project.json at, above or right below it).
// Mode "copies" (protection on): refuses only a folder that has the project's files but none of this PC's settings.
import fs from 'node:fs'; import path from 'node:path';
const agent = process.argv[2], scope = process.argv[3] ?? 'all';
const isProject = d => fs.existsSync(path.join(d, '.aigenenv', 'project.json'));
let input = {}; try { input = JSON.parse(fs.readFileSync(0, 'utf8')) } catch {}
const start = path.resolve(input.cwd ?? process.cwd()); let dir = start, found = null;
for (;;) { if (isProject(dir)) { found = dir; break } const up = path.dirname(dir); if (up === dir) break; dir = up }
let refuse = !input.cwd || found !== null;
if (scope === 'copies') refuse = !input.cwd || (found !== null && !fs.existsSync(path.join(found, '.codex', 'config.toml')));
else if (!refuse) { try { refuse = fs.readdirSync(start, { withFileTypes: true }).some(e => e.isDirectory() && isProject(path.join(start, e.name))) } catch { refuse = true } }
const reason = scope === 'copies' ? 'Open the project folder, not its copy.' : 'AIGenEnv protection is off. Turn it on first.';
if (refuse) { if (agent === 'copilot') console.log(JSON.stringify({ permissionDecision: 'deny', permissionDecisionReason: reason }));
  else { console.error(reason); process.exit(2) } }
