// The web bot page (play_bot/) in a headless Edge, driven through the DevTools protocol (Node 22+: its own WebSocket).
// With tests/webbot_serve.py running: loads the page with the served ROM, presses START on controller 1 through the
// menus until play runs, puts controller 2 on the visitors in the emulator's memory (our own copy), then watches the
// bot for SECONDS (real): frames seen and missed, decision time, the buttons it holds, and that its skater moves.
//
// node tests/webbot_check.mjs [SECONDS] [PORT] [home|away]   (Edge with its own throwaway profile; closed at the end)
// away: Game Setup's Players set to One - Visitor (OptNOP $D04A = 2) through the menus: the page must put the bot on Home.
// records (a 5th argument): User Records On (OptUserRec $D054 = 0): the page must hold the bot back until play, or the
// game asks controller 2 for a name and waits.
import { spawn } from "node:child_process";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const SECONDS = +(process.argv[2] || 60), PORT = +(process.argv[3] || 8094), DEBUG = 9333, AWAY = process.argv[4] === "away", RECORDS = process.argv[5] === "records";
const EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const profile = mkdtempSync(join(tmpdir(), "webbot-edge-"));
const url = `http://localhost:${PORT}/play_bot/?rom=/test_rom.bin` + (process.env.WEBBOT_QUERY ? "&" + process.env.WEBBOT_QUERY : "");   // e.g. skill=cb:0.5+gk:0.5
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
  // NHL94_THROTTLE=N: the CPU slowed N times (DevTools' throttling: the page's main thread), a slow phone's play
  if (+process.env.NHL94_THROTTLE > 1) await send("Emulation.setCPUThrottlingRate", { rate: +process.env.NHL94_THROTTLE });

  // 1. the emulator and the RAM search
  const t0 = Date.now();
  let st;
  for (;;) {
    st = await js("JSON.stringify({s: document.getElementById('status').textContent, w: window.webbotStats, g: !!(window.EJS_emulator && EJS_emulator.gameManager)})");
    st = st && !st.error ? JSON.parse(st) : st;
    if (st?.g) await send("Input.dispatchMouseEvent", { type: "mousePressed", x: 500, y: 450, button: "left", clickCount: 1 })
      .then(() => send("Input.dispatchMouseEvent", { type: "mouseReleased", x: 500, y: 450, button: "left", clickCount: 1 }));
    if (st?.s?.startsWith("GENS Bot ") || st?.s?.includes("Couldn't") || Date.now() - t0 > 120000) break;
    await sleep(1000);
  }
  console.log(`page after ${((Date.now() - t0) / 1000).toFixed(1)} s (real): ${st?.s}  (work RAM at ${st?.w?.ram})`);
  if (!st?.s?.startsWith("GENS Bot ")) throw new Error("the page didn't get ready");

  // 2. START on controller 1 until play runs (Players One - Home, or One - Visitor for away, held in Game Setup's
  // option word); the page puts controller 2 on the other team
  const helpers = `
    const M = EJS_emulator.gameManager.Module, r = window.webbotStats.ram;
    const rb = a => M.HEAPU8[r + (a ^ 1)], rw = a => M.HEAPU8[r + a] | (M.HEAPU8[r + a + 1] << 8);
    const onIce = () => { let h = 0, w = 0; for (let k = 0; k < 12; k++) if (rb(0xB04A + 0x80 * k + 0x66) !== 0xFF) { if (k < 6) h = 1; else w = 1; } return h && w; };`;
  let inPlay = false;
  for (let i = 0; i < 120 && !inPlay; i++) {
    await js(`(() => { ${helpers} if (rb(0xFFF7) !== 0) { M.HEAPU8[r + 0xD04A] = ${AWAY ? 2 : 1}; M.HEAPU8[r + 0xD04B] = 0;
      M.HEAPU8[r + 0xD054] = ${RECORDS ? 0 : 1}; M.HEAPU8[r + 0xD055] = 0; } })()`);
    await js(`EJS_emulator.gameManager.simulateInput(0, 3, 1)`); await sleep(120);
    await js(`EJS_emulator.gameManager.simulateInput(0, 3, 0)`); await sleep(500);
    inPlay = await js(`(() => { ${helpers} return rb(0xFFF7) === 0 && onIce() && rw(0xC468) > 0; })()`);
  }
  if (!inPlay) throw new Error("START presses didn't reach play");
  console.log(`in play after ${((Date.now() - t0) / 1000).toFixed(1)} s (real); User Records ${await js(`(() => { ${helpers} return (rw(0xD054) === 0 ? 'On' : 'Off') + '; controller 2 skater ' + (rw(0xC322) === 0xFFFF ? 'NONE' : 'yes'); })()`)}`);
  await sleep(500);
  const pads = JSON.parse(await js(`(() => { ${helpers} return JSON.stringify([rw(0xC328), rw(0xC32A)]); })()`));
  const padsOk = AWAY ? pads[0] === 2 && pads[1] === 1 : pads[0] === 1 && pads[1] === 2;
  console.log(`pads (cont1team, cont2team) ${JSON.stringify(pads)}: ${padsOk ? "as chosen" : "WRONG"} (${AWAY ? "you Away" : "you Home"})`);

  // 2b. the page's keyboard layout reaches controller 1 ($BEEF: A $40, B $10, C $20), and Controls opens the menu
  const KEYS = { a: [65, 0x40, "A"], s: [83, 0x10, "B"], d: [68, 0x20, "C"] };
  const keyRes = [];
  for (const [key, [code, bit, name]] of Object.entries(KEYS)) {
    let seen = false;
    await send("Input.dispatchKeyEvent", { type: "keyDown", key, code: "Key" + key.toUpperCase(), windowsVirtualKeyCode: code, nativeVirtualKeyCode: code });
    for (let i = 0; i < 10 && !seen; i++) { await sleep(30); seen = !!(await js(`(() => { ${helpers} return rb(0xBEEF) & ${bit}; })()`)); }
    await send("Input.dispatchKeyEvent", { type: "keyUp", key, code: "Key" + key.toUpperCase(), windowsVirtualKeyCode: code, nativeVirtualKeyCode: code });
    await sleep(100);
    keyRes.push(`${key.toUpperCase()} -> Genesis ${name} ${seen ? "yes" : "NO"}`);
  }
  const menu = await js(`(() => { document.getElementById('controls').click(); const v = EJS_emulator.controlMenu.style.display !== 'none';
    EJS_emulator.controlMenu.style.display = 'none'; return v; })()`);
  console.log(`keyboard: ${keyRes.join(", ")}; Controls opens the menu: ${menu ? "yes" : "NO"}`);
  let keysOk = keyRes.every(r => r.endsWith("yes")) && menu;
  if (AWAY) {
    // as Away, controller 1 steers a visitor: hold Right, then Left, on the keyboard and watch the visitors' controlled
    // skater's X speed (+$28)
    const vx = async () => +(await js(`(() => { ${helpers} const k = [6,7,8,9,10,11].find(k => rb(0xB04A + 0x80 * k + 0x62) & 8);
      return k === undefined ? 0 : (rw(0xB04A + 0x80 * k + 0x28) << 16 >> 16); })()`));
    const running = async () => !!(await js(`(() => { ${helpers} return !(rb(0xC2EA) & 1) && rb(0xFFF7) === 0; })()`));
    const hold = async (key, code, sign) => {          // the change of X speed while the key is held, play running
      for (let tries = 0; tries < 6; tries++) {
        for (let i = 0; i < 40 && !(await running()); i++) await sleep(250);
        const v0 = await vx();
        await send("Input.dispatchKeyEvent", { type: "keyDown", key, code: key, windowsVirtualKeyCode: code, nativeVirtualKeyCode: code });
        let best = 0, ran = true;
        for (let i = 0; i < 12; i++) { await sleep(80); ran = ran && await running(); best = Math.max(best, sign * ((await vx()) - v0)); }
        await send("Input.dispatchKeyEvent", { type: "keyUp", key, code: key, windowsVirtualKeyCode: code, nativeVirtualKeyCode: code });
        await sleep(300);
        if (ran) return best;
      }
      return 0;
    };
    const right = await hold("ArrowRight", 39, 1), left = await hold("ArrowLeft", 37, -1);
    const steer = right > 1000 && left > 1000;
    console.log(`as Away, controller 1's visitor: X speed gained holding Right ${right}, Left ${left} (toward each): ${steer ? "steers" : "DOESN'T steer"}`);
    keysOk = keysOk && steer;
  }

  // 3. watch the bot
  const x0 = await js(`(() => { ${helpers} return JSON.stringify([rw(0xC6DA), rw(0xCA3E), rw(0xC6CE), rw(0xCA32)]); })()`);
  const seen = new Set();
  let moved = 0, last = null;
  for (let s = 0; s < SECONDS; s += 0.25) {
    await sleep(250);
    const v = JSON.parse(await js(`(() => { ${helpers} const ctl = [...Array(6)].map((_, k) => ${AWAY ? 0 : 6} + k).find(k => rb(0xB04A + 0x80 * k + 0x62) & 8);
      return JSON.stringify({ w: window.webbotStats, x: ctl === undefined ? null : (rw(0xB04A + 0x80 * ctl) << 16 >> 16), y: ctl === undefined ? null : (rw(0xB04A + 0x80 * ctl + 0x14) << 16 >> 16) }); })()`));
    if (v.w.error) throw new Error("the bot: " + v.w.error);
    for (const b of (v.w.buttons || "").split(" ")) if (b) seen.add(b);
    if (last && v.x !== null && last.x !== null) moved += Math.hypot(v.x - last.x, v.y - last.y);
    last = v;
  }
  const w = last.w;
  const x1 = await js(`(() => { ${helpers} return JSON.stringify([rw(0xC6DA), rw(0xCA3E), rw(0xC6CE), rw(0xCA32)]); })()`);
  console.log(`watched ${SECONDS} s (real): ${w.frames} frames seen, ${w.missed} missed; ${w.steps} decisions, ` +
    `${(w.stepMs / Math.max(1, w.steps)).toFixed(2)} ms each; buttons used ${[...seen].sort().join(" ") || "none"}; ` +
    `its skater moved ${Math.round(moved)} units; score / shots (home, away) ${x0} -> ${x1}; version ${w.version}`);
  // 3b. the stats box: shown, its goals and shots the game's own (Home $C6CE, Away $CA32)
  const sb = JSON.parse(await js(`(() => { ${helpers} const rows = [...document.querySelectorAll('#stbody tr')].map(r => [...r.cells].map(c => c.textContent));
    return JSON.stringify({ shown: document.getElementById('statsbox').style.display === 'block', rows,
      ram: [rw(0xC6DA), rw(0xCA3E), rw(0xC6CE), rw(0xCA32)], head: [...document.querySelectorAll('#statsbox th')].map(c => c.textContent) }); })()`));
  const row = name => sb.rows.find(r => r[0] === name) || [];
  const att = row("Shot attempts").slice(1).map(Number), sog = row("Shots").slice(1).map(Number);
  const statsOk = att.length === 2 && att[0] >= 0 && att[1] >= sog[1] - 1 && att[0] >= sog[0] - 1 && /%/.test(row("Possession")[1] || "") && sb.shown && +row("Goals")[1] === sb.ram[0] && +row("Goals")[2] === sb.ram[1] && +row("Shots")[1] === sb.ram[2] && +row("Shots")[2] === sb.ram[3];
  console.log(`stats box: ${sb.shown ? "shown" : "NOT shown"}, ${sb.head.slice(1).join(" / ")}; ${sb.rows.length} rows; goals ${row("Goals").slice(1)} shots ${row("Shots").slice(1)} attempts ${att} slot ${row("Slot attempts").slice(1)} faceoffs ${row("Faceoffs won").slice(1)} possession ${row("Possession").slice(1)} ` +
    `against the game's ${sb.ram}: ${statsOk ? "ok" : "WRONG"}`);
  if (process.env.WEBBOT_SHOT) {
    const shot = await send("Page.captureScreenshot", { format: "png", captureBeyondViewport: true });
    (await import("node:fs")).writeFileSync(process.env.WEBBOT_SHOT, Buffer.from(shot.result.data, "base64"));
  }

  // 3c. the break between periods (2026-12-09, the user: version 102 held Down there): the clock set to 2 s in our copy,
  // the period runs out, and through the break's menu (next period, its clock at full length, play flagged on) and
  // any highlights the bot must hold nothing
  await js(`(() => { ${helpers} M.HEAPU8[r + 0xC468] = 2; M.HEAPU8[r + 0xC469] = 0; })()`);
  const p0 = JSON.parse(await js(`(() => { ${helpers} return JSON.stringify(rw(0xC466)); })()`));
  let breakSeen = 0, breakHeld = new Set(), breakPlay = 0;
  for (let s = 0; s < 40; s += 0.25) {
    await sleep(250);
    const v = JSON.parse(await js(`(() => { ${helpers} return JSON.stringify({ p: rw(0xC466), c: rw(0xC468), held: window.webbotStats.held || "", live: window.webbotStats.live }); })()`));
    if (v.p !== p0 && s > 0) {
      breakSeen++;
      for (const b of v.held.split(" ")) if (b) breakHeld.add(b);
      if (v.live) breakPlay++;
    }
    if (breakSeen >= 40) break;
  }
  const breakOk = breakSeen >= 20 && breakHeld.size === 0 && breakPlay === 0;
  console.log(`the break between periods: ${breakSeen} samples (0.25 s apart) in it, bot holding "${[...breakHeld].join(" ")}", play seen ${breakPlay}: ${breakOk ? "ok" : "WRONG"}`);
  // 3d. out of play the stats box keeps the game's numbers (the user, 2026-12-09: after Exit Game the menus reuse the
  // memory and the box showed it): Home's goals word set to 99 in our copy, the box must not change
  const rowsNow = () => js(`JSON.stringify([...document.querySelectorAll('#stbody tr')].map(r => [...r.cells].map(c => c.textContent)))`);
  const before = await rowsNow();
  const goals0 = JSON.parse(await js(`(() => { ${helpers} const g = rw(0xC6DA); M.HEAPU8[r + 0xC6DA] = 99; M.HEAPU8[r + 0xC6DB] = 0; return JSON.stringify(g); })()`));
  await sleep(1500);
  const after = await rowsNow();
  await js(`(() => { ${helpers} M.HEAPU8[r + 0xC6DA] = ${goals0} & 0xFF; M.HEAPU8[r + 0xC6DB] = ${goals0} >> 8; })()`);
  const frozenOk = before === after;
  console.log(`stats box out of play: ${frozenOk ? "kept the game's numbers" : "CHANGED with the memory"}: ${frozenOk ? "ok" : "WRONG"}`);

  // 4. Reset game: the console's reset, back out of play, the bot holding nothing
  await js(`window.confirm = () => true; document.getElementById('resetgame').click()`);
  await sleep(3000);
  const rs = JSON.parse(await js(`(() => { ${helpers} return JSON.stringify({ play: rb(0xFFF7) === 0 && onIce() && rw(0xC468) > 0,
    held: window.webbotStats.held || "", ram: window.webbotStats.ram, status: document.getElementById('status').textContent }); })()`));
  const resetOk = !rs.play && !rs.held.trim();
  console.log(`Reset game: in play after ${rs.play ? "YES" : "no"}, bot holding "${rs.held.trim()}": ${resetOk ? "ok" : "WRONG"} (${rs.status})`);
  // 5. the skill sliders (GENS): a slider moved reaches bot.py's SKILL112
  const sk = await js(`(() => { const e = document.getElementById('sk_gk'); if (!e) return "none"; e.value = 35; e.dispatchEvent(new Event('input')); const c = document.getElementById('sk_cb_on'); c.checked = false; c.dispatchEvent(new Event('change'));
    return document.getElementById('skill').hidden ? "hidden" : JSON.stringify(pySkill("").toJs({ dict_converter: Object.fromEntries })) + " " + document.getElementById('sk_gk_v').textContent; })()`);
  console.log(`skill sliders: Goalie control set to 35%, CB checks unticked: ${sk}`);
  const ok = statsOk && breakOk && frozenOk && resetOk && keysOk && padsOk && w.team === (AWAY ? 0 : 1) && w.steps > 0 && seen.size >= 3 && moved > 100 && w.missed < w.frames * 0.05;
  console.log(ok ? "PASS" : "FAIL");
  process.exitCode = ok ? 0 : 1;
} catch (e) {
  console.log("FAIL:", e.message);
  process.exitCode = 1;
} finally {
  try { ws?.close(); } catch (e) {}
  edge.kill();
}
