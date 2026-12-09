#!/usr/bin/env python3
"""astrid live demo — a read-only window on a real astrid plane.

Design law (the gardrail):
  * The only writable path is the proposal queue. Nothing here executes.
  * No subprocess, no shell, no network egress, no imports outside stdlib.
  * State is a snapshot file pushed from the real box; this process only reads it.

Run: python3 app.py  (PORT=8080, BASE=/demo, STATE=/data/state.json, QUEUE=/data/queue)
"""
import json
import os
import re
import secrets
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

BASE = os.environ.get("BASE", "/demo").rstrip("/")
PORT = int(os.environ.get("PORT", "8080"))
STATE = os.environ.get("STATE", "/data/state.json")
QUEUE = os.environ.get("QUEUE", "/data/queue")
ADMIN_TOKEN = os.environ.get("DEMO_ADMIN_TOKEN", "")
MAX_PENDING = 25
RATE_WINDOW = 3600
RATE_MAX = 5

_hits = {}


def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;")
            .replace(">", "&gt;").replace('"', "&quot;"))


def ago(seconds):
    seconds = int(seconds)
    if seconds < 90:
        return "%ds ago" % seconds
    if seconds < 5400:
        return "%dm ago" % (seconds // 60)
    if seconds < 172800:
        return "%dh ago" % (seconds // 3600)
    return "%dd ago" % (seconds // 86400)


def load_state():
    try:
        with open(STATE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def queue_files():
    try:
        names = sorted((n for n in os.listdir(QUEUE) if n.endswith(".json")), reverse=True)
    except FileNotFoundError:
        return []
    out = []
    for n in names:
        try:
            with open(os.path.join(QUEUE, n), "r", encoding="utf-8") as f:
                item = json.load(f)
            item["_file"] = n
            out.append(item)
        except Exception:
            continue
    return out


def clean(text, limit):
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text or "")
    return text.strip()[:limit]


def rate_ok(ip):
    now = time.time()
    hits = [t for t in _hits.get(ip, []) if now - t < RATE_WINDOW]
    if len(hits) >= RATE_MAX:
        _hits[ip] = hits
        return False
    hits.append(now)
    _hits[ip] = hits
    return True


CSS = """
@font-face{font-family:"Barlow Semi Condensed";font-style:normal;font-weight:400;font-display:swap;
  src:url("/fonts/barlow-semi-condensed-400-latin.woff2") format("woff2")}
@font-face{font-family:"Barlow Semi Condensed";font-style:normal;font-weight:500;font-display:swap;
  src:url("/fonts/barlow-semi-condensed-500-latin.woff2") format("woff2")}
@font-face{font-family:"Barlow Semi Condensed";font-style:normal;font-weight:600;font-display:swap;
  src:url("/fonts/barlow-semi-condensed-600-latin.woff2") format("woff2")}
@font-face{font-family:"Courier Prime";font-style:normal;font-weight:400;font-display:swap;
  src:url("/fonts/courier-prime-400-latin.woff2") format("woff2")}
@font-face{font-family:"Courier Prime";font-style:normal;font-weight:700;font-display:swap;
  src:url("/fonts/courier-prime-700-latin.woff2") format("woff2")}
:root{
  --bg:#0d1117; --bg-2:#0a0e13; --panel:#161b22; --panel-2:#1c222b;
  --line:#30363d; --line-2:#21262d;
  --fg:#e6edf3; --fg-2:#c9d1d9; --muted:#9099a4; --faint:#7d8590;
  --green:#3fb950; --green-2:#238636; --purple:#a371f7; --cyan:#39c5cf;
  --amber:#d29922; --red:#f85149;
  --mono:"Courier Prime",ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
  --sans:"Barlow Semi Condensed",-apple-system,system-ui,"Helvetica Neue",sans-serif;
  --wrap:1180px;
  --grid:linear-gradient(rgba(139,148,158,.055) 1px,transparent 1px),
         linear-gradient(90deg,rgba(139,148,158,.055) 1px,transparent 1px);
}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font-family:var(--sans);font-size:17px;
  line-height:1.6;-webkit-font-smoothing:antialiased;background-image:var(--grid);
  background-size:40px 40px;background-position:-1px -1px}
a{color:var(--cyan);text-decoration:none}
a:hover{text-decoration:underline}
.wrap{max-width:var(--wrap);margin:0 auto;padding:0 28px}
header{border-bottom:1px solid var(--line-2);background:rgba(10,14,19,.86);
  position:sticky;top:0;z-index:9;backdrop-filter:blur(6px)}
.bar{display:flex;align-items:center;gap:16px;height:62px}
.mark{width:22px;height:22px;border:2px solid var(--green);flex:none}
.brand{font-family:var(--mono);font-size:15px;letter-spacing:.06em;color:var(--fg)}
.brand b{color:var(--green);font-weight:400}
.bar .sp{flex:1}
.pill{font-family:var(--mono);font-size:11px;letter-spacing:.1em;text-transform:uppercase;
  border:1px solid var(--line);color:var(--muted);padding:3px 9px;white-space:nowrap}
.pill.ro{border-color:var(--green-2);color:var(--green)}
h1{font-size:40px;line-height:1.12;letter-spacing:-.02em;margin:44px 0 10px;font-weight:600}
h2{font-size:13px;font-family:var(--mono);letter-spacing:.16em;text-transform:uppercase;
  color:var(--faint);margin:0 0 14px;font-weight:400}
.lede{color:var(--fg-2);max-width:70ch;margin:0 0 30px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:16px;margin:0 0 34px}
.card{background:var(--panel);border:1px solid var(--line-2);padding:18px 20px}
.card .k{font-family:var(--mono);font-size:11px;letter-spacing:.12em;text-transform:uppercase;color:var(--faint)}
.card .v{font-size:26px;margin-top:6px;font-variant-numeric:tabular-nums}
.card .v.ok{color:var(--green)} .card .v.bad{color:var(--red)} .card .v.warn{color:var(--amber)}
.card .s{color:var(--muted);font-size:14px;margin-top:4px}
table{width:100%;border-collapse:collapse;font-family:var(--mono);font-size:13.5px}
th,td{text-align:left;padding:7px 10px;border-bottom:1px solid var(--line-2);vertical-align:top}
th{color:var(--faint);font-weight:400;letter-spacing:.08em;text-transform:uppercase;font-size:11px}
td.k{color:var(--muted);white-space:nowrap;width:38%}
td.v{color:var(--fg-2);word-break:break-word}
pre{background:var(--bg-2);border:1px solid var(--line-2);padding:16px;overflow:auto;
  font-family:var(--mono);font-size:13px;line-height:1.55;color:var(--fg-2);margin:0}
.section{margin:0 0 40px}
.two{display:grid;grid-template-columns:1.15fr .85fr;gap:20px}
@media(max-width:820px){.two{grid-template-columns:1fr}}
.tag{font-family:var(--mono);font-size:11px;letter-spacing:.1em;text-transform:uppercase;
  padding:2px 8px;border:1px solid currentColor;display:inline-block}
.tag.bad{color:var(--red)} .tag.ok{color:var(--green)} .tag.warn{color:var(--amber)} .tag.mut{color:var(--faint)}
form{display:flex;flex-direction:column;gap:10px}
label{font-family:var(--mono);font-size:11px;letter-spacing:.1em;text-transform:uppercase;color:var(--faint)}
input,textarea{background:var(--bg-2);border:1px solid var(--line);color:var(--fg);padding:10px 12px;
  font-family:var(--mono);font-size:14px;width:100%}
input:focus,textarea:focus{outline:none;border-color:var(--green-2)}
textarea{min-height:120px;resize:vertical}
button{background:var(--green-2);color:#fff;border:1px solid #2ea043;padding:10px 18px;
  font-family:var(--mono);font-size:13px;letter-spacing:.06em;cursor:pointer;align-self:flex-start}
button:hover{background:#2ea043}
.note{color:var(--faint);font-size:13.5px;margin:10px 0 0}
.prop{border:1px solid var(--line-2);background:var(--panel);padding:14px 16px;margin-bottom:10px}
.prop .h{display:flex;gap:10px;align-items:center;font-family:var(--mono);font-size:12px;color:var(--faint)}
.prop .t{color:var(--fg);margin-top:6px}
.prop .d{color:var(--muted);font-size:14px;margin-top:6px;white-space:pre-wrap}
@media(max-width:600px){
  .wrap{padding:0 18px}
  .bar{flex-wrap:wrap;height:auto;gap:8px;padding:10px 0}
  .bar .sp{flex:1 0 100%;height:0}
  h1{font-size:29px;margin:26px 0 10px}
  body{font-size:16px}
  .card .v{font-size:22px}
}
footer{border-top:1px solid var(--line-2);color:var(--faint);font-size:13.5px;padding:26px 0 60px;margin-top:20px}
.flash{border:1px solid var(--green-2);background:rgba(35,134,54,.12);padding:12px 16px;margin-bottom:18px;color:var(--fg-2)}
.err{border-color:var(--red);background:rgba(248,81,73,.1)}
"""


def page(title, body, state_ts=None):
    fresh = ""
    if state_ts:
        fresh = '<span class="pill">state %s</span>' % esc(ago(time.time() - state_ts))
    return """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>%s</title>
<style>%s</style></head><body>
<header><div class="wrap bar">
  <span class="mark"></span>
  <span class="brand">astrid <b>/</b> demo</span>
  <span class="sp"></span>
  %s
  <span class="pill ro">read-only</span>
  <a href="/" style="font-family:var(--mono);font-size:13px">astrid.do</a>
</div></header>
<main class="wrap">%s</main>
<footer><div class="wrap">Nothing on this page can change the machine. Proposals are stored and
reviewed by a human; the demo process has no shell, no network egress and no write access outside
its queue. <a href="%s/queue">queue</a> · <a href="https://astrid.do">astrid.do</a></div></footer>
</body></html>""" % (esc(title), CSS, fresh, body, BASE)


def render_home(st):
    drift = st.get("drift") or {}
    plan = st.get("plan") or {}
    ship = (drift.get("facts") or {}).get("ship") or {}
    facts = drift.get("facts") or {}
    rev = st.get("charter_revision") or drift.get("charter_revision") or "?"
    rec = st.get("reconcile") or {}
    captured = st.get("captured_at")
    ts = None
    if captured:
        try:
            ts = datetime.fromisoformat(captured.replace("Z", "+00:00")).timestamp()
        except Exception:
            ts = None
    sev = (drift.get("severity") or "unknown").lower()
    sev_class = "bad" if sev == "high" else ("warn" if sev in ("medium", "low") else "ok")
    ship_age = ship.get("age_s")
    ship_v = "?" if ship_age is None else ago(ship_age)
    ship_class = "ok" if ship.get("fresh") else "bad"
    q = queue_files()
    pending = [x for x in q if x.get("status", "pending") == "pending"]
    steps = (plan.get("proposal") or {}).get("steps") or []
    fact_rows = "".join(
        "<tr><td class='k'>%s</td><td class='v'>%s</td></tr>" % (esc(k), esc(json.dumps(v) if not isinstance(v, str) else v))
        for k, v in facts.items() if k != "ship"
    )
    steps_html = "".join("<li>%s</li>" % esc(s) for s in steps) or "<li>no plan drafted this hour</li>"

    body = """
<h1>The plane, as it actually is.</h1>
<p class="lede">This is a real astrid box, not a mock. A stdlib reconciler reads the compiled charter
every hour and compares it to live state: listening sockets, firewall, units, users, backup freshness.
When a line stops being true it writes a drift report. A small model drafts the repair; a
deterministic gate refuses anything it cannot observe. You are looking at this hour's output.</p>

<div class="grid">
  <div class="card"><div class="k">charter revision</div><div class="v">%s</div>
    <div class="s">compiled json, the only thing the box reads</div></div>
  <div class="card"><div class="k">drift this hour</div><div class="v %s">%s</div>
    <div class="s">%s</div></div>
  <div class="card"><div class="k">off-box shipment</div><div class="v %s">%s</div>
    <div class="s">%s</div></div>
  <div class="card"><div class="k">proposals queued</div><div class="v">%d</div>
    <div class="s">awaiting a human</div></div>
</div>

<div class="section two">
  <div>
    <h2>What the reconciler saw</h2>
    <table><tr><th>observation</th><th>value</th></tr>%s</table>
  </div>
  <div>
    <h2>The model's draft repair</h2>
    <div class="prop">
      <div class="h"><span class="tag mut">%s</span>
        <span>%s</span></div>
      <div class="t">%s</div>
      <ol class="d">%s</ol>
    </div>
    <h2 style="margin-top:22px">The gate</h2>
    <div class="prop">
      <div class="h"><span class="tag bad">refused</span><span>applies_without_gate = %s</span></div>
      <div class="d">The draft is a suggestion, not an action. Anything touching the box needs a human,
      and the gate only admits steps it can verify from live state. This demo never applies anything.</div>
    </div>
  </div>
</div>

<div class="section">
  <h2>Propose a change</h2>
  <p class="note" style="margin-top:0">Write the change you would make to the charter. It is stored,
  timestamped and shown in the queue. Nothing executes it — a human reads the queue.</p>
  <form method="post" action="%s/propose">
    <label for="summary">one line</label>
    <input id="summary" name="summary" maxlength="160" required placeholder="e.g. move the daemon from loopback to the tailnet">
    <label for="detail">detail (optional)</label>
    <textarea id="detail" name="detail" maxlength="2000" placeholder="what should change, and how would the reconciler prove it?"></textarea>
    <button type="submit">queue proposal</button>
  </form>
</div>
""" % (
        esc(rev), sev_class, esc(sev.upper()), esc(drift.get("summary") or "no drift report"),
        ship_class, esc(ship_v), "fresh" if ship.get("fresh") else "stale — the invariant is broken here",
        len(pending), fact_rows,
        esc(plan.get("producer") or "stem"), esc(plan.get("kind") or "plan"),
        esc((plan.get("proposal") or {}).get("title") or "no proposal"),
        steps_html, esc(drift.get("applies_without_gate") or "false"), BASE,
    )
    return page("astrid · live demo", body, ts)


def render_queue(st, flash=None):
    items = queue_files()
    if not items:
        body = "<h1>Queue</h1><p class='lede'>Nothing proposed yet.</p>"
        return page("astrid · demo queue", flash_block(flash) + body)
    rows = []
    for it in items:
        status = it.get("status", "pending")
        cls = {"pending": "warn", "approved": "ok", "rejected": "bad"}.get(status, "mut")
        rows.append(
            "<div class='prop'><div class='h'><span class='tag %s'>%s</span>"
            "<span>%s</span><span>·</span><span>%s</span></div>"
            "<div class='t'>%s</div>%s</div>" % (
                cls, esc(status), esc(it.get("created", "")), esc(it.get("id", "")),
                esc(it.get("summary", "")),
                ("<div class='d'>%s</div>" % esc(it.get("detail"))) if it.get("detail") else "",
            ))
    body = "<h1>Queue</h1><p class='lede'>Every proposal a visitor has made. Stored as plain files; nothing here is executed.</p>" + "".join(rows)
    return page("astrid · demo queue", flash_block(flash) + body)


def flash_block(flash):
    if not flash:
        return ""
    kind, msg = flash
    return "<div class='flash %s'>%s</div>" % ("err" if kind == "err" else "", esc(msg))


class Handler(BaseHTTPRequestHandler):
    server_version = "astrid-demo"
    sys_version = ""

    def log_message(self, fmt, *args):
        pass

    def _send(self, code, body, ctype="text/html; charset=utf-8"):
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'none'; style-src 'unsafe-inline'; font-src 'self'; img-src 'self' data:; form-action 'self'; base-uri 'none'")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def _route(self):
        path = urlparse(self.path).path
        if BASE and path.startswith(BASE):
            path = path[len(BASE):] or "/"
        return path.rstrip("/") or "/"

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        path = self._route()
        st = load_state()
        if path == "/":
            return self._send(200, render_home(st))
        if path == "/queue":
            return self._send(200, render_queue(st))
        if path == "/healthz":
            return self._send(200, json.dumps({"ok": True, "state": bool(st)}), "application/json")
        if path == "/admin" and ADMIN_TOKEN:
            q = parse_qs(urlparse(self.path).query)
            if q.get("t", [""])[0] != ADMIN_TOKEN:
                return self._send(403, "forbidden", "text/plain")
            return self._send(200, render_queue(st))
        self._send(404, page("not found", "<h1>404</h1><p class='lede'>No such page.</p>"))

    def do_POST(self):
        path = self._route()
        if path != "/propose":
            return self._send(404, "not found", "text/plain")
        ip = (self.headers.get("CF-Connecting-IP") or self.client_address[0] or "?").split(",")[0].strip()
        n = int(self.headers.get("Content-Length") or 0)
        if n > 8192:
            return self._send(413, "too large", "text/plain")
        raw = self.rfile.read(n).decode("utf-8", "replace")
        form = parse_qs(raw)
        summary = clean((form.get("summary") or [""])[0], 160)
        detail = clean((form.get("detail") or [""])[0], 2000)
        if not summary:
            return self._send(400, page("bad request", flash_block(("err", "A one-line summary is required.")) + "<p><a href='%s/'>back</a></p>" % BASE))
        if not rate_ok(ip):
            return self._send(429, page("slow down", flash_block(("err", "Rate limit: 5 proposals per hour.")) + "<p><a href='%s/'>back</a></p>" % BASE))
        pending = [x for x in queue_files() if x.get("status", "pending") == "pending"]
        if len(pending) >= MAX_PENDING:
            return self._send(503, page("queue full", flash_block(("err", "The queue is full — a human clears it before new proposals are accepted.")) + "<p><a href='%s/queue'>queue</a></p>" % BASE))
        item = {
            "id": "p-" + secrets.token_hex(4),
            "created": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "summary": summary,
            "detail": detail,
            "status": "pending",
        }
        os.makedirs(QUEUE, exist_ok=True)
        tmp = os.path.join(QUEUE, "." + item["id"] + ".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(item, f, indent=1)
        os.replace(tmp, os.path.join(QUEUE, item["id"] + ".json"))
        self.send_response(303)
        self.send_header("Location", BASE + "/queue")
        self.send_header("Content-Length", "0")
        self.end_headers()


def main():
    os.makedirs(QUEUE, exist_ok=True)
    srv = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    srv.daemon_threads = True
    srv.serve_forever()


if __name__ == "__main__":
    main()
