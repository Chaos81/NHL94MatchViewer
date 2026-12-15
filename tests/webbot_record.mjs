// Recording and playback on the web bot page (play_bot/: rec_worker.js, webrec.py) in a headless Edge through the
// DevTools protocol, as tests/webbot_check.mjs. With tests/webbot_serve.py running (a Genesis ROM): the page loads
// with ?record=1, START through the menus, the bot and the computer play PLAY seconds (real), then each period's clock
// is set to 2 s in the page's own emulator until the final horn. Checked: the recorder got every frame, the game was
// kept and converted in the page, the game file holds the viewer with the match and the sprites, the match's score is
// the game's, the game file opens in the viewer without a script error, and the recording's zip plays back.
//
// Serve a clean copy of the repository's tracked files for this (git checkout-index -a --prefix=FOLDER/, then that
// copy's tests/webbot_serve.py): the live site has only those (the first live try failed on a file that isn't tracked).
// node tests/webbot_record.mjs [PLAY] [PORT] [snes]   (snes, with a SNES ROM served: the game is left by Reset game after
// PLAY seconds, 60 or more, and must be kept and converted; Edge with its own throwaway profile; closed at the end)
import { spawn } from "node:child_process";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import zlib from "node:zlib";

const PLAY = +(process.argv[2] || 50), PORT = +(process.argv[3] || 8094), DEBUG = 9334, SNES = process.argv[4] === "snes";
const BOT = SNES ? "SNES Bot " : "GENS Bot ";
const EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const profile = mkdtempSync(join(tmpdir(), "webbot-edge-"));
const edge = spawn(EDGE, ["--headless=new", `--remote-debugging-port=${DEBUG}`, `--user-data-dir=${profile}`,
  "--autoplay-policy=no-user-gesture-required", "--window-size=1100,1000", "--mute-audio", `http://localhost:${PORT}/play_bot/?rom=/test_rom.${SNES ? "sfc" : "bin"}&record=1`], { stdio: "ignore" });
const sleep = ms => new Promise(r => setTimeout(r, ms));
function connect(wsUrl) {
  const ws = new WebSocket(wsUrl), pending = new Map(), errors = [];
  let id = 0;
  const send = (method, params = {}) => new Promise(ok => { const n = ++id; pending.set(n, ok); ws.send(JSON.stringify({ id: n, method, params })); });
  ws.addEventListener("message", m => {
    const d = JSON.parse(m.data);
    if (d.id && pending.has(d.id)) { pending.get(d.id)(d); pending.delete(d.id); }
    if (d.method === "Runtime.exceptionThrown") errors.push(d.params.exceptionDetails.exception?.description || d.params.exceptionDetails.text);
  });
  const js = async expr => {
    const r = await send("Runtime.evaluate", { expression: expr, returnByValue: true, awaitPromise: true });
    if (r.result?.exceptionDetails) return { error: r.result.exceptionDetails.exception?.description || r.result.exceptionDetails.text };
    return r.result?.result?.value;
  };
  return new Promise(ok => ws.addEventListener("open", () => ok({ ws, send, js, errors })));
}
// The emulator replay: "Replay in the emulator" on the newest row; frame-exact (no checksum missed) up to EXACT frames
// (where the test first wrote to the game's memory), then put right at the next state; runs to its end, and the
// seek buttons load states.
async function replayCheck(EXACT) {
  const { js } = page;
  const has = await js(`!![...document.querySelectorAll('#recgames button')].find(b => b.textContent === 'Replay in the emulator')`);
  check(has, "the game's row offers the emulator replay");
  if (!has) return;
  const meta = JSON.parse(await js(`(async () => { const e = Object.values(recEmu).pop(); const m = JSON.parse(new TextDecoder().decode(await gunzip(e["replay.json.gz"])));
    return JSON.stringify({ frames: m.frames, keys: m.keys.length, checks: m.checks.length, events: m.events.length, bytes: Object.values(e).reduce((a, b) => a + b.length, 0) }); })()`));
  console.log(`      the emulator replay: ${meta.frames} frames, ${meta.keys} states, ${meta.checks} checksums, ${meta.events} inputs, ${(meta.bytes / 1048576).toFixed(1)} MB`);
  await js(`(() => { window.confirm = () => true; [...document.querySelectorAll('#recgames button')].find(b => b.textContent === 'Replay in the emulator').click(); return 1; })()`);
  const rp = async () => JSON.parse(await js(`JSON.stringify(Object.assign({ s: document.getElementById('status').textContent, on: replay.on, over: !!replay.over }, window.webbotStats.replay || {}))`));
  let v = await rp();
  const upTo = Math.min(EXACT, meta.frames), t0 = Date.now();
  while ((v.c ?? 0) < upTo && !v.over && Date.now() - t0 < (upTo / 55 + 60) * 1000) { await sleep(1000); v = await rp(); }
  check(v.on && (v.c >= upTo || v.over), `replayed ${v.c} frames of ${meta.frames} in ${((Date.now() - t0) / 1000).toFixed(0)} s (real)`);
  check(v.slips === 0 || v.slipAt > EXACT, `frame-exact up to frame ${upTo === meta.frames ? "the end" : upTo}: every checksum equal (slips ${v.slips}${v.slips ? ", the first at frame " + v.slipAt : ""})`);
  if (EXACT < meta.frames) {        // the rest: the test's writes slip it; each slip put right at the next state; to the end
    const loads0 = v.loads;
    await js(`document.getElementById('rp_fwd').click()`);
    await sleep(3000); v = await rp();
    check(v.loads > loads0, `"On" loads the next state (${v.loads - loads0})`);
    for (let i = 0; i < 600 && !v.over; i++) { await sleep(1000); v = await rp(); }
    check(v.over && /Replay over/.test(v.s), `ran to its end: "${v.s}"`);
  } else check(v.over || v.c >= meta.frames - 1, `ran to its end: "${v.s}"`);
  await js(`document.getElementById('rp_stop').click()`);
  await sleep(4000);
}
const pages = async () => (await (await fetch(`http://127.0.0.1:${DEBUG}/json`)).json()).filter(t => t.type === "page");
let page, fail = 0;
const check = (ok, text) => { console.log((ok ? "ok    " : "FAIL  ") + text); if (!ok) fail++; };

try {
  let target;
  for (let i = 0; i < 40 && !target; i++) { await sleep(500); try { target = (await pages()).find(t => t.url.includes("play_bot")); } catch (e) {} }
  if (!target) throw new Error("Edge's DevTools didn't answer");
  page = await connect(target.webSocketDebuggerUrl);
  const { js, send } = page;
  await send("Runtime.enable");
  const t0 = Date.now();
  let st;
  for (;;) {
    st = await js("JSON.stringify({s: document.getElementById('status').textContent, g: !!(window.EJS_emulator && EJS_emulator.gameManager)})");
    st = st && !st.error ? JSON.parse(st) : st;
    if (st?.g) await send("Input.dispatchMouseEvent", { type: "mousePressed", x: 500, y: 450, button: "left", clickCount: 1 })
      .then(() => send("Input.dispatchMouseEvent", { type: "mouseReleased", x: 500, y: 450, button: "left", clickCount: 1 }));
    if (st?.s?.startsWith(BOT) || st?.s?.includes("Couldn't") || Date.now() - t0 > 120000) break;
    await sleep(1000);
  }
  if (!st?.s?.startsWith(BOT)) throw new Error("the page didn't get ready: " + st?.s);
  const rec = async () => JSON.parse(await js("JSON.stringify(Object.assign({note: document.getElementById('recnote').textContent}, window.webbotStats.rec))"));
  for (let i = 0; i < 120 && (await rec()).state === "loading"; i++) await sleep(500);
  let r = await rec();
  check(r.state === "ready", `the recorder is ready ${((Date.now() - t0) / 1000).toFixed(0)} s (real) after the page opened: "${r.note}"`);
  if (r.state !== "ready") throw new Error("no recorder");
  const helpers = `
    const M = EJS_emulator.gameManager.Module, r = window.webbotStats.ram;
    const rb = a => M.HEAPU8[r + (a ^ 1)], rw = a => M.HEAPU8[r + a] | (M.HEAPU8[r + a + 1] << 8);
    const onIce = () => { let h = 0, w = 0; for (let k = 0; k < 12; k++) if (rb(0xB04A + 0x80 * k + 0x66) !== 0xFF) { if (k < 6) h = 1; else w = 1; } return h && w; };`;
  const start = async () => { await js(`EJS_emulator.gameManager.simulateInput(0, 3, 1)`); await sleep(120); await js(`EJS_emulator.gameManager.simulateInput(0, 3, 0)`); };
  let inPlay = false;
  for (let i = 0; SNES && i < 150 && !inPlay; i++) {        // the SNES: START through the menus to the opening faceoff
    const g = JSON.parse(await js(`JSON.stringify({ c1: rw(0x1C84), sf: rw(0x15D8), clock: rw(0x1632), stop: rw(0x15D6) })`));
    if (g.clock > 0 && (g.sf & 0x0100 || !g.stop) && (g.c1 === 1 || g.c1 === 2) && g.clock <= 1200) { inPlay = true; break; }
    await start(); await sleep(700);
  }
  for (let i = 0; i < 120 && !inPlay; i++) {
    await js(`(() => { ${helpers} if (rb(0xFFF7) !== 0) { M.HEAPU8[r + 0xD04A] = 1; M.HEAPU8[r + 0xD04B] = 0; M.HEAPU8[r + 0xD054] = 1; M.HEAPU8[r + 0xD055] = 0; } })()`);
    await start(); await sleep(500);
    inPlay = await js(`(() => { ${helpers} return rb(0xFFF7) === 0 && onIce() && rw(0xC468) > 0; })()`);
  }
  if (!inPlay) throw new Error("START presses didn't reach play");
  await sleep(PLAY * 1000);
  r = await rec();
  const w = JSON.parse(await js("JSON.stringify(window.webbotStats)"));
  check(r.state === "recording", `recording after ${PLAY} s (real) of play: "${r.note}"`);
  check(r.sent >= 0.95 * (w.frames - 600), `${r.sent} frames sent to the recorder of ${w.frames} seen (${w.missed} missed by the page)`);
  if (SNES) {       // the SNES: the game left with Reset game (the page's stop: kept, with 45 s of play), then converted
    console.log("      reset:", JSON.stringify(await js(`(() => { window.confirm = () => true; document.getElementById('resetgame').click(); return document.getElementById('status').textContent; })()`)));
    for (let i = 0; i < 400 && (r = await rec()).games < 1 && !r.error && !/Not kept/.test(r.note); i++) await sleep(500);
    check(r.games === 1 && !r.error, `stopped by Reset game and converted in the page: "${r.note}"${r.error ? " " + r.error : ""}; game file ${(r.pageBytes / 1048576).toFixed(1)} MB, recording ${(r.zipBytes / 1048576).toFixed(1)} MB`);
    const title = await js(`(async () => { const a = [...document.querySelectorAll('#recgames a')].find(a => a.textContent === 'Watch'); const t = await (await fetch(a.href)).text();
      return (t.match(/<title>([^<]*)/) || [])[1] + (t.includes("window.NHL94_PACKED") ? " (the game packed in)" : " (NO GAME IN IT)"); })()`);
    check(/packed in/.test(String(title)), "the game file: " + JSON.stringify(title));
    // no emulator replay on the SNES (index.html erecStart: the browser's Snes9x doesn't repeat itself from a state)
    check(!(await js(`[...document.querySelectorAll('#recgames button')].some(b => b.textContent === 'Replay in the emulator')`)), "no emulator replay offered (the SNES)");
    check(page.errors.length === 0, "no script error on the page" + (page.errors.length ? ": " + page.errors[0].slice(0, 300) : ""));
    console.log(fail ? `FAIL (${fail})` : "PASS");
    process.exitCode = fail ? 1 : 0;
    throw null;
  }
  const firstPoke = await js("EJS_emulator.gameManager.getFrameNum() - erec.f0");   // the replay is exact up to here
  // to the final horn: each period's clock to 2 s, START through the breaks (a tie goes to overtime: its clock too)
  let over = false;
  for (let i = 0; i < 400 && !over; i++) {
    const v = JSON.parse(await js(`(() => { ${helpers} return JSON.stringify({ p: rw(0xC466), c: rw(0xC468), live: window.webbotStats.live, s: [rw(0xC6DA), rw(0xCA3E)] }); })()`));
    r = await rec();
    over = r.state === "converting" || r.games > 0;
    if (over) break;
    if (v.live && v.c > 3) await js(`(() => { ${helpers} M.HEAPU8[r + 0xC468] = 2; M.HEAPU8[r + 0xC469] = 0; })()`);
    else if (!v.live) await start();
    await sleep(700);
  }
  check(over, "the final horn ended the recording");
  const t1 = Date.now();
  for (let i = 0; i < 400 && (r = await rec()).games < 1 && !r.error; i++) await sleep(500);
  check(r.games === 1 && !r.error, `converted in the page in ${((Date.now() - t1) / 1000).toFixed(0)} s (real): "${r.note}"${r.error ? " " + r.error : ""}; game file ${(r.pageBytes / 1048576).toFixed(1)} MB, recording ${(r.zipBytes / 1048576).toFixed(1)} MB`);
  // the game file: the match packed in it, its score the game's
  const packed = await js(`(async () => { const a = [...document.querySelectorAll('#recgames a')].find(a => a.textContent === 'Watch');
    const t = await (await fetch(a.href)).text(); const m = t.match(/window\\.NHL94_PACKED = (\\{.*?\\});/s); if (!m) return null;
    const p = JSON.parse(m[1]); return JSON.stringify({ match: p.match, sprites: !!p.sprites, sounds: !!p.sounds, rink: (t.match(/NHL94_RINK = 'data:image\\/(\\w+);base64,[A-Za-z0-9+\\/]{1000}/) || [])[1] || null, title: (t.match(/<title>([^<]*)/) || [])[1], row: a.parentNode.textContent }); })()`);
  check(!!packed && !packed.error, "the game file holds the packed game");
  if (packed && !packed.error) {
    const p = JSON.parse(packed), m = JSON.parse(zlib.gunzipSync(Buffer.from(p.match, "base64")).toString("utf8"));
    const final = m.score.slice(-2);
    console.log(`      ${p.title}; ${m.t.length} samples, ${(m.t[m.t.length - 1] / 1000).toFixed(0)} s (real) of play, ${m.shotList.length} shot attempts, ${m.goals.length} goals`);
    check(p.sprites, "the ROM's sprites are in it");
    check(!!p.rink, `the rink picture is in it (${p.rink})`);
    check(m.t.length > 50 * PLAY, "the match holds the play");
    check(m.goals.length === final[0] + final[1], `its goals list (${m.goals.length}) adds up to its score ${final.join("-")}`);
    const d = m.t.slice(1).map((t, i) => t - m.t[i]), over = ms => d.filter(x => x > ms).length;
    // (unchanged samples aren't kept, so every stoppage is a gap: the helper's own games have 1.5% over 40 ms; this
    // game is mostly period ends and faceoffs)
    check(over(150) < m.t.length * 0.02, `gaps between its ${m.t.length} samples: ${over(25)} over 25 ms, ${over(40)} over 40, ${over(150)} over 150 (largest ${Math.max(...d)} ms)`);
  }
  // the game file opened as the Watch button opens it: the viewer shows the game with no script error
  const viewerUrl = await js(`[...document.querySelectorAll('#recgames a')].find(a => a.textContent === 'Watch').href`);
  await send("Target.createTarget", { url: viewerUrl });
  let vt;
  for (let i = 0; i < 20 && !vt; i++) { await sleep(500); vt = (await pages()).find(t => t.url.startsWith("blob:")); }
  check(!!vt, "Watch opens the game file in a new tab");
  if (vt) {
    const v = await connect(vt.webSocketDebuggerUrl);
    await v.send("Runtime.enable");
    await sleep(6000);
    const seen = await v.js(`JSON.stringify({ title: document.title, match: !!(window.NHL94_MATCH || window.match), canvas: document.querySelectorAll('canvas').length, text: document.body.innerText.length })`);
    console.log("      the viewer:", seen);
    check(v.errors.length === 0, "no script error in the viewer" + (v.errors.length ? ": " + v.errors[0].slice(0, 300) : ""));
    v.ws.close();
    await send("Target.closeTarget", { targetId: vt.id });     // back to the game's tab (in the background it stands still)
    await send("Page.bringToFront");
    await sleep(1000);
  }
  await replayCheck(firstPoke);
  // the recording's zip played back through "Play a recording" (Reset game first: the START presses may have begun a rematch)
  console.log("      reset:", JSON.stringify(await js(`(() => { window.confirm = () => true; document.getElementById('resetgame').click(); return document.getElementById('status').textContent; })()`)));
  await sleep(6000);                              // (a rematch that began as Reset was clicked ends at the menus, 3 s on)
  for (let i = 0; i < 40 && (r = await rec()).state !== "ready"; i++) await sleep(500);
  await js(`(async () => { const a = [...document.querySelectorAll('#recgames a')].find(a => a.textContent === 'Save recording');
    const f = new File([await (await fetch(a.href)).blob()], a.download); const dt = new DataTransfer(); dt.items.add(f);
    const inp = document.getElementById('recfile'); inp.files = dt.files; inp.dispatchEvent(new Event('change')); return 1; })()`);
  for (let i = 0; i < 400 && (r = await rec()).games < 2 && !r.error; i++) await sleep(500);
  check(r.games === 2 && !r.error, `the recording's zip played back: "${r.note}"${r.error ? " " + r.error : ""}`);
  check(await js(`document.querySelectorAll('#recgames div')[0].textContent.includes('Replay in the emulator')`), "the opened zip offers the emulator replay");
  check(page.errors.length === 0, "no script error on the page" + (page.errors.length ? ": " + page.errors[0].slice(0, 300) : ""));
  console.log(fail ? `FAIL (${fail})` : "PASS");
  process.exitCode = fail ? 1 : 0;
} catch (e) {
  if (e) { console.log("FAIL:", e.message); process.exitCode = 1; }
} finally {
  try { page?.ws.close(); } catch (e) {}
  edge.kill();
}
