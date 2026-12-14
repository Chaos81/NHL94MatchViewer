// The web bot page (play_bot/) with a SNES ROM, in a headless Edge driven through the DevTools protocol (Node 22+), as
// tests/webbot_check.mjs does for the Genesis. With tests/webbot_serve.py running on the SNES ROM: loads the page with
// /test_rom.sfc, presses START on controller 1 through the menus (on Player Select, Left twice first for "away": your
// star under the visitors), checks the page put controller 2 on the other team (cont1team / cont2team $1C84 / $1C86),
// then watches the bot for SECONDS (real): frames seen and missed, decision time, the buttons it holds, that its skater
// moves; the stats box against the game's own counts; the break between periods (nothing held, no play); the box kept
// out of play; Reset game.
//
// node tests/webbot_check_snes.mjs [SECONDS] [PORT] [home|away]     (an SA-1 build served as the ROM works the same way)
import { spawn } from "node:child_process";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const SECONDS = +(process.argv[2] || 60), PORT = +(process.argv[3] || 8094), DEBUG = 9334, AWAY = process.argv[4] === "away";
const EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const profile = mkdtempSync(join(tmpdir(), "webbot-snes-edge-"));
const url = `http://localhost:${PORT}/play_bot/?rom=/test_rom.sfc`;
const edge = spawn(EDGE, ["--headless=new", `--remote-debugging-port=${DEBUG}`, `--user-data-dir=${profile}`,
  "--autoplay-policy=no-user-gesture-required", "--window-size=1100,1000", "--mute-audio", url], { stdio: "ignore" });
const sleep = ms => new Promise(r => setTimeout(r, ms));

let ws, id = 0;
const pending = new Map();
function send(method, params = {}) {
  return new Promise(ok => { const n = ++id; pending.set(n, ok); ws.send(JSON.stringify({ id: n, method, params })); });
}
async function js(expr) {
  const r = await send("Runtime.evaluate", { expression: expr, returnByValue: true, awaitPromise: true });
  if (r.result?.exceptionDetails) return { error: r.result.exceptionDetails.exception?.description || r.result.exceptionDetails.text };
  return r.result?.result?.value;
}
// the page's own rw / ww (SA-1 builds: low RAM in BW-RAM, mapped by the page's at())
const helpers = `const M = EJS_emulator.gameManager.Module;`;
const get = async expr => { const v = await js(`(() => { ${helpers} return JSON.stringify(${expr}); })()`); return v?.error ? v : JSON.parse(v); };
const tap = async (btn, ms = 120) => { await js(`EJS_emulator.gameManager.simulateInput(0, ${btn}, 1)`); await sleep(ms); await js(`EJS_emulator.gameManager.simulateInput(0, ${btn}, 0)`); };

try {
  let target;
  for (let i = 0; i < 40 && !target; i++) {
    await sleep(500);
    try { target = (await (await fetch(`http://127.0.0.1:${DEBUG}/json`)).json()).find(t => t.type === "page" && t.url.includes("play_bot")); } catch (e) {}   // (not Edge's own first-run pages: its sync dialog once came first, 2026-12-14)
  }
  if (!target) throw new Error("Edge's DevTools didn't answer");
  ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise(ok => ws.addEventListener("open", ok));
  ws.addEventListener("message", m => { const d = JSON.parse(m.data); if (d.id && pending.has(d.id)) { pending.get(d.id)(d); pending.delete(d.id); } });
  await send("Runtime.enable");

  // 1. the emulator, the SNES RAM search, the bot
  const t0 = Date.now();
  let st;
  for (;;) {
    st = await js("JSON.stringify({s: document.getElementById('status').textContent, w: window.webbotStats, g: !!(window.EJS_emulator && EJS_emulator.gameManager)})");
    st = st && !st.error ? JSON.parse(st) : st;
    if (st?.g) await send("Input.dispatchMouseEvent", { type: "mousePressed", x: 500, y: 450, button: "left", clickCount: 1 })
      .then(() => send("Input.dispatchMouseEvent", { type: "mouseReleased", x: 500, y: 450, button: "left", clickCount: 1 }));
    if (st?.s?.startsWith("SNES Bot ") || st?.s?.includes("Couldn't") || Date.now() - t0 > 120000) break;
    await sleep(1000);
  }
  console.log(`page after ${((Date.now() - t0) / 1000).toFixed(1)} s (real): ${st?.s}  (work RAM at ${st?.w?.ram}; BW-RAM ${await js('String(bw)')})`);
  if (!st?.s?.startsWith("SNES Bot ")) throw new Error("the page didn't get ready");

  // 2. START through the menus until the opening faceoff (sf2faceoff) or the clock runs; on Player Select (cont1team set,
  // no clock yet) Left twice for away. START is never pressed once the faceoff is set up (it would pause).
  let inPlay = false, moved1 = false;
  for (let i = 0; i < 150 && !inPlay; i++) {
    const g = await get(`{ c1: rw(0x1C84), c2: rw(0x1C86), sf: rw(0x15D8), clock: rw(0x1632), stop: rw(0x15D6) }`);
    if (process.env.WEBBOT_DEBUG) console.log("menu", i, JSON.stringify(g));
    if (g.clock > 0 && (g.sf & 0x0100 || !g.stop) && (g.c1 === 1 || g.c1 === 2) && g.clock <= 1200) { inPlay = true; break; }
    if (AWAY && !moved1 && g.c1 === 1 && g.clock === 0) {
      await sleep(800); await tap(6); await sleep(500); await tap(6); await sleep(800);
      moved1 = (await get(`rw(0x1C84)`)) === 2;
      console.log(`Player Select: Left twice, your star now ${moved1 ? "under the visitors" : "NOT moved"}`);
      continue;
    }
    await tap(3); await sleep(900);
  }
  if (!inPlay) throw new Error("START presses didn't reach play");
  for (let i = 0; i < 60 && !(await get(`window.webbotStats.live`)); i++) await sleep(500);
  console.log(`in play after ${((Date.now() - t0) / 1000).toFixed(1)} s (real)`);
  const pads = await get(`[rw(0x1C84), rw(0x1C86)]`);
  const padsOk = AWAY ? pads[0] === 2 && pads[1] === 1 : pads[0] === 1 && pads[1] === 2;
  console.log(`pads (cont1team, cont2team) ${JSON.stringify(pads)}: ${padsOk ? "as chosen" : "WRONG"} (${AWAY ? "you Away" : "you Home"})`);
  // the version list: one choice, the SNES bot by its own name (not a Genesis version number)
  const vl = await get(`[...document.getElementById('version').options].map(o => o.textContent)`);
  const nameOk = vl.length === 1 && /^SNES Bot \d+$/.test(vl[0]);
  console.log(`version list: ${JSON.stringify(vl)}: ${nameOk ? "ok" : "WRONG"}`);

  // 2b. the page's SNES keyboard layout reaches controller 1 (PadRaw1 $0776: B $8000, A $0080, Y $4000)
  const KEYS = { s: [83, 0x8000, "B"], d: [68, 0x0080, "A"], a: [65, 0x4000, "Y"] };
  const keyRes = [];
  for (const [key, [code, bit, name]] of Object.entries(KEYS)) {
    let seen = false;
    await send("Input.dispatchKeyEvent", { type: "keyDown", key, code: "Key" + key.toUpperCase(), windowsVirtualKeyCode: code, nativeVirtualKeyCode: code });
    for (let i = 0; i < 10 && !seen; i++) { await sleep(30); seen = !!((await get(`rw(0x0776)`)) & bit); }
    await send("Input.dispatchKeyEvent", { type: "keyUp", key, code: "Key" + key.toUpperCase(), windowsVirtualKeyCode: code, nativeVirtualKeyCode: code });
    await sleep(100);
    keyRes.push(`${key.toUpperCase()} -> SNES ${name} ${seen ? "yes" : "NO"}`);
  }
  console.log(`keyboard: ${keyRes.join(", ")}`);
  const keysOk = keyRes.every(r => r.endsWith("yes"));

  // 3. watch the bot: controller 2's skater (c2playernum $19EE = object x 2)
  const score = `[rw(0x178E), rw(0x1790), [0,1,2,3].reduce((a, p) => a + rw(0x176A + 4 * p), 0), [0,1,2,3].reduce((a, p) => a + rw(0x176C + 4 * p), 0)]`;
  const x0 = await get(score);
  const seen = new Set();
  let moved = 0, last = null;
  for (let s = 0; s < SECONDS; s += 0.25) {
    await sleep(250);
    const v = await get(`(() => { const k = rw(0x19EE); const o = k < 24 ? k : null;
      const sx = a => (rw(a) << 16) >> 16;
      return { w: window.webbotStats, x: o === null ? null : sx(0x0D55 + o), y: o === null ? null : sx(0x0DB7 + o) }; })()`);
    if (v.w.error) throw new Error("the bot: " + v.w.error);
    for (const b of (v.w.buttons || "").split(" ")) if (b) seen.add(b);
    if (last && v.x !== null && last.x !== null && Math.hypot(v.x - last.x, v.y - last.y) < 100) moved += Math.hypot(v.x - last.x, v.y - last.y);
    last = v;
  }
  const w = last.w;
  const x1 = await get(score);
  console.log(`watched ${SECONDS} s (real): ${w.frames} frames seen, ${w.missed} missed; ${w.steps} decisions, ` +
    `${(w.stepMs / Math.max(1, w.steps)).toFixed(2)} ms each; buttons used ${[...seen].sort().join(" ") || "none"}; ` +
    `its skater moved ${Math.round(moved)} units; score / shots (home, away) ${JSON.stringify(x0)} -> ${JSON.stringify(x1)}; version ${w.version}`);

  // 3b. the stats box: shown, goals and shots the game's own
  const sb = await get(`{ shown: document.getElementById('statsbox').style.display === 'block',
    rows: [...document.querySelectorAll('#stbody tr')].map(r => [...r.cells].map(c => c.textContent)),
    head: [...document.querySelectorAll('#statsbox th')].map(c => c.textContent), ram: ${score} }`);
  const row = name => sb.rows.find(r => r[0] === name) || [];
  const statsOk = sb.shown && +row("Goals")[1] === sb.ram[0] && +row("Goals")[2] === sb.ram[1] && +row("Shots")[1] === sb.ram[2] && +row("Shots")[2] === sb.ram[3];
  console.log(`stats box: ${sb.shown ? "shown" : "NOT shown"}, ${sb.head.slice(1).join(" / ")}; ${sb.rows.length} rows; goals ${row("Goals").slice(1)} shots ${row("Shots").slice(1)} ` +
    `passes ${row("Passes").slice(1)} faceoffs ${row("Faceoffs won").slice(1)} against the game's ${sb.ram}: ${statsOk ? "ok" : "WRONG"}`);
  if (process.env.WEBBOT_SHOT) {
    const shot = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: true });
    (await import("node:fs")).writeFileSync(process.env.WEBBOT_SHOT, Buffer.from(shot.result.data, "base64"));
  }

  // 3c. the break between periods: the clock set to 2 s in our copy; once the period word moves on, nothing held and no
  // play until the new period's faceoff (START pressed every 5 s through the break's screens, as a person would)
  await js(`(() => { ${helpers} ww(0x1632, 2); })()`);
  const p0 = await get(`rw(0x1630)`);
  let breakSeen = 0, breakHeld = new Set(), breakPlay = 0;
  for (let s = 0; s < 40; s += 0.25) {
    await sleep(250);
    const v = await get(`{ p: rw(0x1630), sf: rw(0x15D8), held: window.webbotStats.held || "", live: window.webbotStats.live }`);
    if (v.p !== p0) {
      if (v.sf & 0x0100) break;                      // the new period's faceoff: play again
      breakSeen++;
      for (const b of v.held.split(" ")) if (b) breakHeld.add(b);
      if (v.live) breakPlay++;
    }
    if (breakSeen >= 40) break;
  }
  const breakOk = breakSeen >= 10 && breakHeld.size === 0 && breakPlay === 0;
  console.log(`the break between periods: ${breakSeen} samples (0.25 s apart) in it, bot holding "${[...breakHeld].join(" ")}", play seen ${breakPlay}: ${breakOk ? "ok" : "WRONG"}`);

  // 3d. out of play (paused) the stats box keeps its numbers: pause, Home's goals set to 99 in our copy
  const paused = async () => (await get(`rw(0x15D8)`)) & 1;
  for (let i = 0; i < 10 && !(await paused()); i++) { await tap(3); await sleep(800); }
  await sleep(500);
  const rowsNow = () => js(`JSON.stringify([...document.querySelectorAll('#stbody tr')].map(r => [...r.cells].map(c => c.textContent)))`);
  const before = await rowsNow();
  const goals0 = await get(`rw(0x178E)`);
  await js(`(() => { ${helpers} ww(0x178E, 99); })()`);
  await sleep(1500);
  const after = await rowsNow();
  await js(`(() => { ${helpers} ww(0x178E, ${goals0}); })()`);
  const frozenOk = (await paused()) && before === after;
  console.log(`stats box while paused: ${frozenOk ? "kept its numbers" : "CHANGED with the memory (or not paused)"}: ${frozenOk ? "ok" : "WRONG"}`);

  // 4. Reset game: the console's reset, out of play, the bot holding nothing
  await js(`window.confirm = () => true; document.getElementById('resetgame').click()`);
  await sleep(3000);
  const rs = await get(`{ live: window.webbotStats.live, clock: rw(0x1632), held: window.webbotStats.held || "", status: document.getElementById('status').textContent }`);
  const resetOk = !rs.live && !rs.held.trim();
  console.log(`Reset game: in play after ${rs.live ? "YES" : "no"}, bot holding "${rs.held.trim()}": ${resetOk ? "ok" : "WRONG"} (${rs.status})`);
  const ok = nameOk && statsOk && breakOk && frozenOk && resetOk && keysOk && padsOk && w.team === (AWAY ? 0 : 1) && w.steps > 0 && seen.size >= 3 && moved > 100 && w.missed < w.frames * 0.05;
  console.log(ok ? "PASS" : "FAIL");
  process.exitCode = ok ? 0 : 1;
} catch (e) {
  console.log("FAIL:", e.message);
  process.exitCode = 1;
} finally {
  try { ws?.close(); } catch (e) {}
  edge.kill();
}
