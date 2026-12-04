#!/usr/bin/env python3
"""Repeat-probe candidates to separate stable streams from lucky ones.

Runs probe.py over the list N times with a gap between passes. A channel that only
answers once (single-use edge, flapping origin, dead backup) scores below one that
answers every time. Output is ranked: passes, median kbps, resolution, codec.

Usage: tools/stability.py IN.json OUT.json [--passes 3] [--gap 45] [--secs 7]
"""
import json, os, statistics, subprocess, sys, time

inp, outp = sys.argv[1], sys.argv[2]
passes = int(sys.argv[sys.argv.index("--passes") + 1]) if "--passes" in sys.argv else 3
gap = int(sys.argv[sys.argv.index("--gap") + 1]) if "--gap" in sys.argv else 45
secs = float(sys.argv[sys.argv.index("--secs") + 1]) if "--secs" in sys.argv else 7

cands = json.load(open(inp))
runs = []
work = outp + ".pass"
for p in range(1, passes + 1):
    if os.path.exists(work):
        os.unlink(work)
    print(f"pass {p}/{passes}: probing {len(cands)}", flush=True)
    subprocess.run([sys.executable, "/home/alpha/Desktop/iptv/tools/probe.py", inp, work,
                    "--secs", str(secs), "--jobs", "1"], check=False)
    try:
        runs.append(json.load(open(work)))
    except Exception as e:
        print("  pass unreadable:", e)
        runs.append([{}] * len(cands))
    if p < passes:
        time.sleep(gap)

rows = []
for i, c in enumerate(cands):
    obs = [runs[p][i] if i < len(runs[p]) else {} for p in range(len(runs))]
    ok = [o for o in obs if o.get("ok")]
    kb = [o["kbps"] for o in ok if o.get("kbps")]
    hts = [o["height"] for o in ok if o.get("height")]
    cds = [o.get("codec") for o in ok if o.get("codec")]
    rows.append({
        "name": c["name"], "core": c.get("core"), "cat": c.get("cat"),
        "stream_id": c.get("stream_id"), "url": c["url"], "epg": c.get("epg"),
        "passes": f"{len(ok)}/{passes}",
        "rate": round(len(ok) / passes, 2),
        "kbps_median": round(statistics.median(kb)) if kb else 0,
        "height": max(hts) if hts else None,
        "codec": max(set(cds), key=cds.count) if cds else None,
        "errs": sorted({o.get("err") for o in obs if o.get("err")})[:3],
    })
rows.sort(key=lambda r: (-r["rate"], -(r["height"] or 0), -r["kbps_median"]))
json.dump(rows, open(outp, "w"), indent=1)
print(f"\n{'pass':>5} {'kbps':>6} {'res':>5} {'codec':>5}  name")
for r in rows:
    print(f"{r['passes']:>5} {r['kbps_median']:>6} {str(r['height'] or '?'):>5} "
          f"{str(r['codec'] or '?'):>5}  {r['name'][:56]}")
