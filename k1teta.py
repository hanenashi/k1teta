# k1_quickview.py
# Pixel/Pydroid-friendly Pentax K-1 QuickView (local web app + proxy) WITH Connection Helper.
#
# Steps:
# 1) Connect phone to K-1 Wi-Fi
# 2) Run in Pydroid: python k1_quickview.py
# 3) Open in Chrome: http://127.0.0.1:8787/

from __future__ import annotations

import json
import mimetypes
import re
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

import requests

DEFAULT_CAMERA_IP = "192.168.0.1"
PORT = 8787

HTML = r"""<!doctype html>
<html>
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width,initial-scale=1"/>
  <title>K-1 QuickView (Phone)</title>
  <style>
    body{font-family:system-ui,Segoe UI,Roboto,Arial,sans-serif;margin:0;background:#111;color:#ddd}
    header{position:sticky;top:0;background:#181818;padding:10px;border-bottom:1px solid #2a2a2a;display:flex;gap:8px;align-items:center;flex-wrap:wrap;z-index:5}
    input,select,button{background:#222;color:#ddd;border:1px solid #333;border-radius:10px;padding:8px}
    button{cursor:pointer}
    #status{opacity:.75}
    #wrap{display:grid;grid-template-columns:1fr;gap:10px}
    #helper{background:#151515;border-top:1px solid #2a2a2a;border-bottom:1px solid #2a2a2a;padding:10px}
    #helper h3{margin:0 0 8px 0;font-size:14px}
    #helper .row{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:8px}
    #helper .tips{font-size:12px;opacity:.85;line-height:1.35}
    #log{width:100%;min-height:120px;max-height:220px;overflow:auto;white-space:pre-wrap;background:#0f0f0f;border:1px solid #2a2a2a;border-radius:12px;padding:8px;font-family:ui-monospace,Consolas,monospace;font-size:12px}
    #grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(120px,1fr));gap:10px;padding:10px}
    .tile{background:#181818;border:1px solid #2a2a2a;border-radius:12px;overflow:hidden}
    .tile img{width:100%;height:120px;object-fit:cover;display:block}
    .cap{padding:6px 8px;font-size:11px;opacity:.85;word-break:break-all}
    #viewer{position:fixed;inset:0;background:rgba(0,0,0,.92);display:none;align-items:center;justify-content:center;flex-direction:column;gap:10px;z-index:10}
    #viewer img{max-width:96vw;max-height:84vh;border-radius:12px;border:1px solid #333}
    #viewer .bar{display:flex;gap:10px;align-items:center;flex-wrap:wrap;justify-content:center}
    .ok{opacity:.95}
    .bad{opacity:.95}
  </style>
</head>
<body>
<header>
  <strong>K-1 QuickView</strong>
  <label>IP <input id="ip" value="192.168.0.1" size="12"/></label>
  <label>Card
    <select id="sd">
      <option value="1">sd1</option>
      <option value="2" selected>sd2</option>
    </select>
  </label>
  <label>Limit
    <select id="limit">
      <option value="50">50</option>
      <option value="100" selected>100</option>
      <option value="200">200</option>
      <option value="0">All (slow)</option>
    </select>
  </label>
  <button id="btnRefresh">Refresh Grid</button>
  <label style="opacity:.85">Auto <input id="auto" type="checkbox"/></label>
  <span id="status"></span>
</header>

<div id="wrap">
  <div id="helper">
    <h3>Connection Helper / Tester</h3>

    <div class="row">
      <button id="btnPing">Ping</button>
      <button id="btnProps">Props</button>
      <button id="btnLatest">Latest info</button>
      <button id="btnRawList">Raw /v1/photos</button>
      <button id="btnTestJpg">Test JPEG download</button>
      <button id="btnClearLog">Clear log</button>
    </div>

    <div class="tips">
      Android survival tips:
      <ul>
        <li>After connecting to K-1 Wi-Fi (no internet), Android may try to switch away. Tap “Stay connected” / “Use this network”.</li>
        <li>If you see weird failures, temporarily disable VPN / Private DNS.</li>
        <li>If API calls work but images don’t, the camera may be busy; exit playback/liveview on camera and retry.</li>
      </ul>
    </div>

    <div id="log"></div>
  </div>

  <div id="grid"></div>
</div>

<div id="viewer" tabindex="0">
  <div class="bar">
    <button id="close">Close</button>
    <button id="prev">Prev</button>
    <button id="next">Next</button>
    <span id="vinfo" style="opacity:.85"></span>
  </div>
  <img id="big" alt=""/>
</div>

<script>
let items = [];
let idx = 0;
let timer = null;

const el = (id)=>document.getElementById(id);
const status = (t)=>el("status").textContent = t;

function logLine(s){
  const box = el("log");
  const ts = new Date().toLocaleTimeString();
  box.textContent += `[${ts}] ${s}\n`;
  box.scrollTop = box.scrollHeight;
}

function apiUrl(path){
  const ip = el("ip").value.trim();
  const sd = el("sd").value;
  const limit = el("limit").value;
  return `${path}?ip=${encodeURIComponent(ip)}&sd=${encodeURIComponent(sd)}&limit=${encodeURIComponent(limit)}`;
}

async function callJson(path){
  const url = apiUrl(path);
  logLine(`GET ${url}`);
  const r = await fetch(url);
  const txt = await r.text();
  if(!r.ok){
    logLine(`FAIL ${r.status}: ${txt}`);
    throw new Error(txt || `HTTP ${r.status}`);
  }
  try{
    return JSON.parse(txt);
  }catch{
    // Some endpoints return plain text; wrap it.
    return { raw: txt };
  }
}

async function refreshGrid(){
  status("Loading list...");
  try{
    const j = await callJson("/api/list");
    items = j.items || [];
    status(`OK: ${items.length} JPEG(s)`);
    logLine(`Grid: ${items.length} JPEG(s)`);
    renderGrid();
  }catch(e){
    status("Failed (see log)");
  }
}

function renderGrid(){
  const g = el("grid");
  g.innerHTML = "";
  const ip = el("ip").value.trim();
  const sd = el("sd").value;

  for(let i=0;i<items.length;i++){
    const it = items[i];
    const div = document.createElement("div");
    div.className = "tile";

    const img = document.createElement("img");
    img.loading = "lazy";
    img.src = `/api/file?ip=${encodeURIComponent(ip)}&sd=${encodeURIComponent(sd)}&dir=${encodeURIComponent(it.dir)}&file=${encodeURIComponent(it.file)}`;
    img.addEventListener("click", ()=>openViewer(i));

    const cap = document.createElement("div");
    cap.className = "cap";
    cap.textContent = `${it.dir}/${it.file}`;

    div.appendChild(img);
    div.appendChild(cap);
    g.appendChild(div);
  }
}

function openViewer(i){
  idx = i;
  el("viewer").style.display = "flex";
  loadBig();
  el("viewer").focus();
}

function closeViewer(){ el("viewer").style.display = "none"; }

function loadBig(){
  if(!items[idx]) return;
  const it = items[idx];
  const ip = el("ip").value.trim();
  const sd = el("sd").value;
  el("big").src = `/api/file?ip=${encodeURIComponent(ip)}&sd=${encodeURIComponent(sd)}&dir=${encodeURIComponent(it.dir)}&file=${encodeURIComponent(it.file)}`;
  el("vinfo").textContent = `${idx+1}/${items.length}  ${it.dir}/${it.file}`;
}

function next(){ if(idx < items.length-1){ idx++; loadBig(); } }
function prev(){ if(idx > 0){ idx--; loadBig(); } }

el("btnRefresh").addEventListener("click", refreshGrid);
el("close").addEventListener("click", closeViewer);
el("next").addEventListener("click", next);
el("prev").addEventListener("click", prev);
el("btnClearLog").addEventListener("click", ()=>{ el("log").textContent=""; });

el("viewer").addEventListener("keydown", (e)=>{
  if(e.key==="Escape") closeViewer();
  if(e.key==="ArrowRight") next();
  if(e.key==="ArrowLeft") prev();
});

el("auto").addEventListener("change", ()=>{
  if(el("auto").checked){
    timer = setInterval(refreshGrid, 2000);
    logLine("Auto refresh ON (2s)");
  } else {
    clearInterval(timer);
    timer = null;
    logLine("Auto refresh OFF");
  }
});

// Helper buttons
el("btnPing").addEventListener("click", async ()=>{
  try{
    const j = await callJson("/api/ping");
    logLine("PING OK: " + (j.raw ?? JSON.stringify(j)));
  }catch{}
});

el("btnProps").addEventListener("click", async ()=>{
  try{
    const j = await callJson("/api/props");
    logLine("PROPS OK (truncated): " + JSON.stringify(j).slice(0, 800));
  }catch{}
});

el("btnLatest").addEventListener("click", async ()=>{
  try{
    const j = await callJson("/api/latest");
    logLine("LATEST OK: " + JSON.stringify(j).slice(0, 800));
  }catch{}
});

el("btnRawList").addEventListener("click", async ()=>{
  try{
    const j = await callJson("/api/raw_photos");
    logLine("RAW /v1/photos OK (truncated): " + JSON.stringify(j).slice(0, 800));
  }catch{}
});

el("btnTestJpg").addEventListener("click", async ()=>{
  try{
    const j = await callJson("/api/test_jpg");
    logLine("TEST JPG: " + JSON.stringify(j));
  }catch{}
});

// initial
logLine("Ready. First: connect Pixel to K-1 Wi-Fi, then press Ping.");
refreshGrid();
</script>
</body>
</html>
"""

def _camera_get(ip: str, path: str, params: dict, timeout=(2, 8)) -> requests.Response:
    url = f"http://{ip}{path}"
    r = requests.get(url, params=params, timeout=timeout)
    r.raise_for_status()
    return r

def _camera_get_json(ip: str, path: str, params: dict) -> dict:
    r = _camera_get(ip, path, params, timeout=(2, 8))
    # Some endpoints may return JSON bytes; requests can parse.
    return r.json()

def _camera_get_text(ip: str, path: str, params: dict) -> str:
    r = _camera_get(ip, path, params, timeout=(2, 8))
    return r.text

def _camera_get_bytes(ip: str, path: str, params: dict) -> bytes:
    r = _camera_get(ip, path, params, timeout=(2, 20))
    return r.content

def _safe_int(s: str, default: int) -> int:
    try:
        return int(s)
    except Exception:
        return default

def _sort_key(dir_name: str, file_name: str):
    # Extract trailing 4 digits before extension (IMGP1234.JPG). If missing, push earlier.
    m = re.search(r"(\d{4})(?=\.[A-Za-z0-9]+$)", file_name)
    n = int(m.group(1)) if m else -1
    return (dir_name, n, file_name)

def _storage_from_sd(sd: str) -> str:
    sd = sd.strip()
    if sd not in ("1", "2"):
        sd = "2"
    return f"sd{sd}"

class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: bytes, ctype: str):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        # Silence default spam; Pydroid console stays readable.
        return

    def do_GET(self):
        u = urlparse(self.path)
        qs = parse_qs(u.query)

        if u.path == "/":
            return self._send(200, HTML.encode("utf-8"), "text/html; charset=utf-8")

        # Common query params
        ip = (qs.get("ip", [DEFAULT_CAMERA_IP])[0]).strip() or DEFAULT_CAMERA_IP
        sd = (qs.get("sd", ["2"])[0]).strip()
        storage = _storage_from_sd(sd)

        # --- Helper endpoints ---
        if u.path == "/api/ping":
            try:
                # ping often returns JSON or simple text depending on model/firmware.
                try:
                    j = _camera_get_json(ip, "/v1/ping", {})
                    out = json.dumps(j).encode("utf-8")
                    return self._send(200, out, "application/json; charset=utf-8")
                except Exception:
                    t = _camera_get_text(ip, "/v1/ping", {})
                    out = json.dumps({"raw": t}).encode("utf-8")
                    return self._send(200, out, "application/json; charset=utf-8")
            except Exception as e:
                return self._send(500, (str(e) or "error").encode("utf-8"), "text/plain; charset=utf-8")

        if u.path == "/api/props":
            try:
                j = _camera_get_json(ip, "/v1/props", {})
                return self._send(200, json.dumps(j).encode("utf-8"), "application/json; charset=utf-8")
            except Exception as e:
                return self._send(500, (str(e) or "error").encode("utf-8"), "text/plain; charset=utf-8")

        if u.path == "/api/latest":
            try:
                j = _camera_get_json(ip, "/v1/photos/latest/info", {"storage": storage})
                return self._send(200, json.dumps(j).encode("utf-8"), "application/json; charset=utf-8")
            except Exception as e:
                return self._send(500, (str(e) or "error").encode("utf-8"), "text/plain; charset=utf-8")

        if u.path == "/api/raw_photos":
            try:
                j = _camera_get_json(ip, "/v1/photos", {"storage": storage})
                return self._send(200, json.dumps(j).encode("utf-8"), "application/json; charset=utf-8")
            except Exception as e:
                return self._send(500, (str(e) or "error").encode("utf-8"), "text/plain; charset=utf-8")

        if u.path == "/api/test_jpg":
            # Fetch latest info, then try downloading a JPEG (either the latest is JPG, or try a JPG variant)
            try:
                latest = _camera_get_json(ip, "/v1/photos/latest/info", {"storage": storage})
                # We don't know exact schema; try a few likely fields.
                dir_name = (
                    latest.get("dir")
                    or latest.get("folder")
                    or latest.get("dirname")
                    or latest.get("path")
                    or ""
                )
                file_name = (
                    latest.get("file")
                    or latest.get("filename")
                    or latest.get("name")
                    or ""
                )

                # Some firmwares may return a "path" like "102_1026/IMGP0001.JPG"
                if dir_name and "/" in dir_name and not file_name:
                    # Unlikely, but handle.
                    parts = str(dir_name).split("/")
                    if len(parts) >= 2:
                        dir_name, file_name = parts[-2], parts[-1]

                if (not dir_name or not file_name) and isinstance(latest.get("path"), str):
                    p = latest["path"].strip("/")
                    if "/" in p:
                        dir_name, file_name = p.split("/", 1)

                if not dir_name or not file_name:
                    out = {"ok": False, "error": "Could not parse latest dir/file from /v1/photos/latest/info", "latest": latest}
                    return self._send(200, json.dumps(out).encode("utf-8"), "application/json; charset=utf-8")

                # Ensure JPEG filename
                jpg_name = file_name
                if not jpg_name.upper().endswith(".JPG"):
                    jpg_name = re.sub(r"\.[A-Za-z0-9]+$", ".JPG", jpg_name)

                data = _camera_get_bytes(ip, f"/v1/photos/{dir_name}/{jpg_name}", {"storage": storage})
                out = {
                    "ok": True,
                    "dir": dir_name,
                    "file": jpg_name,
                    "bytes": len(data),
                }
                return self._send(200, json.dumps(out).encode("utf-8"), "application/json; charset=utf-8")
            except Exception as e:
                out = {"ok": False, "error": str(e) or "error"}
                return self._send(200, json.dumps(out).encode("utf-8"), "application/json; charset=utf-8")

        # --- Main API for page ---
        if u.path == "/api/list":
            limit = _safe_int((qs.get("limit", ["100"])[0]).strip(), 100)
            try:
                j = _camera_get_json(ip, "/v1/photos", {"storage": storage})
                items = []
                for d in j.get("dirs", []):
                    dir_name = d.get("name")
                    for f in d.get("files", []):
                        fn = str(f)
                        if fn.upper().endswith(".JPG"):
                            items.append({"dir": dir_name, "file": fn})

                items.sort(key=lambda it: _sort_key(it["dir"], it["file"]))

                if limit > 0 and len(items) > limit:
                    items = items[-limit:]

                out = json.dumps({"items": items}).encode("utf-8")
                return self._send(200, out, "application/json; charset=utf-8")
            except Exception as e:
                return self._send(500, (str(e) or "error").encode("utf-8"), "text/plain; charset=utf-8")

        if u.path == "/api/file":
            dir_ = qs.get("dir", [""])[0]
            file_ = qs.get("file", [""])[0]
            if not dir_ or not file_:
                return self._send(400, b"Missing dir/file", "text/plain; charset=utf-8")
            try:
                data = _camera_get_bytes(ip, f"/v1/photos/{dir_}/{file_}", {"storage": storage})
                ctype = mimetypes.guess_type(file_)[0] or "application/octet-stream"
                return self._send(200, data, ctype)
            except Exception as e:
                return self._send(500, (str(e) or "error").encode("utf-8"), "text/plain; charset=utf-8")

        return self._send(404, b"Not found", "text/plain; charset=utf-8")

def main():
    srv = HTTPServer(("127.0.0.1", PORT), Handler)
    print(f"[OK] K-1 QuickView running at: http://127.0.0.1:{PORT}/")
    print("[INFO] Connect Pixel to K-1 Wi-Fi first. If Android complains 'No internet', choose 'Stay connected'.")
    srv.serve_forever()

if __name__ == "__main__":
    main()