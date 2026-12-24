"""
Stream overlay for OBS / Streamlabs. Runs inside the tray app.

Add a Browser Source in OBS with this URL (width 520, height 160):
    http://localhost:8520/overlay
Options: ?layout=bar  (one slim line)   ?hide=week,today   ?art=0
"""
import json
import threading
import urllib.parse
from datetime import date
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from paths import data

OVERLAY_HTML = r"""<!doctype html><html><head><meta charset="utf-8"><style>
@font-face{font-family:'Orbitron';font-weight:400 900;src:url(data:font/ttf;base64,__ORB__) format('truetype')}
*{margin:0;padding:0;box-sizing:border-box}
html,body{background:transparent;overflow:hidden;font-family:'Orbitron',sans-serif;color:#fff}
.card{display:flex;align-items:center;gap:16px;padding:14px 18px 14px 14px;margin:8px;border-radius:18px;
background:linear-gradient(135deg,rgba(20,8,40,.88),rgba(8,4,15,.88));border:2px solid #a855f7;
box-shadow:0 0 22px rgba(168,85,247,.55),inset 0 0 18px rgba(168,85,247,.15);width:max-content;max-width:96vw}
.art{width:132px;height:62px;border-radius:10px;object-fit:cover;border:1px solid #d946ef;box-shadow:0 0 14px rgba(217,70,239,.6)}
.game{font-weight:800;font-size:17px;letter-spacing:.04em;text-shadow:0 0 12px #a855f7;white-space:nowrap;max-width:330px;overflow:hidden;text-overflow:ellipsis}
.row{display:flex;gap:18px;margin-top:6px}
.s b{display:block;font-weight:900;font-size:22px;color:#fff;text-shadow:0 0 14px #d946ef}
.s span{font-size:10px;letter-spacing:.22em;color:#d8b4fe;font-weight:700}
.live{display:inline-block;width:9px;height:9px;border-radius:50%;background:#22d3ee;box-shadow:0 0 10px #22d3ee;margin-right:8px;animation:p 1.4s infinite}
@keyframes p{50%{opacity:.3}}
.bar{display:flex;align-items:center;gap:14px;padding:8px 16px;margin:6px;border-radius:999px;width:max-content;
background:rgba(8,4,15,.85);border:2px solid #a855f7;box-shadow:0 0 18px rgba(168,85,247,.5);font-size:15px;font-weight:700}
.bar i{font-style:normal;color:#d8b4fe;font-size:11px;letter-spacing:.18em;margin-right:4px}
</style></head><body><div id="root"></div><script>
const q=new URLSearchParams(location.search), layout=q.get("layout")||"card", hide=(q.get("hide")||"").split(","), showArt=q.get("art")!=="0";
const fmt=m=>m<60?Math.round(m)+"m":Math.floor(m/60)+"h "+String(Math.round(m%60)).padStart(2,"0")+"m";
const esc=s=>String(s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
let d=null, t0=Date.now();
async function load(){try{d=await (await fetch("/overlay.json",{cache:"no-store"})).json();t0=Date.now();}catch(e){} draw();}
function draw(){
  if(!d) return; const extra=(Date.now()-t0)/60000, playing=d.game!==null;
  const sess=playing?fmt(d.session_minutes+extra):"–", today=fmt(d.today_minutes+(playing?extra:0)), week=fmt(d.week_minutes+(playing?extra:0));
  const items=[["session","SESSION",sess],["today","TODAY",today],["week","THIS WEEK",week]].filter(x=>!hide.includes(x[0]));
  const name=playing?d.game:"Not in game";
  if(layout==="bar"){root.innerHTML=`<div class="bar">${playing?'<span class="live"></span>':''}<span>${esc(name)}</span>${items.map(x=>`<span><i>${x[1]}</i>${x[2]}</span>`).join("")}</div>`;return;}
  root.innerHTML=`<div class="card">${showArt&&playing?`<img class="art" src="/art?game=${encodeURIComponent(d.game)}">`:""}
   <div><div class="game">${playing?'<span class="live"></span>':''}${esc(name)}</div>
   <div class="row">${items.map(x=>`<div class="s"><b>${x[2]}</b><span>${x[1]}</span></div>`).join("")}</div></div></div>`;
}
load(); setInterval(load,15000); setInterval(draw,20000);
</script></body></html>"""


def make_handler(status):
    from art import art, font_b64
    from habits import hours_since, week_start
    page = OVERLAY_HTML.replace("__ORB__", font_b64("Orbitron.ttf")).encode()
    db = data("playtime.db")
    art_cache = {}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _send(self, body, ctype):
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            url = urllib.parse.urlparse(self.path)
            if url.path in ("/", "/overlay"):
                return self._send(page, "text/html; charset=utf-8")
            if url.path == "/overlay.json":
                sessions = status.get("sessions") or {}
                game = max(sessions, key=lambda g: sessions[g]["active"]) if sessions else None
                body = {
                    "game": game,
                    "session_minutes": sessions[game]["active"] / 60 if game else 0,
                    "today_minutes": hours_since(db, date.today()) * 60,
                    "week_minutes": hours_since(db, week_start()) * 60,
                }
                return self._send(json.dumps(body).encode(), "application/json")
            if url.path == "/art":
                name = urllib.parse.parse_qs(url.query).get("game", [""])[0]
                if name not in art_cache:
                    import io
                    buf = io.BytesIO()
                    art(name, "header").save(buf, "JPEG", quality=88)
                    art_cache[name] = buf.getvalue()
                return self._send(art_cache[name], "image/jpeg")
            self.send_error(404)

    return Handler


def start(status, port=8520):
    """Starts the overlay server in the background. Returns the server, or None if the port is busy."""
    try:
        server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(status))
    except OSError:
        return None
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
