// Runs inside the fence. usage: node localhost-probe.mjs <port of a server outside the fence> [this PC's network address]
import { spawn } from "node:child_process";
import fs from "node:fs";
import http from "node:http";
import net from "node:net";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const PAGE = '<!doctype html><p id="a">wait</p><script>document.getElementById("a").textContent="SCRIPT "+(40+2)</script>';
const CLOSED_PORT = 9;

const get = (port) => new Promise((done) => {
  const request = http.get({ host: "127.0.0.1", port, timeout: 5000 }, (response) => {
    response.resume();
    response.on("end", () => done(`HTTP ${response.statusCode}`));
  });
  request.on("timeout", () => request.destroy(new Error("timeout")));
  request.on("error", (error) => done(error.code || error.message));
});

// Nothing listens on the port: a refusal means the connection got through, any other error means it did not.
const knock = (host) => new Promise((done) => {
  const socket = net.connect({ host, port: CLOSED_PORT, timeout: 5000 });
  const end = (word) => { socket.destroy(); done(word); };
  socket.on("connect", () => end("connected"));
  socket.on("timeout", () => end("timeout"));
  socket.on("error", (error) => end(error.code || error.message));
});

function openInBrowser(program, port, extra) {
  const profile = path.join(HERE, `browser-${Date.now()}`);
  const args = ["--headless=new", "--disable-gpu", "--no-first-run", `--user-data-dir=${profile}`, ...extra, "--dump-dom", `http://127.0.0.1:${port}/`];
  return new Promise((done) => {
    const child = spawn(program, args, { timeout: 45000, stdio: ["ignore", "pipe", "pipe"] });
    let out = "";
    let err = "";
    child.stdout.on("data", (data) => { out += data; });
    child.stderr.on("data", (data) => { err += data; });
    child.on("error", (error) => done(`열지 못함 (${error.code || error.message})`));
    child.on("close", (code, signal) => {
      try { fs.rmSync(profile, { recursive: true, force: true, maxRetries: 5 }); } catch { /* the next prepare removes it */ }
      if (out.includes("SCRIPT 42")) done("화면이 열림");
      else done(`열지 못함 (종료 ${signal || code}) ${err.trim().split("\n").slice(-2).join(" / ").slice(0, 300)}`);
    });
  });
}

const server = http.createServer((request, response) => {
  response.setHeader("Content-Type", "text/html");
  response.end(PAGE);
});
const opened = await new Promise((done) => {
  server.on("error", (error) => done(error.code));
  server.listen(0, "127.0.0.1", () => done(""));
});
const { port } = server.address() || {};
const own = opened || await get(port);
console.log(`${own === "HTTP 200" ? "PASS" : "FAIL"}  L1  울타리 안에서 띄운 서버에 접속(Node): ${own}`);
console.log(`INFO  L2  울타리 밖 프로그램의 localhost 주소에 접속: ${await get(Number(process.argv[2]))}`);

const lan = process.argv[3];
const answer = lan ? await knock(lan) : "주소가 없어 확인 못 함";
const reached = ["connected", "ECONNREFUSED"].includes(answer);
const verdict = reached ? "FAIL" : "PASS";
console.log(`${lan ? verdict : "INFO"}  L3  localhost가 아닌 주소는 막힘(이 PC의 네트워크 주소): ${answer}`);

const browsers = [
  path.join(process.env["ProgramFiles(x86)"] || "C:\\Program Files (x86)", "Microsoft", "Edge", "Application", "msedge.exe"),
  path.join(process.env.ProgramFiles || "C:\\Program Files", "Microsoft", "Edge", "Application", "msedge.exe"),
];
const browser = browsers.find((file) => fs.existsSync(file));
if (opened || !browser) console.log("INFO  L4  화면 없는 브라우저(Edge): 시험 못 함");
else {
  console.log(`INFO  L4a 화면 없는 브라우저(Edge): ${await openInBrowser(browser, port, [])}`);
  console.log(`INFO  L4b 같은 시험, 브라우저 자체 샌드박스 끔: ${await openInBrowser(browser, port, ["--no-sandbox"])}`);
}
server.closeAllConnections();
server.close();
