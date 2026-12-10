import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

// O widget precisa de DOM (fica para o navegador); aqui só a forma do mount: ele DESENHA na hora e devolve o desmontar.
const src = readFileSync("src/esteira/Widget.tsx", "utf8");
assert.ok(/export function mount\(el: HTMLElement, opts: \{ api: \(path: string\) => Promise<any> \}\): \(\) => void \{/.test(src), "mount é uma function com essa linha");
assert.ok(!/=>\s*\(\)\s*=>\s*\{/.test(src), "mount não pode devolver uma função que monta (=> () => {)");
const corpo = src.split("export function mount")[1];
assert.ok(corpo.includes("createRoot(el)") && corpo.includes("root.render(") && corpo.includes("return () => root.unmount();"), "monta na hora e devolve o desmontar");
console.log("ok widget");
