# quickstart — run astrid's contract on your box

No package manager, no Docker, no database: the box runs Python ≥ 3.9
stdlib + ssh + systemd. Linux with systemd is the target; anything else you
adapt the timers yourself. The one exception is the YAML compiler, which
runs on your workstation (never the box) and needs `pyyaml` + `jsonschema`.

## 0 · what you already have

```
python3 --version        # ≥ 3.9 — the box side is stdlib only; pip is never invoked
systemctl --user --no-pager --version
```

## 1 · serve the stem (the plan leg — optional until you want it)

The stem is llama.cpp's `llama-server` on loopback. Get the binary however
you like (`llama.cpp` release build), pin a GGUF (see
[`docs/models.md`](../docs/models.md) for the ones the demo box runs and
the sha-pinning procedure), then serve it exactly as that page does:

```
/opt/llama/bin/llama-server \
  -m /var/lib/astrid-models/LFM3-Omni-2B-Q4_K_M.gguf \
  --mmproj /var/lib/astrid-models/mmproj-LFM3-Omni-2B-Q8_0.gguf \
  --host 127.0.0.1 --port 8811 -c 4096 -t 4 --jinja --flash-attn on \
  -ctk q8_0 -ctv q8_0
```

Loopback only, by charter. `tools/plan.py` posts the drift facts + the
GBNF grammar (`assets/grammar.gbnf`) to it; the decode-time pin is the
grammar itself.

## 2 · compile + reconcile once, by hand

```
git clone https://github.com/theapk/astrid.do && cd astrid.do
sudo mkdir -p /etc/astrid /var/lib/astrid
python3 tools/charter_compile.py charter/example.yaml charter/example.json
sudo install -m 0644 charter/example.json /etc/astrid/charter.json
python3 tools/reconcile.py /etc/astrid/charter.json > /var/lib/astrid/drift.json
```

`reconcile.py` audits *your* box against the compiled charter and writes
the drift report to stdout — redirect it wherever you keep state; this is
the file the hourly loop rewrites. One charter path everywhere:
`/etc/astrid/charter.json`.

Exit codes are the contract: `0` every invariant holds, `1` drift reported,
`2` bad usage or a missing file. The shipped `charter/example.yaml`
describes a generic TEST-NET machine, so on a fresh box the first run is
*expected* to come back `severity: high` / `invariant_broken: true` / `1`,
naming whatever isn't there yet (ports not listening, container runtime
present). That report is the tool working, not a broken install — point
the charter at your real machine and the same command goes quiet.

## 3 · wire the hourly loop

```
sudo mkdir -p /opt/astrid
sudo cp -r tools assets /opt/astrid/
sudo cp install/units/*.service install/units/*.timer /etc/systemd/system/
sudo install -m 0755 install/astrid-cadence.sh.example /usr/local/bin/astrid-cadence.sh
sudo systemctl daemon-reload
sudo systemctl enable --now astrid-reconcile.timer astrid-ship.timer
```

The wrapper reads its wiring from env (defaults shown, all of them the
shipped values):

| var | meaning | default |
|---|---|---|
| `ASTRID_TOOLS` | installed `tools/` dir | `/opt/astrid/tools` |
| `ASTRID_CHARTER` | compiled charter path | `/etc/astrid/charter.json` |
| `ASTRID_GRAMMAR` | GBNF for the plan leg | `/opt/astrid/assets/grammar.gbnf` |
| `ASTRID_ALERT_CHAT` / `ASTRID_ALERT_TOKEN` | drift alert destination (Telegram-style HTTP POST) | *must set the chat*; token file `/etc/astrid/alert.token` (0600) |
| `ASTRID_WAREHOUSE_HOST` | off-box backup target for the ship leg | `warehouse.example.invalid` |

Alert wiring is a plain `curl` to a chat API — swap in any webhook or drop
a no-op and you still get the drift report file.

Optional: `install/astrid-backup.sh.example` is the charter's `backups:` block
as a script — `/var/backups/astrid/{home,etc}-YYYY-MM-DD.tar.gz`, `gzip -t`
verified, keep-last-7 — for the `astrid-backup.service`/`.timer` pair. The
ship leg is the off-box copy; this one is the copy you can restore without it.

## 4 · the apply word

Gate a plan like the examples show:

```
python3 tools/plan.py /var/lib/astrid/drift.json /var/lib/astrid/plan.json
python3 tools/gate.py /var/lib/astrid/plan.json /etc/astrid/charter.json
```

Nothing in this repo mutates your machine on its own; `apply` runs only
when a human types the word, and irreversible changes want the word twice.
