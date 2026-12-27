const fs = require('fs'), path = require('path'), vscode = require('vscode');
exports.activate = () => { const f = vscode.workspace.workspaceFolders?.[0]?.uri.fsPath; if (f) fs.writeFileSync(path.join(f, 'env.json'), JSON.stringify({ COPILOT_HOME: process.env.COPILOT_HOME, UV_CACHE_DIR: process.env.UV_CACHE_DIR, AIGENENV_WORKTREES: process.env.AIGENENV_WORKTREES })); };
