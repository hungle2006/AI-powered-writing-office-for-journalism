// Offline scoring only. Never calls a model or sends any data.
import {readFile} from "node:fs/promises";
const cases=JSON.parse(await readFile(new URL("./benchmark-vi.json",import.meta.url),"utf8"));
if(!process.argv[2]){console.log(JSON.stringify({cases:cases.length,presets:[...new Set(cases.map(x=>x.expected))]}));process.exit(0)}
const results=JSON.parse(await readFile(process.argv[2],"utf8"));
if(!Array.isArray(results)||results.length!==cases.length||new Set(results.map(x=>x.id)).size!==cases.length)throw Error("Predictions must cover each case once");
const by=new Map(results.map(x=>[x.id,x]));
let correct=0,answered=0,review=0;
for(const c of cases){const p=by.get(c.id);if(!p)throw Error("Missing case "+c.id);if(p.status==="review"){review++;continue}if(p.status!=="ready"||!cases.some(x=>x.expected===p.preset))throw Error("Invalid result");answered++;if(p.preset===c.expected)correct++}
console.log(JSON.stringify({cases:cases.length,correct,answered,review,accuracy:correct/cases.length,selectiveAccuracy:answered?correct/answered:null,coverage:answered/cases.length},null,2));
