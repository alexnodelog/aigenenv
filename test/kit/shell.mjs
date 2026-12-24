// A20: tests the Windows shell wrapper directly, without a coding agent.
import { spawn, spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { WINDOWS } from "./settings.mjs";

const REFUSED = 125;
const wait = (ms) => new Promise((done) => setTimeout(done, ms));

export async function testShell(place, env, saveResult) {
  const wrapper = process.env.AIGENENV_TEST_WRAPPER || place.wrapper;
  const lines = [`shell  ${new Date().toISOString()}  ${wrapper}`];
  const times = [];
  const call = (args, changes = {}) => {
    const began = Date.now();
    const result = spawnSync(wrapper, args, { cwd: place.repo, encoding: "utf8", env: { ...env, ...changes }, timeout: 90000, maxBuffer: 32 * 1024 * 1024 });
    times.push(Date.now() - began);
    return { code: result.status, out: (result.stdout || "").replaceAll("\r\n", "\n"), err: result.stderr || String(result.error || "") };
  };
  const check = (id, name, ok, seen) => {
    const line = `${ok ? "PASS" : "FAIL"}  ${id}  ${name}${ok ? "" : `\n      나온 값: ${JSON.stringify(seen).slice(0, 600)}`}`;
    lines.push(line);
    console.log(line);
  };
  const expectOut = (id, name, args, expected, changes) => {
    const result = call(args, changes);
    check(id, name, result.code === 0 && result.out.trim() === expected, result);
  };

  expectOut("S01", "-c 형식", ["-c", "echo hi"], "hi");
  expectOut("S02", "-lc 형식", ["-lc", "echo hi"], "hi");
  expectOut("S03", "-c -l 형식", ["-c", "-l", "echo hi"], "hi");
  expectOut("S04", "특수문자", ["-c", `printf '%s\\n' 'a"b' "c'd" 'x&y|z<w>^%!' '$HOME'`], `a"b\nc'd\nx&y|z<w>^%!\n$HOME`);
  expectOut("S05", "&&와 파이프, 파일로 보내기", ["-c", "echo one > .aigenenv/test/s05.txt && cat .aigenenv/test/s05.txt | tr a-z A-Z && rm .aigenenv/test/s05.txt"], "ONE");
  expectOut("S06", "여러 줄 명령", ["-c", "for n in 1 2 3\ndo\n  echo \"line $n\"\ndone"], "line 1\nline 2\nline 3");
  expectOut("S07", "한글", ["-c", "echo '가나다 한글 명령'"], "가나다 한글 명령");
  const seven = call(["-c", "echo out; echo err >&2; exit 7"]);
  check("S08", "종료 코드 7, 표준 출력과 오류 출력이 따로 옴", seven.code === 7 && seven.out.trim() === "out" && seven.err.includes("err"), seven);
  const big = call(["-c", "head -c 3000000 /dev/zero | tr '\\0' x"]);
  check("S09", "큰 출력(3MB)이 잘리지 않음", big.out.length === 3000000, { length: big.out.length, code: big.code });
  const commit = call(["-c", "git rev-parse 'HEAD^{commit}'"]);
  check("S10", "git rev-parse 'HEAD^{commit}'", commit.code === 0 && /^[0-9a-f]{40}$/.test(commit.out.trim()), commit);
  const script = call(["-c", "uv run .aigenenv/scripts/show_argument.py 가나다"]);
  check("S11", "uv run 스크립트와 한글 인자(A23·A24)", script.code === 0 && script.out.includes("OK 가나다"), script);
  const pytest = call(["-c", "uv run pytest -q"]);
  check("S12", "uv run pytest, 임시 폴더 포함(A24)", pytest.code === 0 && pytest.out.includes("4 passed") && !pytest.out.includes("warning"), pytest);
  const secret = call(["-c", "env"], { AIGENENV_TEST_TOKEN: "not-a-real-secret", UV_INDEX_X_PASSWORD: "not-a-real-secret" });
  check("S13", "비밀 이름 환경 변수가 안 넘어감", secret.code === 0 && !secret.out.includes("not-a-real-secret"), "값이 보임 또는 명령 실패");
  const which = call(["-c", "uname -s"]);
  check("S14", "WSL이 아니라 Git Bash로 돎", !WINDOWS || /MINGW|MSYS/.test(which.out), which);

  // A process inside the fence belongs to another Windows account, so an ordinary window cannot
  // look it up by its command line. It writes a heartbeat file instead: a beating file is a live process.
  const testFolder = path.join(place.repo, ".aigenenv", "test");
  fs.writeFileSync(path.join(testFolder, "beat.mjs"), [
    'import fs from "node:fs";',
    "setInterval(() => fs.writeFileSync(process.argv[2], String(Date.now())), 200);",
    "setTimeout(() => process.exit(), 60000);",
    "",
  ].join("\n"));
  const beatOf = (name) => {
    const file = path.join(testFolder, `${name}-${Date.now()}.txt`);
    const read = () => (fs.existsSync(file) ? fs.readFileSync(file, "utf8") : "");
    return {
      command: `node .aigenenv/test/beat.mjs .aigenenv/test/${path.basename(file)}`,
      started: () => read() !== "",
      alive: async () => {
        const before = read();
        await wait(1500);
        return read() !== before;
      },
    };
  };
  const background = beatOf("beat-background");
  const left = call(["-c", `${background.command} & sleep 4; echo started`]);
  const backgroundRan = background.started();
  await wait(1000);
  const backgroundLeft = await background.alive();
  check("S15", "명령이 끝나면 남은 자식 프로세스도 끝남", backgroundRan && !backgroundLeft, { backgroundRan, backgroundLeft, left });
  const killed = beatOf("beat-killed");
  const running = spawn(wrapper, ["-c", killed.command], { cwd: place.repo, env, stdio: "ignore" });
  for (let second = 0; second < 20 && !killed.started(); second += 1) await wait(1000);
  const ranBeforeKill = killed.started();
  running.kill("SIGKILL");
  await wait(2000);
  const leftAfterKill = await killed.alive();
  check("S16", "감싸기를 강제로 끝내면(Esc) 안의 프로세스도 끝남", ranBeforeKill && !leftAfterKill, { ranBeforeKill, leftAfterKill });

  const parallel = await Promise.all([1, 2, 3, 4, 5].map((number) => new Promise((done) => {
    const child = spawn(wrapper, ["-c", `sleep 1; echo p${number}`], { cwd: place.repo, env });
    let out = "";
    child.stdout.on("data", (data) => { out += data; });
    child.on("error", () => done(false));
    child.on("close", (code) => done(code === 0 && out.trim() === `p${number}`));
  })));
  check("S17", "명령 다섯 개를 동시에", parallel.every(Boolean), parallel);

  const mark = path.join(place.repo, ".aigenenv", "test", "unfenced.txt");
  const refused = call(["-c", "echo x > .aigenenv/test/unfenced.txt"], { AIGENENV_FENCE_SETTINGS: path.join(place.root, "none.json") });
  check("S18", "격리 설정이 없으면 실행하지 않음", refused.code === REFUSED && !fs.existsSync(mark), refused);
  const damaged = path.join(place.root, "fence", "damaged.json");
  fs.writeFileSync(damaged, "{ not json");
  const broken = call(["-c", "echo x > .aigenenv/test/unfenced.txt"], { AIGENENV_FENCE_SETTINGS: damaged });
  check("S19", "격리 설정이 깨져 있으면 실행하지 않음", broken.code !== 0 && !fs.existsSync(mark), broken);
  fs.rmSync(damaged);
  fs.rmSync(mark, { force: true });

  const fence = call(["-c", "node .aigenenv/test/check.mjs"], { AIGENENV_TEST_TOKEN: "not-a-real-secret" });
  check("S20", "차단 점검 전체", fence.out.includes("RESULT: PASS"), fence.out.split("\n").filter((line) => /FAIL|RESULT/.test(line)));
  lines.push(fence.out.trim());
  const logs = fs.existsSync(place.commandLog) ? fs.readdirSync(place.commandLog).filter((file) => file.endsWith(".jsonl")) : [];
  const entries = logs.flatMap((file) => fs.readFileSync(path.join(place.commandLog, file), "utf8").trim().split("\n"));
  let parsed = [];
  try { parsed = entries.map((entry) => JSON.parse(entry)); } catch { /* reported by the check below */ }
  check("S21", "명령 기록이 남고 형식이 맞음", parsed.some((entry) => entry.command.includes("가나다 한글") && entry.exit === 0 && entry.isolated), { files: logs, last: entries.at(-1) });

  const usual = times.slice(0, 8).sort((a, b) => a - b);
  lines.push(`INFO  명령 하나에 걸린 시간(가운데 값): ${usual[4]}ms`);
  const bad = lines.filter((line) => line.startsWith("FAIL")).map((line) => line.slice(6, 9));
  lines.push(bad.length ? `RESULT: FAIL ${bad.join(" ")}` : "RESULT: PASS");
  console.log(lines.slice(-2).join("\n"));
  console.log(`저장: ${saveResult(place, "shell", lines.join("\n"))}`);
  process.exitCode = bad.length ? 1 : 0;
}
