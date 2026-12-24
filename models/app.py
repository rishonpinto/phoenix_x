import os
import random
import threading
import time
import uuid
from collections import OrderedDict

import numpy as np
from flask import Flask, request, jsonify, Response, g

from fire import spread_rate_kmh
from grid import build_chunk_index
from pipeline import run_fire_report
from spread import spread_step, frp_for_hours

app = Flask(__name__)

# Map size in chunks (each chunk is 64x64 pixels). 4 means a 256x256 map.
MAP_CHUNKS = int(os.getenv("MAP_CHUNKS", "4"))
PIXELS = MAP_CHUNKS * 64
MAX_SESSIONS = int(os.getenv("MAX_SESSIONS", "200"))
SESSION_TTL = int(os.getenv("SESSION_TTL_SECONDS", str(2 * 3600)))
MAX_HOURS = 40
ROWS = COLS = MAP_CHUNKS
WINDS = ("N", "S", "E", "W")

# Demo data: replace with real rasters (habitat, fire detections) later
HABITAT = np.random.default_rng(0).integers(0, 4, size=(PIXELS, PIXELS))
BASE_FRP = np.zeros((PIXELS, PIXELS))
BASE_FRP[100:110, 100:110] = 120.0
GRID_COORDS = {(r, c): (37.0 + r * 0.05, -120.3 + c * 0.05)
               for r in range(ROWS) for c in range(COLS)}

LOCK = threading.Lock()
SESSIONS = OrderedDict()   # one entry per visitor, keyed by a cookie id


def new_session():
    return {"chunks": build_chunk_index(BASE_FRP, HABITAT), "burning": {}, "hour": 0,
            "rate": 3.0, "wind": "E", "wind_kmh": 25.0, "slope": 12.0,
            "moisture": 8.0, "rng": random.Random(), "last": time.time()}


def prune():
    """Drop visitors who have been idle too long, or the oldest if there are too many."""
    now = time.time()
    while SESSIONS:
        oldest = next(iter(SESSIONS.values()))
        if len(SESSIONS) > MAX_SESSIONS or now - oldest["last"] > SESSION_TTL:
            SESSIONS.popitem(last=False)
        else:
            break


@app.before_request
def load_session():
    with LOCK:
        prune()
        sid = request.cookies.get("sid")
        if sid not in SESSIONS:
            sid = uuid.uuid4().hex
            SESSIONS[sid] = new_session()
            g.new_sid = sid
        SESSIONS[sid]["last"] = time.time()
        SESSIONS.move_to_end(sid)
        g.sid = sid
        g.s = SESSIONS[sid]


@app.after_request
def save_cookie(resp):
    if hasattr(g, "new_sid"):
        resp.set_cookie("sid", g.new_sid, max_age=SESSION_TTL,
                        httponly=True, samesite="Lax")
    return resp


def cell_color(frp):
    if frp >= 150:
        return "#8b0000"
    if frp >= 50:
        return "#ff3333"
    if frp >= 10:
        return "#ff6666"
    if frp > 0:
        return "#ffcccc"
    return "#f5f5f5"


def mark_burning(s):
    for (r, c), hours in s["burning"].items():
        info = s["chunks"][(r, c)]
        info["max_frp"] = frp_for_hours(hours)
        info["fire_pixels"] = max(info["fire_pixels"], 1)


def sim_state(s, new=(), alerts=0):
    return {
        "hour": s["hour"],
        "rate_kmh": round(s["rate"], 2),
        "burning": [list(k) for k in s["burning"]],
        "new": [list(k) for k in new],
        "alerts_sent": alerts,
        "colors": {f"{r},{c}": cell_color(info["max_frp"])
                   for (r, c), info in s["chunks"].items()},
        "done": s["hour"] >= MAX_HOURS,
    }


def number(data, key, default, low, high):
    value = float(data.get(key, default))
    if not low <= value <= high:
        raise ValueError(f"{key} must be between {low} and {high}")
    return value


PAGE = """<!doctype html>
<html><head><meta charset="utf-8"><title>Wildfire map</title>
<style>
body { font: 14px sans-serif; margin: 20px; display: flex; gap: 40px; flex-wrap: wrap; }
.grid { display: grid; gap: 3px; }
.cell { width: 90px; height: 60px; border: 1px solid #999; display: flex;
        align-items: center; justify-content: center; cursor: pointer; font-size: 12px; }
.cell.sel { outline: 3px solid #000; }
form { display: grid; grid-template-columns: 170px 120px; gap: 6px; align-items: center; }
input, select { padding: 4px; }
button { padding: 6px 14px; margin: 4px 4px 4px 0; cursor: pointer; }
pre { background: #111; color: #0f0; padding: 10px; max-width: 560px;
      white-space: pre-wrap; min-height: 60px; }
.box { border: 1px solid #ccc; padding: 12px; margin-top: 12px; max-width: 560px; }
.box label { display: inline-block; margin: 4px 12px 4px 0; }
</style></head>
<body>
<div>
  <h2>Wildfire grid</h2>
  <p>Click a chunk to select it. Your simulation is private to your browser.</p>
  <div class="grid" style="grid-template-columns: repeat(__COLS__, 90px)">__CELLS__</div>
  <button onclick="resetFires()">Reset my map</button>

  <div class="box">
    <h3>Fire spread simulation</h3>
    <div>
      <label>Wind speed (km/h) <input id="wind_kmh" value="25" style="width:70px"></label>
      <label>Wind from <select id="wind"><option>N</option><option>S</option><option selected>E</option><option>W</option></select></label>
    </div>
    <div>
      <label>Slope (degrees) <input id="slope" value="12" style="width:70px"></label>
      <label>Fuel moisture (%) <input id="moisture" value="8" style="width:70px"></label>
      <label>Base spread (km/h) <input id="base" value="1.5" style="width:70px"></label>
    </div>
    <div>
      <button onclick="simStart()">Start at selected chunk</button>
      <button onclick="simStep()">Step 1 hour</button>
      <button id="autoBtn" onclick="toggleAuto()">Auto-run</button>
    </div>
    <p id="simStatus">Not started. Select a chunk, then press Start.</p>
  </div>
</div>
<div>
  <h2>Send fire report</h2>
  <form id="f">
    <label>Chunk row</label><input name="row" id="row" type="number" value="1" min="0">
    <label>Chunk column</label><input name="col" id="col" type="number" value="1" min="0">
    <label>Latitude</label><input name="lat" value="37.10" step="any">
    <label>Longitude</label><input name="lon" value="-120.20" step="any">
    <label>Fire power (MW)</label><input name="frp_mw" value="120" step="any">
    <label>Wind (km/h)</label><input name="wind_kmh" value="25" step="any">
    <label>Slope (degrees)</label><input name="slope_deg" value="12" step="any">
    <label>Fuel moisture (%)</label><input name="moisture_pct" value="8" step="any">
    <label>Base spread (km/h)</label><input name="base_rate_kmh" value="1.5" step="any">
  </form>
  <button form="f" type="submit">Send report</button>
  <h3>Result</h3>
  <pre id="out">Nothing sent yet.</pre>
</div>
<script>
const cells = document.querySelectorAll('.cell');
const rowIn = document.getElementById('row');
const colIn = document.getElementById('col');
const statusEl = document.getElementById('simStatus');
let timer = null;

cells.forEach(el => el.onclick = () => {
  rowIn.value = el.dataset.r;
  colIn.value = el.dataset.c;
  cells.forEach(x => x.classList.remove('sel'));
  el.classList.add('sel');
});

function applyColors(colors) {
  cells.forEach(el => {
    const k = el.dataset.r + ',' + el.dataset.c;
    if (colors[k]) el.style.background = colors[k];
  });
}

async function post(url, body) {
  const r = await fetch(url, {method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(body || {})});
  return {ok: r.ok, data: await r.json()};
}

document.getElementById('f').onsubmit = async (e) => {
  e.preventDefault();
  const fd = new FormData(e.target);
  const num = k => parseFloat(fd.get(k));
  const body = {
    lat: num('lat'), lon: num('lon'), frp_mw: num('frp_mw'),
    wind_kmh: num('wind_kmh'), slope_deg: num('slope_deg'),
    moisture_pct: num('moisture_pct'), base_rate_kmh: num('base_rate_kmh'),
    grid_key: [parseInt(fd.get('row')), parseInt(fd.get('col'))]
  };
  const {ok, data} = await post('/fire-report', body);
  document.getElementById('out').textContent = JSON.stringify(data, null, 2);
  if (ok) {
    const cell = document.querySelector(`.cell[data-r="${body.grid_key[0]}"][data-c="${body.grid_key[1]}"]`);
    if (cell) cell.style.background = data.color;
  }
};

async function simStart() {
  const v = id => document.getElementById(id).value;
  const body = {row: +rowIn.value, col: +colIn.value,
                wind_kmh: parseFloat(v('wind_kmh')), wind: v('wind'),
                slope_deg: parseFloat(v('slope')), moisture_pct: parseFloat(v('moisture')),
                base_rate_kmh: parseFloat(v('base'))};
  const {ok, data} = await post('/sim/start', body);
  if (!ok) { statusEl.textContent = data.error; return; }
  applyColors(data.colors);
  statusEl.textContent = `Fire started at ${body.row},${body.col}. Spread rate ${data.rate_kmh} km/h.`;
}

async function simStep() {
  const {ok, data} = await post('/sim/step');
  if (!ok) { statusEl.textContent = data.error; stopAuto(); return; }
  applyColors(data.colors);
  const newText = data.new.length ? data.new.map(c => `${c[0]},${c[1]}`).join(' ') : 'none';
  statusEl.textContent = `Hour ${data.hour}: ${data.burning.length} chunks burning. ` +
                         `New: ${newText}. Alerts sent: ${data.alerts_sent}.`;
  if (data.done) { statusEl.textContent += ' Stopped at the hour limit.'; stopAuto(); }
}

function stopAuto() {
  if (timer) clearInterval(timer);
  timer = null;
  document.getElementById('autoBtn').textContent = 'Auto-run';
}

function toggleAuto() {
  if (timer) { stopAuto(); return; }
  document.getElementById('autoBtn').textContent = 'Stop auto-run';
  timer = setInterval(simStep, 1000);
}

async function resetFires() {
  stopAuto();
  await post('/reset');
  location.reload();
}
</script>
</body></html>
"""


@app.get("/")
def home():
    return jsonify({"status": "running", "pages": ["/map", "/grid"],
                    "api": ["POST /fire-report", "POST /sim/start",
                            "POST /sim/step", "GET /sim/state", "POST /reset"]})


@app.get("/grid")
def grid():
    return jsonify({f"{r},{c}": info for (r, c), info in g.s["chunks"].items()})


@app.get("/map")
def map_view():
    cells = []
    for (r, c), info in sorted(g.s["chunks"].items()):
        species = ", ".join(info["species"]) or "none"
        tip = f"chunk {r},{c} | fire pixels: {info['fire_pixels']} | species: {species}"
        cells.append(
            f'<div class="cell" data-r="{r}" data-c="{c}" title="{tip}" '
            f'style="background:{cell_color(info["max_frp"])}">{r},{c}</div>')
    html = PAGE.replace("__COLS__", str(COLS)).replace("__CELLS__", "".join(cells))
    return Response(html, mimetype="text/html")


@app.post("/fire-report")
def fire_report():
    report = request.get_json(silent=True)
    if not isinstance(report, dict):
        return jsonify({"error": "send a JSON object in the request body"}), 400
    required = {"lat", "lon", "frp_mw", "wind_kmh", "slope_deg",
                "moisture_pct", "base_rate_kmh", "grid_key"}
    missing = required - set(report)
    if missing:
        return jsonify({"error": f"missing fields: {sorted(missing)}"}), 400
    try:
        report["grid_key"] = tuple(int(v) for v in report["grid_key"])
    except (TypeError, ValueError):
        return jsonify({"error": "grid_key must be [row, column]"}), 400
    if report["grid_key"] not in g.s["chunks"]:
        return jsonify({"error": f"chunk {report['grid_key']} does not exist"}), 400

    with LOCK:
        result = run_fire_report(report, g.s["chunks"], GRID_COORDS)
        info = g.s["chunks"][report["grid_key"]]
        info["max_frp"] = max(info["max_frp"], float(report["frp_mw"]))
        info["fire_pixels"] = max(info["fire_pixels"], 1)
    return jsonify(result)


@app.post("/sim/start")
def sim_start():
    data = request.get_json(silent=True) or {}
    try:
        cell = (int(data.get("row", 1)), int(data.get("col", 1)))
        wind = str(data.get("wind", "E")).upper()
        wind_kmh = number(data, "wind_kmh", 25, 0, 150)
        slope = number(data, "slope_deg", 12, 0, 60)
        moisture = number(data, "moisture_pct", 8, 0, 100)
        base = number(data, "base_rate_kmh", 1.5, 0.1, 10)
    except (TypeError, ValueError) as e:
        return jsonify({"error": str(e)}), 400
    if cell not in GRID_COORDS:
        return jsonify({"error": f"chunk {cell} does not exist"}), 400
    if wind not in WINDS:
        return jsonify({"error": "wind must be N, S, E or W"}), 400

    rate = spread_rate_kmh(base, wind_kmh, slope, moisture)
    with LOCK:
        s = g.s
        s["chunks"] = build_chunk_index(BASE_FRP, HABITAT)
        s.update(burning={cell: 0}, hour=0, rate=rate, wind=wind, wind_kmh=wind_kmh,
                 slope=slope, moisture=moisture, base=base, rng=random.Random())
        mark_burning(s)
        return jsonify(sim_state(s, new=[cell]))


@app.post("/sim/step")
def sim_step():
    with LOCK:
        s = g.s
        if not s["burning"]:
            return jsonify({"error": "no fire running. Press Start first."}), 400
        if s["hour"] >= MAX_HOURS:
            return jsonify(sim_state(s))

        s["hour"] += 1
        for cell in s["burning"]:
            s["burning"][cell] += 1
        newly = spread_step(s["burning"], ROWS, COLS, s["rate"], s["wind"], s["rng"])
        for cell in newly:
            s["burning"][cell] = 0
        mark_burning(s)

        alerts = 0
        for cell in newly:
            lat, lon = GRID_COORDS[cell]
            report = {"lat": lat, "lon": lon, "frp_mw": frp_for_hours(0),
                      "wind_kmh": s["wind_kmh"], "slope_deg": s["slope"],
                      "moisture_pct": s["moisture"], "base_rate_kmh": s["base"],
                      "grid_key": cell}
            alerts += len(run_fire_report(report, s["chunks"], GRID_COORDS)["dispatch"])
        return jsonify(sim_state(s, new=newly, alerts=alerts))


@app.get("/sim/state")
def sim_get():
    return jsonify(sim_state(g.s))


@app.post("/reset")
def reset():
    with LOCK:
        SESSIONS[g.sid] = new_session()
    return jsonify({"status": "reset your map"})


if __name__ == "__main__":
    print("Open http://127.0.0.1:5000/map in your browser")
    app.run(host="127.0.0.1", port=5000, debug=False)
