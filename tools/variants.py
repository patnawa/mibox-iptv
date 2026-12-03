#!/usr/bin/env python3
"""For every candidate core that has no working stream, emit its other feeds as
extra probe candidates (different quality labels, different stream ids)."""
import json, re, sys
from collections import defaultdict

ROOT = "/home/alpha/Desktop/iptv"
CAT = json.load(open(f"{ROOT}/tools/portal_catalog.json"))
cands = json.load(open("/tmp/portal/portal_cands.json"))
results = json.load(open("/tmp/portal/portal_results.json"))
base, user, pw = CAT["base"], CAT["user"], CAT["pass"]

state = defaultdict(list)
for c, r in zip(cands, results):
    state[c["core"]].append((c, r))

tried = {str(c["stream_id"]) for c in cands}
out = []
for core, rows in state.items():
    worked = any(r and r.get("ok") for _, r in rows)
    if worked:
        continue
    cat = rows[0][0]["cat"]
    family = rows[0][0]["family"]
    # all catalogue entries belonging to this category that match the core words
    needle = re.sub(r"\s+", " ", core).strip().lower()
    pool = []
    for c in CAT["categories"]:
        if c["name"] != cat:
            continue
        for s in c["streams"]:
            nm = re.sub(r"\s+", " ", s["name"] or "").strip()
            if needle in nm.lower() and str(s["id"]) not in tried:
                pool.append({**s, "name": nm})
    pool.sort(key=lambda s: (-("fhd" in s["name"].lower()), -("hd" in s["name"].lower()),
                             len(s["name"])))
    for s in pool[:4]:
        out.append({"name": s["name"], "core": core, "family": family, "cat": cat,
                    "kind": "portal", "stream_id": s["id"],
                    "url": f"{base}/{user}/{pw}/{s['id']}"})
json.dump(out, open(sys.argv[1] if len(sys.argv) > 1 else "/tmp/portal/variant_cands.json", "w"), indent=1)
print(len(out), "variant candidates for", len({c['core'] for c in out}), "failed channels")
