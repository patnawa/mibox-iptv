#!/usr/bin/env python3
"""Convert an extended M3U into probe.py candidates (direct)."""
import json, re, sys
src, out = sys.argv[1], sys.argv[2]
c = []
for line in open(src, encoding="utf-8"):
    line = line.strip()
    m = re.match(r'#EXTINF:.*?,(.*)$', line)
    if m:
        cur = m.group(1)
    elif line and not line.startswith("#"):
        c.append({"name": cur, "url": line, "kind": "direct"})
json.dump(c, open(out, "w"))
print(len(c), "candidates ->", out)
