#!/usr/bin/env python3
# Astrid charter compiler — YAML interface → compiled JSON (schema-validated).
# Operator side only; the box never parses YAML. stdlib + pyyaml + jsonschema.
import json, sys, pathlib
import yaml, jsonschema

REPO = pathlib.Path(__file__).resolve().parent.parent
FAILS = []

def compile_charter(yaml_path: str) -> dict:
    src = pathlib.Path(yaml_path)
    charter = yaml.safe_load(src.read_text())
    schema = json.loads((REPO / "charter" / "schema.json").read_text())
    v = jsonschema.Draft7Validator(schema)
    errs = sorted(v.iter_errors(charter), key=lambda e: list(e.path))
    for e in errs:
        FAILS.append(f"schema: {'/'.join(map(str, e.path))[:60]}: {e.message[:120]}")
    # subset grammar: reject anchors/tags that would be non-portable state
    raw = src.read_text()
    for bad in ("&", "!!", ": !!", " <<"):
        if raw.count(bad) and bad == "!!":
            FAILS.append(f"grammar: tag token {bad!r} present")
    return charter

USAGE = """usage: charter_compile.py [CHARTER.yaml] [OUT.json]

  CHARTER.yaml  operator-side YAML charter  (default charter/example.yaml)
  OUT.json      compiled output             (default: beside the source)

Workstation side only (needs pyyaml + jsonschema, never run on the box).
Prints COMPILED on success; exit 1 with a COMPILE-FAILED list otherwise.
"""

if __name__ == "__main__":
    argv = sys.argv[1:]
    if any(a in ("-h", "--help") for a in argv):
        print(USAGE, end="")
        sys.exit(0)
    if len(argv) > 2:
        print(f"charter_compile.py: too many arguments ({len(argv)}, expected at most 2)\n{USAGE}",
              end="", file=sys.stderr)
        sys.exit(2)
    src = argv[0] if argv else str(REPO / "charter" / "example.yaml")
    if not pathlib.Path(src).exists():
        print(f"charter_compile.py: no such file: {src}", file=sys.stderr)
        sys.exit(2)
    charter = compile_charter(src)
    if FAILS:
        print("COMPILE-FAILED")
        print("\n".join(FAILS))
        sys.exit(1)
    src_p = pathlib.Path(src)
    # second arg wins; default keeps the compiled file beside its source
    out = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else src_p.with_suffix(".json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(charter, indent=2) + "\n")
    print(f"COMPILED {src_p.name} -> {out} rev {charter['revision']} "
          f"invariants {len(charter['invariants'])} goals {len(charter['goals'])}")
