#!/bin/sh
# Pull the live astrid plane state from the box and publish it as the demo snapshot.
# Runs on the NUC; the public demo only ever reads the resulting file.
set -eu
BOX="${ASTRID_BOX:-bot@100.120.88.60}"
DEST_HOST="${DEMO_HOST:-root@155.138.137.117}"
DEST_DIR="${DEMO_DIR:-/opt/astrid-demo/data}"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

ssh -o BatchMode=yes -o ConnectTimeout=10 "$BOX" \
  'for f in drift plan reconcile-state ship-state; do
     echo "@@$f"; cat /var/lib/astrid/$f.json 2>/dev/null || echo "{}"; echo;
   done' > "$TMP/raw.txt"

python3 - "$TMP/raw.txt" "$TMP/state.json" <<'PY'
import json, sys
from datetime import datetime, timezone

raw = open(sys.argv[1], encoding="utf-8").read()
parts, key, buf = {}, None, []
for line in raw.splitlines():
    if line.startswith("@@"):
        if key:
            parts[key] = "\n".join(buf)
        key, buf = line[2:].strip(), []
    else:
        buf.append(line)
if key:
    parts[key] = "\n".join(buf)

def j(name):
    try:
        return json.loads(parts.get(name) or "{}")
    except Exception:
        return {}

drift, plan, rec, ship = j("drift"), j("plan"), j("reconcile-state"), j("ship-state")
state = {
    "captured_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    "charter_revision": drift.get("charter_revision") or plan.get("charter_revision"),
    "drift": drift,
    "plan": plan,
    "reconcile": rec,
    "ship_state": ship,
}
json.dump(state, open(sys.argv[2], "w", encoding="utf-8"), indent=1)
print("captured", state["captured_at"], "rev", state["charter_revision"],
      "drift", drift.get("severity"), "ship_fresh", (drift.get("facts") or {}).get("ship", {}).get("fresh"))
PY

scp -q -o BatchMode=yes "$TMP/state.json" "$DEST_HOST:$DEST_DIR/state.json.new"
ssh -o BatchMode=yes "$DEST_HOST" "mv $DEST_DIR/state.json.new $DEST_DIR/state.json"
