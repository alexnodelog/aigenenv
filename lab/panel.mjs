// what the VS Code panel does: the same SDK, with the sandbox settings it was given
import { pathToFileURL } from 'node:url';
const [sdk, cli, cwd, address, sandbox] = process.argv.slice(2);
const { CopilotClient, RuntimeConnection } = await import(pathToFileURL(sdk));
const client = new CopilotClient({ mode: 'coding-agent', runtime: RuntimeConnection.forSpawnedStdio({ path: cli, env: process.env, workingDirectory: cwd }) });
try {
  await client.start();
  const box = JSON.parse(sandbox);
  const session = await client.createSession({
    clientName: 'vscode', ...(process.env.EXTRA ? JSON.parse(process.env.EXTRA) : {}), workingDirectory: cwd, model: 'test/claude-sonnet-4.5', enableConfigDiscovery: true,
    inference: { providers: [{ name: 'test', type: 'anthropic', baseUrl: address, apiKey: 'test' }], models: [{ id: 'claude-sonnet-4.5', provider: 'test' }] },
    permissions: { ...(box ? { sandbox: box } : {}), onRequest: (r) => { console.log('ASK', JSON.stringify(r).slice(0, 900)); return { kind: 'approve-once' }; } },
  });
  session.on((e) => { if (!/delta|usage|streaming/.test(e.type)) if (/hook|perm/.test(e.type)) console.log('EV', e.type, /hook|perm|tool/.test(e.type) ? JSON.stringify(e.data).slice(0, 420) : ''); });
  await session.sendAndWait({ prompt: 'go' }, 60000);
} catch (e) { console.log('FAILED', e.message?.slice(0, 600)); }
setTimeout(() => process.exit(0), 200);
