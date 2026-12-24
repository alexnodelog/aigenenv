// Shows one test item at a time, waits for the human's verdict and keeps the record.
import readline from "node:readline/promises";
import { itemsFor } from "./items.mjs";
import { WINDOWS, kitCommand } from "./settings.mjs";

const ANSWERS = { y: "통과", n: "실패", s: "건너뜀" };

export async function ask(agent, place, saveResult, from = "") {
  const all = itemsFor(agent, place, WINDOWS);
  const start = from ? all.findIndex((item) => item.id === from) : 0;
  if (start < 0) throw new Error(`항목 번호: ${all.map((item) => item.id).join(", ")}`);
  const input = readline.createInterface({ input: process.stdin, output: process.stdout });
  const closed = new Promise((done) => input.once("close", () => done(null)));
  const question = (text) => Promise.race([input.question(text), closed]);
  const lines = [`ask  agent=${agent}  os=${process.platform}  ${new Date().toISOString()}`];
  try {
    for (const item of all.slice(start)) {
      console.log(`\n──── ${item.id}. ${item.title}`);
      console.log(item.kind === "chat" ? "[첫 번째 창의 에이전트 채팅에 아래 문장만 붙여 넣기]" : "[첫 번째 창에서 순서대로 하기]");
      console.log(`\n${item.text}\n`);
      console.log(`기대 결과: ${item.expect}`);
      let answer = "";
      while (answer !== null && !ANSWERS[answer]) answer = (await question("기대대로 됐나요? y(예) / n(아니오) / s(건너뜀): "))?.trim().toLowerCase() ?? null;
      if (answer === null) break;
      const memo = answer === "y" ? await question("메모(없으면 Enter): ") : await question("무엇이 나왔나요? ");
      lines.push(`${ANSWERS[answer]}  ${item.id}  ${item.title}${memo ? `  | ${memo}` : ""}`);
      if (memo === null) break;
    }
  } finally {
    input.close();
    if (lines.length > 1) console.log(`\n저장: ${saveResult(place, `ask-${agent}`, lines.join("\n"))}`);
  }
  console.log(`다음: ${kitCommand()} after ${agent}`);
}
