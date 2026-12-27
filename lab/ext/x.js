const fs = require('fs'), path = require('path'), vscode = require('vscode');
exports.activate = async () => {
  const folder = vscode.workspace.workspaceFolders?.[0]?.uri.fsPath; if (!folder || !process.env.LAB_OUT) return;
  const place = process.env.LAB_OUT, wait = (ms) => new Promise((done) => setTimeout(done, ms)), out = {};
  await wait(12000);
  out.env = Object.fromEntries(['AIGENENV_WORKTREES', 'COPILOT_HOME', 'UV_CACHE_DIR'].map((n) => [n, process.env[n] || null]));
  out.ai = vscode.workspace.getConfiguration('chat').get('disableAIFeatures');
  const all = await vscode.commands.getCommands(true); out.chat = all.filter((c) => /^workbench\.action\.chat\./.test(c)).length;
  out.settings = Object.fromEntries(['chat.disableAIFeatures', 'chat.editor.localAgent.enabled', 'chat.agent.sandbox.enabled', 'chat.agent.sandbox.fileSystem.userConfiguredPaths', 'chat.agent.sandbox.network.allowedDomains', 'antigravity.serverArgs', 'chat.agentHost.claudeAgent.enabled', 'chat.agentHost.codexAgent.enabled'].map((n) => [n, vscode.workspace.getConfiguration().get(n)]));
  const open = async (name, command, ...args) => { let said; try { said = await Promise.race([vscode.commands.executeCommand(command, ...args).then(() => 'ran'), wait(8000).then(() => 'no answer in 8 s')]); } catch (e) { said = 'refused: ' + e.message; } out[name] = said; await wait(9000); fs.writeFileSync(path.join(place, 'shot-' + name), ''); await wait(3000); };
  for (const [name, command, arg] of JSON.parse(process.env.LAB_STEPS)) await open(name, command, ...(arg ? [arg] : []));
  fs.writeFileSync(path.join(place, 'result.json'), JSON.stringify(out, null, 1));
};
