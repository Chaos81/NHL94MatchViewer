// Recording and playback for the bot's page (play_bot/index.html; 2026-12-14): a web worker with its own Pyodide
// running play_bot/webrec.py, which is the helper's recorder and the converter unchanged. The page sends the game's
// work RAM after each frame; this answers with what happened and, after a game, the finished files.
//   in:  {type: "init", pyodide, base}            base: the site's root (the folder above play_bot/)
//        {type: "rom", system, name, data}        the player's ROM (an ArrayBuffer)
//        {type: "meta", meta}                     the bot's side and name, the sliders (kept in capture.json)
//        {type: "frame", t, ram}                  one frame's work RAM (an ArrayBuffer, transferred)
//        {type: "stop"}                           end the recording under way (Reset game, the box unticked)
//        {type: "playback", data}                 a recording's zip to convert with the loaded ROM
//   out: {type: "ready"} {type: "fail", error} and webrec.py's events ({event: ...}); "converted" carries the game
//        page (html) and the recording (zip) as ArrayBuffers
"use strict";
const TOOLS = ["export_match.py", "nhl94_helper.py", "share_game.py", "xg.py", "xg_snes.py", "deserve.py", "extract_sprites.py",
               "systems/__init__.py", "systems/common.py", "systems/genesis.py", "systems/snes.py", "systems/snes_layout.py",
               "systems/genesis_settings.py", "systems/snes_settings.py"];
const HOME_FILES = ["viewer.html", "rink_benches.js", "rink_benches_snes.js"];
// the rink pictures: the site has the pictures, not the rink_*.js files the helper's folder has (tools/embed_rink.py
// makes those, and they are not in the repository: the first live try, 2026-12-14, "rink_gens.js: 404"), so they are
// made here, the picture as a data URL in the variable the viewer reads
const RINKS = [["rink_gens.png", "rink_gens.js", "NHL94_RINK"], ["rink_snes.png", "rink_snes.js", "NHL94_RINK_SNES"]];
async function rinkJs(png, variable) {
  let type = "image/png";
  try {                                          // as a JPEG where the browser can (a third the size), as embed_rink.py does
    const bmp = await createImageBitmap(new Blob([png], { type }));
    const c = new OffscreenCanvas(bmp.width, bmp.height);
    c.getContext("2d").drawImage(bmp, 0, 0);
    png = new Uint8Array(await (await c.convertToBlob({ type: "image/jpeg", quality: 0.95 })).arrayBuffer());
    type = "image/jpeg";
  } catch (e) {}
  let bin = "";
  for (let i = 0; i < png.length; i += 0x8000) bin += String.fromCharCode.apply(null, png.subarray(i, i + 0x8000));
  return new TextEncoder().encode(`window.${variable} = 'data:${type};base64,${btoa(bin)}';\n`);
}
let py = null, rec = null, busy = false;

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
function put(path, data) {
  py.FS.mkdirTree(path.slice(0, path.lastIndexOf("/")));
  py.FS.writeFile(path, data);
}
async function init(m) {
  const { loadPyodide } = await import(m.pyodide + "pyodide.mjs");   // (a module worker: Pyodide runs in no other kind)
  py = await loadPyodide({ indexURL: m.pyodide });
  const files = [...TOOLS.map(f => ["/t/tools/" + f, m.base + "tools/" + f]), ...HOME_FILES.map(f => ["/h/" + f, m.base + f]),
                 ["/t/webrec.py", m.base + "play_bot/webrec.py"]];
  const data = await Promise.all(files.map(([, url]) => get(url)));
  files.forEach(([path], i) => put(path, data[i]));
  const rinks = await Promise.all(RINKS.map(([png]) => get(m.base + png)));
  for (let i = 0; i < RINKS.length; i++) put("/h/" + RINKS[i][1], await rinkJs(rinks[i], RINKS[i][2]));
  py.runPython("import sys; sys.path.insert(0, '/t'); import webrec");
  rec = py.pyimport("webrec");
}
function send(text) {
  if (!text) return null;
  const e = JSON.parse(text);
  const out = { type: "event", ...e }, move = [];
  for (const k of ["page", "zip"]) if (e[k]) {
    const b = py.FS.readFile(e[k]);
    out[k] = b.buffer; move.push(b.buffer);
    py.FS.unlink(e[k]);
  }
  if (e.clear) rec.clear(JSON.stringify(e.clear));
  postMessage(out, move);
  return e;
}
function finish(e) {                             // a recording ended: say so first, then convert (it takes a while)
  if (!e || e.event !== "ended" || !e.keep) return;
  busy = true;
  postMessage({ type: "event", event: "converting", name: e.name });
  setTimeout(() => { try { send(rec.convert()); } catch (x) { postMessage({ type: "event", event: "error", error: String(x) }); } busy = false; postMessage({ type: "event", event: "idle" }); }, 0);
}
onmessage = async ev => {
  const m = ev.data;
  try {
    if (m.type === "init") { await init(m); postMessage({ type: "ready" }); }
    else if (!rec) return;
    else if (m.type === "rom") postMessage({ type: "rom", ...JSON.parse(rec.load_rom(m.system, new Uint8Array(m.data))) });
    else if (m.type === "meta") rec.set_meta(JSON.stringify(m.meta));
    else if (m.type === "frame") { if (!busy) finish(send(rec.frame(m.t, new Uint8Array(m.ram)))); }
    else if (m.type === "stop") finish(send(rec.end("stopped")));
    else if (m.type === "playback") {
      busy = true;
      postMessage({ type: "event", event: "converting", name: "the recording" });
      send(rec.play_back(new Uint8Array(m.data)));
      busy = false; postMessage({ type: "event", event: "idle" });
    }
  } catch (e) {
    busy = false;
    postMessage(m.type === "init" ? { type: "fail", error: String(e) } : { type: "event", event: "error", error: String(e) });
  }
};
