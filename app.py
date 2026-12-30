#!/usr/bin/env python3
"""Ugly Sweater Deadline Agent — Fly.io Hack-mas 2026.

A deliberately tacky personal agent that lives on a Fly Sprite, ranks your
deadlines by prize-per-hour, refuses to let you work past 20:00, and reads
your GitHub issues through a Sprites connector (the credential never enters
the Sprite; gateway calls send no Authorization header).

Python 3 standard library only. Run: python3 app.py  (PORT env, default 8080)
"""
import html, json, os, subprocess, threading, time, urllib.request, urllib.error
from datetime import datetime, timezone, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).parent
DATA = HERE / "tasks.json"
WIB = timezone(timedelta(hours=7))
CUTOFF_HOUR = int(os.environ.get("CUTOFF_HOUR", "20"))

SEED = [
    {"name": "Fly Hack-mas submit", "due": "2027-01-01T20:00:00+07:00", "value": 1000, "effort_h": 2},
    {"name": "TokenPocket submit", "due": "2027-01-04T22:59:00+07:00", "value": 33, "effort_h": 1},
    {"name": "Curling game final slot", "due": "2027-01-04T20:00:00+07:00", "value": 20, "effort_h": 3},
    {"name": "Chroma / ElevenLabs entry", "due": "2027-01-08T14:45:00+07:00", "value": 250, "effort_h": 4},
]

def load_tasks():
    if DATA.exists():
        try:
            return json.loads(DATA.read_text())
        except Exception:
            pass
    return list(SEED)

def save_tasks(tasks):
    DATA.write_text(json.dumps(tasks, indent=2))

def rank(tasks, now=None):
    """Rank by prize-per-hour, urgency-boosted inside 48h. Pure + tested."""
    now = now or datetime.now(timezone.utc)
    out = []
    for t in tasks:
        due = datetime.fromisoformat(t["due"])
        hours = (due - now).total_seconds() / 3600
        if hours <= 0:
            continue
        effort = max(float(t.get("effort_h", 1)), 0.25)
        score = float(t["value"]) / effort
        if hours < 48:
            score *= 1 + (48 - hours) / 48  # up to 2x as the clock bites
        out.append({**t, "hours_left": round(hours, 1), "score": round(score, 2),
                    "prize_per_hour": round(float(t["value"]) / effort, 2)})
    return sorted(out, key=lambda x: -x["score"])

def cutoff_status(now=None):
    now_wib = (now or datetime.now(timezone.utc)).astimezone(WIB)
    mins = (CUTOFF_HOUR * 60) - (now_wib.hour * 60 + now_wib.minute)
    return {"now_wib": now_wib.strftime("%H:%M"), "cutoff": f"{CUTOFF_HOUR:02d}:00",
            "minutes_left": mins, "past_cutoff": mins <= 0}

def discover_connector(provider="github"):
    """Sprites connector discovery. Returns (gateway_base_url, status_dict).

    The credential stays in the Fly organization; this code never sees it and
    sends no Authorization header — the gateway identifies the Sprite.
    """
    override = os.environ.get("GITHUB_GATEWAY_URL")
    if override:
        return override.rstrip("/"), {"match": "connected", "via": "env override"}
    try:
        r = subprocess.run(["sprite-env", "connectors", "find", provider, "--json"],
                           capture_output=True, text=True, timeout=10)
        info = json.loads(r.stdout or "{}")
        conn = info.get("connector") or {}
        if info.get("match") == "connected" and conn.get("gateway_base_url"):
            return conn["gateway_base_url"].rstrip("/"), {"match": "connected", "via": "sprite-env"}
        return None, {"match": info.get("match", "unknown"),
                      "next_step": info.get("next_step", "Add the GitHub connector in the Fly dashboard and grant this Sprite access.")}
    except FileNotFoundError:
        return None, {"match": "not-on-sprite",
                      "next_step": "Running locally: deploy to a Sprite and add the GitHub connector (org → Connectors → Add connection → GitHub), then grant this Sprite access by name prefix."}
    except Exception as e:
        return None, {"match": "error", "next_step": str(e)}

def github_deadlines():
    """Pull assigned GitHub issues via the connector as extra deadlines."""
    base, status = discover_connector()
    if not base:
        return [], status
    try:
        req = urllib.request.Request(base + "/issues?filter=assigned&state=open&per_page=20",
                                     headers={"Accept": "application/vnd.github+json",
                                              "User-Agent": "ugly-sweater-deadline-agent"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            issues = json.loads(resp.read())
        tasks = []
        for i in issues:
            due = (i.get("milestone") or {}).get("due_on")
            if not due:  # assigned issue without milestone: knit it into the next 72h, never silently drop it
                due = (datetime.now(timezone.utc) + timedelta(hours=72)).isoformat()
            tasks.append({"name": f"GitHub: {i['title'][:60]}", "due": due.replace("Z", "+00:00"),
                          "value": 50, "effort_h": 1, "url": i.get("html_url")})
        return tasks, {**status, "issues": len(tasks)}
    except Exception as e:
        return [], {**status, "match": "connected-but-failed", "next_step": str(e)}

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>🎄 Ugly Sweater Deadline Agent 🧶</title>
<style>
body{font-family:"Comic Sans MS","Chalkboard SE",cursive;margin:0;color:#fff;text-align:center;
background:repeating-linear-gradient(45deg,#b3001b 0 46px,#046a38 46px 92px,#f2c14e 92px 138px,#5b2a86 138px 184px)}
main{background:#5b2a86;border:10px dashed #f2c14e;border-radius:48px;margin:22px auto;max-width:760px;padding:26px;box-shadow:0 0 0 8px #ff69b4}
h1{font-size:34px;text-shadow:3px 3px #b3001b,-2px -2px #046a38;margin:6px}
.sweater{font-size:54px;letter-spacing:6px}
button{background:#ff69b4;color:#fff;border:4px dotted #fff;border-radius:999px;padding:13px 22px;font-size:18px;cursor:pointer;font-family:inherit}
button:hover{transform:rotate(-2deg) scale(1.05)}
input{font-family:inherit;font-size:16px;padding:9px;border-radius:14px;border:3px dashed #f2c14e;margin:4px;max-width:180px}
ol{text-align:left;font-size:18px}li{margin:10px 0;background:rgba(0,0,0,.25);border-radius:16px;padding:10px 14px}
.badge{background:#f2c14e;color:#5b2a86;border-radius:999px;padding:2px 10px;font-weight:bold}
#cutoff{font-size:20px;background:#b3001b;border-radius:16px;padding:10px}
small{opacity:.85}a{color:#ffe9a8}
</style></head><body><main>
<div class="sweater">🦌🎄🧦⭐🎅</div>
<h1>UGLY SWEATER DEADLINE AGENT</h1>
<p>I live on a Fly Sprite. My GitHub connector key stays <b>OUTSIDE</b> the snow globe.<br>
I rank your deadlines by prize-per-hour and jingle before your bedtime cutoff.</p>
<p id="cutoff">loading the tinsel clock…</p>
<button onclick="chase()">🔔 JINGLE MY PRIORITIES 🔔</button>
<ol id="out"></ol>
<h3>🧶 Knit a new deadline</h3>
<input id="n" placeholder="name"><input id="d" type="datetime-local">
<input id="v" type="number" placeholder="prize $" style="max-width:110px">
<input id="e" type="number" placeholder="effort h" style="max-width:110px">
<button onclick="add()">Add to sweater</button> <button onclick="report()">🧶 File briefing issue via connector</button><p><small id="rep"></small></p>
<p><small id="conn">connector: checking…</small></p>
<p><small>Built during Fly.io Hack-mas 2026 · tacky on purpose, useful by accident</small></p>
</main><script>
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function jingle(){try{const c=new (window.AudioContext||window.webkitAudioContext)();
[659,659,659,659,659,659,659,784,523,587,659].forEach((f,i)=>{const o=c.createOscillator(),g=c.createGain();
o.frequency.value=f;o.connect(g);g.connect(c.destination);g.gain.value=.12;
o.start(c.currentTime+i*.16);o.stop(c.currentTime+i*.16+.14)})}catch(e){}}
async function chase(){jingle();const r=await fetch('/api/rank');const j=await r.json();
document.getElementById('cutoff').textContent=j.cutoff.past_cutoff?
`🛑 ${j.cutoff.now_wib} WIB — past the ${j.cutoff.cutoff} cutoff. Sweater says: SLEEP. No more work.`:
`⏰ ${j.cutoff.now_wib} WIB — ${j.cutoff.minutes_left} minutes of knitting left before the ${j.cutoff.cutoff} cutoff.`;
document.getElementById('out').innerHTML=j.tasks.map(t=>
`<li><b>${esc(t.name)}</b> <span class="badge">$${t.prize_per_hour}/h</span><br>
${t.hours_left}h left · prize $${t.value} · effort ${t.effort_h}h. No excuses, only tinsel.</li>`).join('')
||'<li>No live deadlines. The sweater rests. 🧶</li>';
document.getElementById('conn').textContent='GitHub connector: '+j.connector.match+
(j.connector.issues!==undefined?` (${j.connector.issues} assigned issues woven in)`:'')+
(j.connector.next_step?` — ${j.connector.next_step}`:'');}
async function add(){const body={name:n.value,due:new Date(d.value).toISOString(),
value:+v.value||0,effort_h:+e.value||1};
await fetch('/api/tasks',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
n.value=v.value=e.value='';chase()}
async function report(){const r=await fetch('/api/report',{method:'POST'});const j=await r.json();
document.getElementById('rep').textContent='connector action: '+j.action+(j.url?' — '+j.url:'')+(j.next_step?' — '+j.next_step:'')}
chase();
</script></body></html>"""


def create_github_report(tasks):
    """Connector WRITE action: file today's sweater briefing as a GitHub issue
    through the Sprites gateway (no Authorization header, no token on disk).
    Needs GITHUB_REPO=owner/repo. Returns status dict, never raises."""
    base, status = discover_connector()
    repo = os.environ.get("GITHUB_REPO")
    if not base:
        return {**status, "action": "skipped"}
    if not repo:
        return {"match": "connected", "action": "skipped",
                "next_step": "Set GITHUB_REPO=owner/repo on the Sprite to enable briefing issues."}
    top = tasks[0] if tasks else None
    body = ("🧶 Ugly Sweater briefing\n\n" +
            ("\n".join(f"- {t['name']} — ${t['prize_per_hour']}/h, {t['hours_left']}h left" for t in tasks[:5]) or "No live deadlines.") +
            f"\n\nCutoff {CUTOFF_HOUR:02d}:00 WIB. Top priority: {top['name'] if top else 'rest'}")
    try:
        req = urllib.request.Request(base + f"/repos/{repo}/issues",
            data=json.dumps({"title": "🧶 Ugly Sweater deadline briefing", "body": body}).encode(),
            headers={"Accept": "application/vnd.github+json", "Content-Type": "application/json",
                     "User-Agent": "ugly-sweater-deadline-agent"}, method="POST")
        with urllib.request.urlopen(req, timeout=15) as resp:
            issue = json.loads(resp.read())
        return {"match": "connected", "action": "issue-created", "url": issue.get("html_url")}
    except Exception as e:
        return {"match": "connected-but-failed", "action": "failed", "next_step": str(e)}

_last_report_day = None
def agent_loop():
    """Autonomous loop: every minute, if past cutoff or a new top priority
    appears, file one briefing issue per day via the connector."""
    global _last_report_day
    last_top = None
    while True:
        try:
            tasks = rank(load_tasks())
            top = tasks[0]["name"] if tasks else None
            today = datetime.now(WIB).date().isoformat()
            if (cutoff_status()["past_cutoff"] or (last_top and top != last_top)) and _last_report_day != today:
                result = create_github_report(tasks)
                print("agent loop briefing:", result, flush=True)
                if result.get("action") == "issue-created":
                    _last_report_day = today
            last_top = top
        except Exception as e:
            print("agent loop error:", e, flush=True)
        time.sleep(60)

class H(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype="application/json"):
        b = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self._send(200, PAGE, "text/html; charset=utf-8")
        elif self.path == "/api/rank":
            gh, conn = github_deadlines()
            self._send(200, json.dumps({"tasks": rank(load_tasks() + gh),
                                        "cutoff": cutoff_status(), "connector": conn}))
        elif self.path == "/healthz":
            self._send(200, json.dumps({"ok": True}))
        else:
            self._send(404, json.dumps({"error": "not found"}))

    def do_POST(self):
        if self.path == "/api/report":
            gh, _ = github_deadlines()
            return self._send(200, json.dumps(create_github_report(rank(load_tasks() + gh))))
        if self.path != "/api/tasks":
            return self._send(404, json.dumps({"error": "not found"}))
        if cutoff_status()["past_cutoff"]:
            return self._send(409, json.dumps({"error": "Past the cutoff. The sweater says SLEEP — no new work knitted tonight."}))
        try:
            t = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            assert t["name"] and t["due"]
            tasks = load_tasks(); tasks.append(t); save_tasks(tasks)
            self._send(201, json.dumps({"ok": True, "tasks": len(tasks)}))
        except Exception as e:
            self._send(400, json.dumps({"error": str(e)}))

    def log_message(self, *a):
        pass

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    threading.Thread(target=agent_loop, daemon=True).start()
    print(f"Ugly Sweater Deadline Agent on :{port}")
    ThreadingHTTPServer(("0.0.0.0", port), H).serve_forever()
