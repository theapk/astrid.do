<p align="center"><img src="assets/banner.png" alt="astrid — a requirements-file server" width="960"></p>

<p align="center"><img src="assets/system.png" alt="the reconciliation loop: charter → compile → reconcile → drift report → stem (grammar-pinned) → gate → apply/refuse → re-freeze" width="960"></p>

# astrid — a requirements-file server

**The sheet, live: [astrid.do](https://astrid.do)** — one page, six sheets, no JS,
no tracking, no third-party requests (the fonts ship with it).

Machines like this are **AS — an Astrid Server, not an OS**. One charter file
declares the whole box; the machine reconciles to it forever; the brain holds
zero root.

<p align="center"><a href="assets/astrid-listening.gif"><img src="assets/astrid-listening.gif" alt="the face in her listening state" width="420"></a></p>

This is her — the face of the box, captured mid-listening. Her eyes carry the
state (listening green / thinking amber / speaking blue) and nothing else
shows: no chrome, no glow, just the face and what it is doing.

A charter is an honest text file: every line is a true statement about the
machine *today* — network, services, firewall, backups, even the small models
that live on disk with their sha256s pinned into the file. It compiles to
schema-validated JSON; anything that can't map onto a real mechanism that
exists today gets cut (the compile-today law). A stdlib-only reconciler checks
every invariant against the live machine on a timer. When drift is caught, an
on-box model drafts a repair plan — pinned at decode time so it can never
exempt itself from the review gate, and checked by a deterministic gate that
only admits steps whose targets the reconciler actually observed.

## Artifacts

| artifact | file | what it is |
|---|---|---|
| worked example charter | `charter/example.yaml` | a generic machine, TEST-NET values — mirror it against real facts |
| schema | `charter/schema.json` | Draft 7; the compiler enforces it |
| format rules | `charter/format.md` | the whole YAML subset, one page |
| reconciliation contract | `charter/contract.md` | the loop: compile → reconcile → plan → gate → apply → re-freeze |
| compiler | `tools/charter_compile.py` | YAML → schema-validated JSON (operator side) |
| reconcile | `tools/reconcile.py` | stdlib-only invariant checks on the box |
| plan | `tools/plan.py` | drafts drift-repair plans via a loopback llama-server, GBNF-pinned |
| gate | `tools/gate.py` | autonomy L-levels + fabrication cross-check; never asks the model |
| ship | `tools/ship.py` | nightly off-box copy, sha-verified on the receive side |
| cadence | `tools/cadence.sh` | timer glue: hourly reconcile, daily ship, transition-only alerts |

## The face

Behind the charter sits a working companion face, built with the same
stdlib-only discipline:

- **States in the eyes** — idle, listening, thinking, speaking; captions and
  content lanes for everything else. Flat by law: no gradients, no glow.
- **Voice, end to end, on-box** — mic → VAD → speech-to-text → the on-box stem
  model → text-to-speech, all serviced by the same small models the charter
  pins by sha. Prepare-all synthesis and sub-100 ms barge-in make the
  conversation feel live.
- **Show lanes** — spoken asks and hotkeys summon live content instead of
  answers: gauge panels for CPU/RAM/disk/services, a 3D map of the filesystem
  and services with real-data color tiers and a per-node detail panel, and a
  real terminal session that runs as an unprivileged user.
- **No remote calls** — the face is one Python process and one HTML page;
  the heavy libs (3D graph, terminal emulator) are vendored, not fetched.

`assets/astrid-idle.png` is the face at rest at full width.

## Why the gate exists

On run #2 of the reference box, the small model confidently proposed deleting a
backup file that did not exist — a plausible-looking filename pattern-matched
into reality. The gate is the layer between the model and the filesystem: a
delete target must exist AND appear in the reconciler's own candidate list.
The model can word the plan; it cannot decide what is true.

## Getting started

1. Write a charter of a machine you control, mirroring `charter/example.yaml`
   (every line true *today*, placeholders replaced, secrets as file pointers
   only).
2. Compile: `python3 tools/charter_compile.py` → schema-validated JSON.
3. Put the compiled charter and `tools/reconcile.py` on the box; run the
   reconciler (hourly timer works well) and wire its output to your own alert
   lane.
4. If you want the plan leg: serve a small model on loopback, feed the
   reconciler's hints through `tools/plan.py`, and keep the gate between the
   model and anything it touches.

Full copy-paste quickstart (timers, env wiring, serve command) lives in
[`install/README.md`](install/README.md); the models, their sizes and the
sha-pinning procedure are in [`docs/models.md`](docs/models.md). Minimum
hardware (2c/4t, 2 GB headless, 4 GB with the face — measured, no GPU) is in
[`docs/system-requirements.md`](docs/system-requirements.md).

## Repo map

```
charter/   example.yaml (worked example) · schema.json · format.md · contract.md
tools/     charter_compile · reconcile · plan · gate · ship · cadence
examples/  real captured artifacts: drift.json · plan.json · gate-verdict.json
           plan-delete.json · gate-verdict-delete.json (the two refusals)
install/   drop-in systemd units + cadence/backup wrappers + quickstart
assets/    grammar.gbnf (the decode-time pin) · banner · system diagram
           face capture (astrid-listening.gif) + idle still (astrid-idle.png)
docs/      models.md — stem/ASR models, sizes, sha law
           system-requirements.md — CPU/RAM/disk tiers, measured
```

## Laws worth restating

- **Compile-today** — no field may express a mechanism that doesn't exist on the box.
- **Secrets are pointers, not payloads** — on-box key material appears as
  path + mode + owner; values live outside the file.
- **A git diff of the charter IS the review surface** — one commit = one
  generation; the pointer is the rollback.
- **Autonomy is granted per domain** (L0 watch → L3 self-apply), and L3 is
  never granted in the worked example.

License: MIT.
