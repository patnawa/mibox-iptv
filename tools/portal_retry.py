#!/usr/bin/env python3
"""Re-probe the portal candidates whose first attempt failed, one at a time.

The panel hands out a single-use edge token per open, so two concurrent probes of
the same user invalidate each other. Serial retries are the only honest measure.

  portal_retry.py [--limit N]
"""
import json, os, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from probe import probe_one

CANDS = "/tmp/portal/portal_cands.json"
RESULTS = "/tmp/portal/portal_results.json"

cands = json.load(open(CANDS))
results = json.load(open(RESULTS))
todo = [i for i, r in enumerate(results) if not r or not r.get("ok")]
limit = None
if "--limit" in sys.argv:
    limit = int(sys.argv[sys.argv.index("--limit") + 1])
if limit:
    todo = todo[:limit]
print("%d candidates to re-probe" % len(todo), flush=True)

for n, i in enumerate(todo, 1):
    c = cands[i]
    r = probe_one(c, secs=8)
    results[i] = r
    json.dump(results, open(RESULTS, "w"))
    print("%3d/%d %-38s %s %s" % (n, len(todo), c["core"][:38],
                                  "ok" if r.get("ok") else "BAD",
                                  "%sx%s %sk" % (r.get("width"), r.get("height"), r.get("kbps"))), flush=True)
    time.sleep(2)

ok = sum(1 for r in results if r and r.get("ok"))
print("now %d/%d ok" % (ok, len(results)))
