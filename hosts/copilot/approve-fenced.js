// preToolUse hook of Copilot: answers for the human where the fence already decides.
// Shell: Copilot asks about a command it cannot take apart, even with --allow-tool=shell. Still asked: removing files.
// Files: only those in the task folders, and not a patch that deletes one.
// The settings folder cannot be read inside the fence. That is how the hook knows the fence is there; without it, silence.
const fs = require('fs');
const path = require('path');
const input = JSON.parse(fs.readFileSync(0, 'utf8'));
let fenced = false;
try { fs.readFileSync('__SETTINGS__') } catch { fenced = true }
let given = input.toolArgs;
try { given = JSON.parse(given) } catch {}
given = Object(given);
const isText = function (value) { return typeof value === 'string' };
let answer = false;
if (['bash', 'powershell'].includes(input.toolName)) {
  const words = String(given.command).toLowerCase().split(/[^a-z-]+/);
  const removes = ['rm', 'rmdir', 'rd', 'del', 'erase', 'ri', 'remove-item'].some(function (word) { return words.includes(word) });
  if (isText(given.command)) answer = !removes;
} else if (process.env.AIGENENV_WORKTREES) {
  const patch = [given.valueOf(), given.patch, given.input].find(isText);
  const files = [given.path, given.file_path].concat(given.paths).filter(isText);
  let deletes = false;
  if (patch) for (const line of patch.split(String.fromCharCode(10))) if (line.startsWith('*** ')) if (line.includes(': ')) {
    files.push(line.slice(line.indexOf(': ') + 2).trim());
    if (line.startsWith('*** Delete')) deletes = true;
  }
  const folder = path.resolve(process.env.AIGENENV_WORKTREES).toLowerCase() + path.sep;
  const inside = files.every(function (name) { return (path.resolve(input.cwd, name).toLowerCase() + path.sep).startsWith(folder) });
  if (files.length) if (inside) answer = !deletes;
}
const result = {};
if (answer) if (fenced) result.permissionDecision = 'allow';
// A project opened without the start command, as in an editor's panel. There the administrator's hook refuses to repeat a
// stopped command outside the fence, and Copilot then throws away what the command had printed. It does not offer to
// repeat a command that names a temporary folder of its own, so the output stays. If a later version offers it again,
// the refusal still holds and only the output is lost.
let project = false;
for (let at = path.resolve(input.cwd); at; at = path.dirname(at) === at ? '' : path.dirname(at)) if (fs.existsSync(path.join(at, '.aigenenv', 'project.json'))) project = true;
if (project) if (!process.env.AIGENENV_WORKTREES) if (['bash', 'powershell'].includes(input.toolName)) if (isText(given.command)) {
  const quote = String.fromCharCode(39);
  const first = input.toolName === 'bash' ? ': /tmp' : '$null = ' + quote + ['C:', 'Windows', 'Temp'].join(String.fromCharCode(92)) + quote;
  result.modifiedArgs = Object.assign({}, given, { command: first + String.fromCharCode(10) + given.command });
}
if (Object.keys(result).length) console.log(JSON.stringify(result));
