// Screenshot tool for the design concepts (no network: every non-file:// request is blocked and reported).
// Usage: node design/concepts/_tools/shoot.mjs <concept-dir> [page.html ...]
//   e.g. node design/concepts/_tools/shoot.mjs design/concepts/01-almanac
// Writes design/concepts/img/<concept>/<page>-<light|dark>-<360|1280>-<fold|full>.png
// and prints, per shot: page height, horizontal overflow (scrollWidth > width), blocked requests.
import { spawn } from "node:child_process";
import { mkdirSync, readdirSync, existsSync, mkdtempSync } from "node:fs";
import { writeFile } from "node:fs/promises";
import { join, resolve, basename } from "node:path";
import { tmpdir } from "node:os";
import { pathToFileURL } from "node:url";

const EDGE = [
  "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
  "C:/Program Files/Microsoft/Edge/Application/msedge.exe",
  "C:/Program Files/Google/Chrome/Application/chrome.exe",
].find(existsSync);
if (!EDGE) throw new Error("No Edge/Chrome found");

const dir = resolve(process.argv[2]);
const concept = basename(dir);
const pages = process.argv.length > 3 ? process.argv.slice(3)
  : readdirSync(dir).filter((f) => f.endsWith(".html"));
const outDir = resolve(dir, "..", "img", concept);
mkdirSync(outDir, { recursive: true });

const port = 9300 + Math.floor(Math.random() * 600);
const profile = mkdtempSync(join(tmpdir(), "adrb-shoot-"));
const browser = spawn(EDGE, [
  "--headless=new", `--remote-debugging-port=${port}`, `--user-data-dir=${profile}`,
  "--no-first-run", "--no-default-browser-check", "--disable-extensions",
  "--disable-background-networking", "--disable-sync", "--disable-component-update",
  "--hide-scrollbars", "--force-color-profile=srgb", "about:blank",
], { stdio: "ignore" });

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let ws;
for (let i = 0; i < 50 && !ws; i++) {
  try {
    const list = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
    const page = list.find((t) => t.type === "page");
    if (page) ws = new WebSocket(page.webSocketDebuggerUrl);
  } catch { await sleep(200); }
}
await new Promise((r) => ws.addEventListener("open", r));
let id = 0; const pending = new Map(); const listeners = [];
ws.addEventListener("message", (e) => {
  const m = JSON.parse(e.data);
  if (m.id && pending.has(m.id)) { const p = pending.get(m.id); pending.delete(m.id); m.error ? p.rej(new Error(m.error.message)) : p.res(m.result); }
  else listeners.forEach((l) => l(m));
});
const send = (method, params = {}) => new Promise((res, rej) => { const i = ++id; pending.set(i, { res, rej }); ws.send(JSON.stringify({ id: i, method, params })); });

const blocked = new Set();
listeners.push((m) => {
  if (m.method === "Network.requestWillBeSent") {
    const u = m.params.request.url;
    if (!u.startsWith("file:") && !u.startsWith("data:") && !u.startsWith("about:")) blocked.add(u);
  }
});
await send("Page.enable"); await send("Network.enable");
await send("Network.setBlockedURLs", { urls: ["http://*", "https://*", "ws://*", "wss://*"] });

const loaded = () => new Promise((r) => { const l = (m) => { if (m.method === "Page.loadEventFired") { listeners.splice(listeners.indexOf(l), 1); r(); } }; listeners.push(l); });

for (const page of pages) {
  const url = pathToFileURL(join(dir, page)).href;
  for (const theme of ["light", "dark"]) {
    for (const [w, h] of [[360, 780], [1280, 860]]) {
      blocked.clear();
      await send("Emulation.setDeviceMetricsOverride", { width: w, height: h, deviceScaleFactor: 1, mobile: w < 768 });
      await send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: theme }, { name: "prefers-reduced-motion", value: "reduce" }] });
      const p = loaded(); await send("Page.navigate", { url }); await p; await sleep(300);
      const { result } = await send("Runtime.evaluate", { returnByValue: true, expression:
        `({sw: document.documentElement.scrollWidth, sh: document.documentElement.scrollHeight,
           wide: [...document.querySelectorAll('body *')].filter(e=>{const r=e.getBoundingClientRect();return r.right>innerWidth+1&&getComputedStyle(e).position!=='fixed'}).slice(0,5).map(e=>e.tagName.toLowerCase()+'.'+[...e.classList].join('.')),
           small: [...document.querySelectorAll('a,button,input,select,summary,[role=button]')].filter(e=>{const r=e.getBoundingClientRect();return r.width>0&&(r.height<44&&r.width<44)}).length})` });
      const v = result.value;
      const name = `${page.replace(/\.html$/, "")}-${theme}-${w}`;
      const fold = await send("Page.captureScreenshot", { format: "png" });
      await writeFile(join(outDir, `${name}-fold.png`), Buffer.from(fold.data, "base64"));
      const full = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: true,
        clip: { x: 0, y: 0, width: w, height: Math.min(v.sh, 16000), scale: 1 } });
      await writeFile(join(outDir, `${name}-full.png`), Buffer.from(full.data, "base64"));
      console.log(`${concept}/${name}: height ${v.sh}px, ${v.sw > w ? `OVERFLOW scrollWidth ${v.sw} (${v.wide.join(", ")})` : "no h-scroll"}, tiny targets ${v.small}${blocked.size ? `, BLOCKED: ${[...blocked].join(" ")}` : ""}`);
    }
  }
}
ws.close(); browser.kill();
