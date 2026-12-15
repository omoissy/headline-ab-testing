// Line protocol for property tests: each stdin line is {"fn": name, "args": [...]},
// each stdout line is the JSON result of calling docs/js/stats.js's export on those args.
import * as S from "../docs/js/stats.js";
import { createInterface } from "node:readline";

for await (const line of createInterface({ input: process.stdin })) {
  const { fn, args } = JSON.parse(line);
  console.log(JSON.stringify(S[fn](...args)));
}
