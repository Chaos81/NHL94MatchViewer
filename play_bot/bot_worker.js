// The bot for the bot's page (play_bot/index.html; 2026-12-15): a web worker with its own Pyodide running webbot.py and
// bot.py (on the SNES snes_bot.py), so the bot's decision never holds up the emulator. Run in the page itself, each
// decision followed each emulated frame in the same animation frame, and on a phone (iOS, the user's report of
// 2026-12-15: "half speed") the two together took longer than a frame. The page sends each frame's memory; the answer
// comes back between frames and goes in before the next one when it is quick (a computer: the same timing as before),
// a frame or two late when it is not; a frame that comes while a decision is still running is skipped by the page.
//   in:  {type: "init", pyodide, files: [[name, url] ...]}       the bot's files, written to /home/pyodide
//        {type: "skill", text}                                   bot.py set_skill's text (the page's sliders)
//        {type: "step", id, snes, block, team, version, hg, ag, ps}   one frame (block an ArrayBuffer, transferred)
//        {type: "reset"}                                         a new game: the next step makes a fresh bot
//   out: {type: "ready"} {type: "fail", error} {type: "out", id, out, ms} {type: "err", id, error}
"use strict";
let py = null, wb = null, skill = null, pending = null;

async function get(url) {                        // (the host now and then drops a request: four tries, as the page's)
  for (let i = 0; ; i++) {
    try {
      const r = await fetch(url, { cache: "no-cache" });
      if (r.ok) return new Uint8Array(await r.arrayBuffer());
      if (r.status < 500 || i === 3) throw Object.assign(new Error(url.split("/").pop() + ": " + r.status), { final: true });
    } catch (e) { if (e.final || i === 3) throw e; }
    await new Promise(r => setTimeout(r, 800 * (i + 1)));
  }
}

async function init(m) {
  const { loadPyodide } = await import(m.pyodide + "pyodide.mjs");   // (a module worker: Pyodide runs in no other kind)
  py = await loadPyodide({ indexURL: m.pyodide });
  const data = await Promise.all(m.files.map(([, url]) => get(url)));
  m.files.forEach(([name], i) => py.FS.writeFile("/home/pyodide/" + name, data[i]));
  py.runPython("import sys; sys.path.insert(0, '/home/pyodide'); import webbot");
  wb = py.pyimport("webbot");
  skill = py.pyimport("bot").set_skill;
  if (pending !== null) skill(pending);
}

function step(m) {
  const t0 = performance.now();
  try {
    const block = new Uint8Array(m.block);
    const out = m.snes ? wb.step_snes(block, m.team, m.version)
                       : wb.step(block, m.team, m.version, m.hg, m.ag, m.ps);
    postMessage({ type: "out", id: m.id, out, ms: performance.now() - t0 });
  } catch (e) {
    postMessage({ type: "err", id: m.id, error: String(e) });
  }
}

onmessage = async ev => {
  const m = ev.data;
  if (m.type === "init") {
    try { await init(m); postMessage({ type: "ready" }); }
    catch (e) { postMessage({ type: "fail", error: String(e && e.message || e) }); }
  } else if (m.type === "skill") {
    if (skill) skill(m.text); else pending = m.text;
  } else if (m.type === "step") {
    if (wb) step(m);
  } else if (m.type === "reset") {
    if (wb) { wb.reset(); wb.reset_snes(); }
  }
};
