"""Self-contained HTML canvas viewer for recorded CA runs.

Generations are embedded as JSON.  To keep files small each frame stores only
the cells that changed since the previous frame: a run of variable-length
base-32 gap tokens (index distance to the next changed cell), followed by the
new state for multi-state rules as the character ``chr(48 + state)``, so
up to 64 states fit (two-state rules simply toggle).
"""

import json

__all__ = ["encode_frames", "decode_frames", "build_viewer", "write_viewer"]

# continuation digits and terminal digits of the base-32 varint
_CONT = "abcdefghijklmnopqrstuvwxyz6789+/"
_TERM = "ABCDEFGHIJKLMNOPQRSTUVWXYZ012345"


def _varint(v):
    digits = []
    while True:
        digits.append(v & 31)
        v >>= 5
        if not v:
            break
    digits.reverse()
    return "".join(_CONT[d] for d in digits[:-1]) + _TERM[digits[-1]]


def encode_frames(frames, states=2):
    """Encode a list of equally sized grids as delta strings."""
    if not frames:
        return []
    n = len(frames[0].cells)
    prev = bytearray(n)
    out = []
    multi = states > 2
    for g in frames:
        cur = g.cells
        parts = []
        last = -1
        for i in range(n):
            if cur[i] != prev[i]:
                parts.append(_varint(i - last - 1))
                if multi:
                    parts.append(chr(48 + cur[i]))
                last = i
        out.append("".join(parts))
        prev = cur
    return out


def decode_frames(encoded, n, states=2):
    """Inverse of :func:`encode_frames` (returns bytearrays); used by tests."""
    cont = dict((c, i) for i, c in enumerate(_CONT))
    term = dict((c, i) for i, c in enumerate(_TERM))
    multi = states > 2
    cur = bytearray(n)
    result = []
    for s in encoded:
        cur = bytearray(cur)
        pos = -1
        i = 0
        while i < len(s):
            v = 0
            while True:
                ch = s[i]
                i += 1
                if ch in cont:
                    v = v * 32 + cont[ch]
                else:
                    v = v * 32 + term[ch]
                    break
            pos += v + 1
            if multi:
                cur[pos] = ord(s[i]) - 48
                i += 1
            else:
                cur[pos] ^= 1
        result.append(cur)
    return result


def _sim_payload(sim):
    rule = sim["rule"]
    frames = sim["frames"]
    g0 = frames[0]
    return {
        "id": sim.get("id", "sim"),
        "title": sim.get("title", rule.name),
        "description": sim.get("description", ""),
        "rule": rule.notation,
        "ruleName": rule.name,
        "states": rule.states,
        "palette": list(rule.palette),
        "stateNames": list(rule.state_names),
        "width": g0.width,
        "height": g0.height,
        "wrap": g0.wrap,
        "population": [f.population() for f in frames],
        "frames": encode_frames(frames, rule.states),
        "census": sim.get("census") or [],
    }


def build_viewer(sims, title="automata-lab viewer"):
    """Return the viewer HTML for a list of simulation dicts.

    Each dict needs ``rule`` and ``frames`` (list of Grid); optional keys are
    ``id``, ``title``, ``description`` and ``census`` (list of [label, count]).
    """
    payload = {"title": title, "sims": [_sim_payload(s) for s in sims],
               "cont": _CONT, "term": _TERM}
    data = json.dumps(payload, separators=(",", ":")).replace("</", "<\\/")
    return _HTML.replace("__TITLE__", _esc(title)).replace("__DATA__", data)


def write_viewer(path, sims, title="automata-lab viewer"):
    html = build_viewer(sims, title)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(html)
    return len(html.encode("utf-8"))


def _esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
:root { --bg:#0d1117; --panel:#161b22; --line:#30363d; --text:#e6edf3; --muted:#8b949e; --accent:#7ee787; }
* { box-sizing:border-box; }
body { margin:0; background:var(--bg); color:var(--text); font:14px/1.45 -apple-system, "Segoe UI", Helvetica, Arial, sans-serif; }
header { padding:14px 22px; border-bottom:1px solid var(--line); display:flex; gap:18px; align-items:baseline; flex-wrap:wrap; }
header h1 { font-size:18px; margin:0; }
header .sub { color:var(--muted); }
main { display:grid; grid-template-columns:minmax(0,1fr) 320px; gap:18px; padding:18px 22px; }
@media (max-width: 900px) { main { grid-template-columns:1fr; } }
.stage { background:var(--panel); border:1px solid var(--line); border-radius:8px; padding:12px; }
#wrap { overflow:auto; max-height:72vh; }
canvas#board { display:block; margin:0 auto; image-rendering:pixelated; background:#000; }
#wrap.fit canvas#board { max-width:100%; }
.controls { display:flex; flex-wrap:wrap; gap:8px; align-items:center; margin-top:12px; }
button, select { background:#21262d; color:var(--text); border:1px solid var(--line); border-radius:6px; padding:6px 11px; font:inherit; cursor:pointer; }
button:hover, select:hover { border-color:var(--muted); }
button.primary { background:#238636; border-color:#2ea043; }
input[type=range] { accent-color:var(--accent); }
#scrub { flex:1; min-width:160px; }
aside .card { background:var(--panel); border:1px solid var(--line); border-radius:8px; padding:12px 14px; margin-bottom:14px; }
aside h2 { font-size:13px; text-transform:uppercase; letter-spacing:.06em; color:var(--muted); margin:0 0 8px; }
.stat { display:flex; justify-content:space-between; padding:2px 0; }
.stat b { font-variant-numeric:tabular-nums; }
.legend div { display:flex; align-items:center; gap:8px; padding:2px 0; }
.swatch { width:14px; height:14px; border-radius:3px; border:1px solid var(--line); }
table { width:100%; border-collapse:collapse; }
td { padding:3px 2px; border-bottom:1px solid #21262d; }
td.n { text-align:right; font-variant-numeric:tabular-nums; }
#spark { width:100%; height:70px; display:block; }
.desc { color:var(--muted); margin:0; }
kbd { background:#21262d; border:1px solid var(--line); border-radius:4px; padding:0 4px; font-size:12px; }
</style>
</head>
<body>
<header>
  <h1>__TITLE__</h1>
  <span class="sub">recorded generations &middot; canvas playback</span>
  <select id="sim" aria-label="simulation"></select>
</header>
<main>
  <section class="stage">
    <div id="wrap" class="fit"><canvas id="board"></canvas></div>
    <div class="controls">
      <button id="play" class="primary">&#9654; Play</button>
      <button id="back" title="step back">&#9664;&#9664;</button>
      <button id="fwd" title="step forward">&#9654;&#9654;</button>
      <button id="restart" title="restart">&#8634;</button>
      <button id="png" title="save the current frame as PNG">PNG</button>
      <input id="scrub" type="range" min="0" value="0" aria-label="generation">
      <label>speed <input id="speed" type="range" min="1" max="60" value="15"></label>
      <span id="fps"></span>
      <label>zoom <select id="zoom" aria-label="zoom">
        <option value="0">fit</option><option value="1">1x</option><option value="2">2x</option>
        <option value="4">4x</option><option value="8">8x</option><option value="16">16x</option>
      </select></label>
    </div>
    <p class="desc" style="margin-top:10px">Keys: <kbd>space</kbd> play/pause, <kbd>&larr;</kbd>/<kbd>&rarr;</kbd> step, <kbd>Home</kbd> restart, <kbd>+</kbd>/<kbd>-</kbd> zoom (scroll to pan).</p>
  </section>
  <aside>
    <div class="card">
      <h2>Run</h2>
      <p class="desc" id="desc"></p>
      <div class="stat"><span>Rule</span><b id="rule"></b></div>
      <div class="stat"><span>Grid</span><b id="dims"></b></div>
      <div class="stat"><span>Generation</span><b id="gen"></b></div>
      <div class="stat"><span>Population</span><b id="pop"></b></div>
    </div>
    <div class="card"><h2>Population</h2><canvas id="spark"></canvas></div>
    <div class="card legend"><h2>Legend</h2><div id="legend"></div></div>
    <div class="card" id="censusCard"><h2>Census of final debris</h2><table id="census"></table></div>
  </aside>
</main>
<script>
const DATA = __DATA__;
(function () {
  const CONT = {}, TERM = {};
  for (let i = 0; i < 32; i++) { CONT[DATA.cont[i]] = i; TERM[DATA.term[i]] = i; }
  const $ = (id) => document.getElementById(id);
  const board = $("board"), ctx = board.getContext("2d");
  let sim = null, frames = [], gen = 0, playing = false, timer = null, img = null, rgb = [];

  function decode(s) {
    const n = s.width * s.height, multi = s.states > 2, out = [];
    let cur = new Uint8Array(n);
    for (const str of s.frames) {
      cur = cur.slice();
      let pos = -1, i = 0;
      while (i < str.length) {
        let v = 0;
        for (;;) {
          const ch = str[i++];
          if (ch in CONT) { v = v * 32 + CONT[ch]; } else { v = v * 32 + TERM[ch]; break; }
        }
        pos += v + 1;
        if (multi) { cur[pos] = str.charCodeAt(i++) - 48; } else { cur[pos] ^= 1; }
      }
      out.push(cur);
    }
    return out;
  }
  function hex(c) { return [parseInt(c.slice(1,3),16), parseInt(c.slice(3,5),16), parseInt(c.slice(5,7),16)]; }

  function load(idx) {
    stop();
    sim = DATA.sims[idx];
    frames = decode(sim);
    rgb = sim.palette.map(hex);
    board.width = sim.width; board.height = sim.height;
    applyZoom();
    img = ctx.createImageData(sim.width, sim.height);
    $("scrub").max = frames.length - 1;
    $("rule").textContent = sim.ruleName + (sim.ruleName !== sim.rule ? " (" + sim.rule + ")" : "");
    $("dims").textContent = sim.width + " x " + sim.height + (sim.wrap ? " torus" : " bounded");
    $("desc").textContent = sim.description;
    $("legend").innerHTML = sim.stateNames.map((name, i) =>
      '<div><span class="swatch" style="background:' + sim.palette[i] + '"></span>' + i + ' &middot; ' + name + '</div>').join("");
    const card = $("censusCard");
    if (sim.census.length) {
      card.style.display = "";
      $("census").innerHTML = sim.census.map(r => "<tr><td>" + r[0] + '</td><td class="n">' + r[1] + "</td></tr>").join("");
    } else { card.style.display = "none"; }
    gen = 0; draw();
  }

  function applyZoom() {
    // "fit" picks the largest whole-pixel scale that fits; a fixed zoom may
    // overflow, and the wrapper then scrolls so the board can be panned
    const z = +$("zoom").value;
    const scale = z || Math.max(1, Math.floor(Math.min(820 / sim.width, 620 / sim.height)));
    $("wrap").className = z ? "" : "fit";
    board.style.width = (sim.width * scale) + "px";
    board.style.height = (sim.height * scale) + "px";
  }

  function zoomBy(d) {
    const z = $("zoom"), i = Math.min(z.options.length - 1, Math.max(0, z.selectedIndex + d));
    z.selectedIndex = i; applyZoom();
  }

  function savePNG() {
    // copy the frame at the on-screen scale with crisp pixels, then download it
    const scale = Math.max(1, Math.round(parseFloat(board.style.width) / sim.width));
    const out = document.createElement("canvas");
    out.width = sim.width * scale; out.height = sim.height * scale;
    const o = out.getContext("2d");
    o.imageSmoothingEnabled = false;
    o.drawImage(board, 0, 0, out.width, out.height);
    const a = document.createElement("a");
    a.download = sim.id + "-gen" + gen + ".png";
    a.href = out.toDataURL("image/png");
    a.click();
    return a;
  }

  function draw() {
    const cells = frames[gen], d = img.data;
    for (let i = 0, j = 0; i < cells.length; i++, j += 4) {
      const c = rgb[cells[i]]; d[j] = c[0]; d[j+1] = c[1]; d[j+2] = c[2]; d[j+3] = 255;
    }
    ctx.putImageData(img, 0, 0);
    $("gen").textContent = gen + " / " + (frames.length - 1);
    $("pop").textContent = sim.population[gen];
    $("scrub").value = gen;
    spark();
  }

  function spark() {
    const c = $("spark"), w = c.clientWidth || 280, h = 70;
    if (c.width !== w) c.width = w;
    c.height = h;
    const g = c.getContext("2d"), p = sim.population, max = Math.max(1, ...p);
    g.clearRect(0, 0, w, h);
    g.strokeStyle = "#30363d"; g.beginPath(); g.moveTo(0, h - 0.5); g.lineTo(w, h - 0.5); g.stroke();
    g.strokeStyle = "#7ee787"; g.lineWidth = 1.5; g.beginPath();
    for (let i = 0; i < p.length; i++) {
      const x = i / Math.max(1, p.length - 1) * (w - 2) + 1, y = h - 3 - p[i] / max * (h - 8);
      if (i) g.lineTo(x, y); else g.moveTo(x, y);
    }
    g.stroke();
    const x = gen / Math.max(1, p.length - 1) * (w - 2) + 1;
    g.strokeStyle = "#f0f6fc"; g.lineWidth = 1; g.beginPath(); g.moveTo(x, 0); g.lineTo(x, h); g.stroke();
    g.fillStyle = "#8b949e"; g.font = "11px sans-serif"; g.fillText("max " + max, 4, 11);
  }

  function tick() { if (gen < frames.length - 1) { gen++; draw(); } else { stop(); } }
  function play() {
    if (gen >= frames.length - 1) gen = 0;
    playing = true; $("play").innerHTML = "&#10074;&#10074; Pause";
    timer = setInterval(tick, 1000 / +$("speed").value);
  }
  function stop() { playing = false; clearInterval(timer); $("play").innerHTML = "&#9654; Play"; }
  function toggle() { playing ? stop() : play(); }
  function stepBy(d) { stop(); gen = Math.min(frames.length - 1, Math.max(0, gen + d)); draw(); }

  $("play").onclick = toggle;
  $("back").onclick = () => stepBy(-1);
  $("fwd").onclick = () => stepBy(1);
  $("png").onclick = () => { stop(); savePNG(); };
  $("restart").onclick = () => { stop(); gen = 0; draw(); };
  $("scrub").oninput = (e) => { stop(); gen = +e.target.value; draw(); };
  $("speed").oninput = (e) => { $("fps").textContent = e.target.value + " gen/s"; if (playing) { stop(); play(); } };
  $("fps").textContent = $("speed").value + " gen/s";
  document.addEventListener("keydown", (e) => {
    if (e.target.tagName === "SELECT") return;
    if (e.key === "+" || e.key === "=" || e.key === "-") { zoomBy(e.key === "-" ? -1 : 1); return; }
    // a focused slider already moves itself on arrows/Home and fires oninput;
    // handling the key here as well used to step two generations per press
    if (e.target.tagName === "INPUT" && e.code !== "Space") return;
    if (e.code === "Space") { e.preventDefault(); toggle(); }
    else if (e.code === "ArrowRight") stepBy(1);
    else if (e.code === "ArrowLeft") stepBy(-1);
    else if (e.code === "Home") stepBy(-1e9);
  });
  const sel = $("sim");
  DATA.sims.forEach((s, i) => { const o = document.createElement("option"); o.value = i; o.textContent = s.title; sel.appendChild(o); });
  sel.onchange = () => load(+sel.value);
  $("zoom").onchange = () => sim && applyZoom();
  window.addEventListener("resize", () => sim && spark());
  load(0);
})();
</script>
</body>
</html>
"""
