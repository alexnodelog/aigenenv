const fs = require('fs'), path = require('path'), vscode = require('vscode');
exports.activate = async () => {
  const folder = vscode.workspace.workspaceFolders?.[0]?.uri.fsPath; if (!folder) return;
  const wait = (ms) => new Promise((done) => setTimeout(done, ms)), out = {};
  await wait(15000);
  out.setting = vscode.workspace.getConfiguration('chat').get('disableAIFeatures');
  out.trusted = vscode.workspace.isTrusted;
  out.extensions = Object.fromEntries(['GitHub.copilot-chat', 'anthropic.claude-code', 'openai.chatgpt'].map((id) => { const e = vscode.extensions.getExtension(id); return [id, e ? (e.isActive ? 'active' : 'there, not active') : 'absent']; }));
  const all = await vscode.commands.getCommands(true);
  out.commands = { chat: all.filter((c) => /^workbench\.action\.chat\./.test(c)).length, copilot: all.filter((c) => /^github\.copilot/.test(c)).length, claude: all.filter((c) => /^claude/.test(c)).length, codex: all.filter((c) => /^chatgpt/.test(c)).length };
  const open = async (name, command, ...args) => { let said; try { said = await Promise.race([vscode.commands.executeCommand(command, ...args).then(() => 'ran'), wait(8000).then(() => 'no answer in 8 s')]); } catch (e) { said = 'refused: ' + e.message; } out[name] = said; await wait(6000); fs.writeFileSync(path.join(folder, 'shot-' + name), ''); await wait(4000); };
  await open('chat', 'workbench.action.chat.open', { query: 'run ls', mode: 'agent' });
  await open('claude', 'claude-vscode.sidebar.open');
  await open('codex', 'chatgpt.openSidebar');
  fs.writeFileSync(path.join(folder, 'result.json'), JSON.stringify(out, null, 1));
};
