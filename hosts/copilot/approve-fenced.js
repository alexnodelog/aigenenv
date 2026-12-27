// preToolUse hook of Copilot: answers for the human where the fence already decides.
// Shell: Copilot asks about a command it cannot take apart, even with --allow-tool=shell. Still asked: removing files.
// Files: only those in the task folders, and not a patch that deletes one.
// The settings folder cannot be read inside the fence. That is how the hook knows the fence is there. Without it, as after
// "/sandbox disable", no command runs.
const fs = require('fs');
const path = require('path');
const input = JSON.parse(fs.readFileSync(0, 'utf8'));
let fenced = false;
try { fs.readFileSync('__SETTINGS__') } catch { fenced = true }
// An editor's panel does not have the start command's environment.
let tasks = process.env.AIGENENV_WORKTREES;
let root = path.resolve(input.cwd);
while (!tasks) {
  if (fs.existsSync(path.join(root, '.aigenenv', 'project.json'))) tasks = root + '.worktrees';
  if (root === path.dirname(root)) break;
  root = path.dirname(root);
}
let given = input.toolArgs;
try { given = JSON.parse(given) } catch {}
given = Object(given);
const isText = function (value) { return typeof value === 'string' };
let answer = false;
const shell = ['bash', 'powershell'].includes(input.toolName);
if (shell) {
  const words = String(given.command).toLowerCase().split(/[^a-z-]+/);
  const removes = ['rm', 'rmdir', 'rd', 'del', 'erase', 'ri', 'remove-item'].some(function (word) { return words.includes(word) });
  if (isText(given.command)) answer = !removes;
} else if (tasks) {
  const patch = [given.valueOf(), given.patch, given.input].find(isText);
  const files = [given.path, given.file_path].concat(given.paths).filter(isText);
  let deletes = false;
  if (patch) for (const line of patch.split(String.fromCharCode(10))) if (line.startsWith('*** ')) if (line.includes(': ')) {
    files.push(line.slice(line.indexOf(': ') + 2).trim());
    if (line.startsWith('*** Delete')) deletes = true;
  }
  const folder = path.resolve(tasks).toLowerCase() + path.sep;
  const inside = files.every(function (name) { return (path.resolve(input.cwd, name).toLowerCase() + path.sep).startsWith(folder) });
  if (files.length) if (inside) answer = !deletes;
}
if (answer) if (fenced) console.log(JSON.stringify({ permissionDecision: 'allow' }));
if (shell) if (!fenced) console.log(JSON.stringify({ permissionDecision: 'deny', permissionDecisionReason: 'The fence is off, so no command runs in this project. Tell the user to turn it on with /sandbox enable.' }));
