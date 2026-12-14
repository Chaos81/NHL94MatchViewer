// The bot page's recorder and converter (play_bot/webrec.py) outside a browser: a helper's recording is played back
// to it frame by frame, as the page sends the game's memory, then converted in Pyodide; the recording it writes and
// the match it makes are compared with the originals.
//   node tests/webrec_check.mjs PYODIDE_DIR CAPTURE_FOLDER ROM [MATCH.js]
// PYODIDE_DIR: a folder holding the pyodide npm package (npm install pyodide@314.0.8 somewhere; not in the repo).
// MATCH.js: a match file to compare with: the one tools/export_match.py makes of the zip this test writes (WEBREC_OUT=folder
// keeps game.html, recording.zip and match.json), since the page's recording starts its clock at its first sample.
import fs from "fs"; import path from "path"; import zlib from "zlib"; import { pathToFileURL, fileURLToPath } from "url";
const [pyoDir, cap, rom, matchFile] = process.argv.slice(2);
const repo = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const { loadPyodide } = await import(pathToFileURL(path.join(pyoDir, "pyodide.mjs")).href);
const py = await loadPyodide();
const put = (dst, data) => { py.FS.mkdirTree(path.posix.dirname(dst)); py.FS.writeFile(dst, data); };
const worker = fs.readFileSync(path.join(repo, "play_bot", "rec_worker.js"), "utf8");
const list = name => JSON.parse(worker.match(new RegExp("const " + name + " = (\\[[^;]*\\]);"))[1]);   // the worker's own lists
for (const f of list("TOOLS")) put("/t/tools/" + f, fs.readFileSync(path.join(repo, "tools", f)));
for (const f of list("HOME_FILES")) put("/h/" + f, fs.readFileSync(path.join(repo, f)));
for (const [png, js, variable] of list("RINKS"))    // as the worker makes them from the pictures
  put("/h/" + js, `window.${variable} = 'data:image/png;base64,${fs.readFileSync(path.join(repo, png)).toString("base64")}';\n`);
put("/t/webrec.py", fs.readFileSync(path.join(repo, "play_bot", "webrec.py")));
py.runPython("import sys; sys.path.insert(0, '/t'); import webrec");
const rec = py.pyimport("webrec");
const info = JSON.parse(fs.readFileSync(path.join(cap, "capture.json"), "utf8"));
const system = info.system || "genesis";
const fp = JSON.parse(rec.load_rom(system, new Uint8Array(fs.readFileSync(rom)))).fingerprint;
let fail = 0;
const check = (ok, text) => { console.log((ok ? "ok    " : "FAIL  ") + text); if (!ok) fail++; };
check(JSON.stringify(fp) === JSON.stringify(info.rom_crc32) || (Array.isArray(fp) && fp[0] === info.rom_crc32[0] && fs.statSync(rom).size <= 0x100000),
      `the ROM's fingerprint ${JSON.stringify(fp)} is the recording's ${JSON.stringify(info.rom_crc32)}`);
rec.set_meta(JSON.stringify({ bot: { side: "away", version: "test" } }));
// the recording as frames of work RAM: each sample's blocks laid into an empty RAM (play: the Genesis screen byte 0)
const fast = zlib.gunzipSync(fs.readFileSync(path.join(cap, "fast.bin.gz")));
const size = 8 + info.blocks.reduce((a, b) => a + b[1], 0), n = Math.floor(fast.length / size);
const ram = new Uint8Array(system === "snes" ? 0x20000 : 0x10000);
const events = {}; let ended = null, t0 = Date.now(), lastT = 0;
for (let i = 0; i < n; i++) {
  const at = i * size, t = Number(fast.readBigInt64LE(at));
  let o = at + 8;
  for (const [start, len] of info.blocks) { ram.set(fast.subarray(o, o + len), start); o += len; }
  const out = rec.frame(t, ram);
  lastT = t;
  if (out) { const e = JSON.parse(out); events[e.event] = (events[e.event] || 0) + 1; if (e.event === "ended") ended = e; }
}
if (!ended) { for (let k = 1; k <= 400 && !ended; k++) { const out = rec.frame(lastT + k * 16, ram); if (out && JSON.parse(out).event === "ended") ended = JSON.parse(out); } }
if (!ended) ended = JSON.parse(rec.end("stopped"));
console.log(`${n} samples fed in ${((Date.now() - t0) / 1000).toFixed(1)} s (${((Date.now() - t0) / n).toFixed(2)} ms each); events`, events, "ended:", ended.why, ended.name, ended.score, ended.seconds + " s");
check(ended.keep, "the recording is kept");
// the recording it wrote against the one fed: the same samples, the same time stamps
const mine = zlib.gunzipSync(Buffer.from(py.FS.readFile(`/h/captures/${ended.name}/fast.bin.gz`)));
check(mine.length === n * size, `it kept ${mine.length / size} samples of ${n}`);
// (its clock starts at its first sample: the time stamps are the recording's less a constant)
let same = mine.length === n * size; const shift = n ? fast.readBigInt64LE(0) - mine.readBigInt64LE(0) : 0n;
for (let i = 0; same && i < n; i++) {
  const at = i * size;
  same = fast.readBigInt64LE(at) - mine.readBigInt64LE(at) === shift && mine.subarray(at + 8, at + size).equals(fast.subarray(at + 8, at + size));
}
check(same, `its fast.bin is the recording's, sample for sample (time stamps ${shift} ms apart throughout)`);
t0 = Date.now();
const done = JSON.parse(rec.convert());
console.log(`converted in ${((Date.now() - t0) / 1000).toFixed(1)} s; Python's memory ${(py._module.HEAPU8.length / 1048576).toFixed(0)} MB`, done.event, done.error || done.title);
check(done.event === "converted", "converted");
if (done.event === "converted") {
  const page = Buffer.from(py.FS.readFile(done.page)), zip = Buffer.from(py.FS.readFile(done.zip));
  check(page.includes("window.NHL94_PACKED") && page.length > 1e6, `the game page is ${(page.length / 1048576).toFixed(1)} MB with the game packed in`);
  const packed = JSON.parse(page.toString("utf8").match(/window\.NHL94_PACKED = (\{.*?\});/s)[1]);
  const m = JSON.parse(zlib.gunzipSync(Buffer.from(packed.match, "base64")).toString("utf8"));
  check(!!packed.sprites, "the ROM's sprites are packed in");
  check(zip.length > mine.length / 50, `the recording's zip is ${(zip.length / 1048576).toFixed(1)} MB`);
  if (matchFile) {
    const text = fs.readFileSync(matchFile, "utf8");
    const want = JSON.parse(text.slice(text.indexOf("{"), text.lastIndexOf("}") + 1));
    const keys = [...new Set([...Object.keys(want), ...Object.keys(m)])].filter(k => k !== "name");
    const diff = keys.filter(k => JSON.stringify(want[k]) !== JSON.stringify(m[k]));
    check(diff.length === 0, `the match equals ${path.basename(matchFile)} in all ${keys.length} parts` + (diff.length ? ": differs in " + diff.join(", ") : ""));
  }
  if (process.env.WEBREC_OUT) fs.writeFileSync(path.join(process.env.WEBREC_OUT, "match.json"), JSON.stringify(m));
  if (process.env.WEBREC_OUT) { fs.writeFileSync(path.join(process.env.WEBREC_OUT, "game.html"), page); fs.writeFileSync(path.join(process.env.WEBREC_OUT, "recording.zip"), zip); }
  // playing the zip back: the same match again
  rec.clear(JSON.stringify(done.clear));
  const back = JSON.parse(rec.play_back(new Uint8Array(zip)));
  check(back.event === "converted" && back.title === done.title, "the zip played back: " + (back.error || back.title));
}
console.log(fail ? `FAIL (${fail})` : "PASS");
process.exit(fail ? 1 : 0);
