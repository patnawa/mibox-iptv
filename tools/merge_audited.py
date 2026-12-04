#!/usr/bin/env python3
"""Merge stability-audited channels into final5.m3u.

Only rows at or above --min-rate pass. Entries are classified with the same tables
the normal build uses, then the playlist is rewritten grouped and sorted so the
insertions do not land as a random block at the end.

Usage: tools/merge_audited.py AUDIT.json [--min-rate 0.99]
"""
import json, re, sys

ROOT = "/home/alpha/Desktop/iptv"
sys.path.insert(0, f"{ROOT}/tools")
from build_playlist import classify, GROUP_ORDER, catalog  # noqa: E402

audit, pl = sys.argv[1], f"{ROOT}/final5.m3u"
min_rate = float(sys.argv[sys.argv.index("--min-rate") + 1]) if "--min-rate" in sys.argv else 0.99

lines = open(pl, encoding="utf-8").read().splitlines()
header = lines[0]
entries, cur = [], None
for line in lines[1:]:
    s = line.strip()
    if s.startswith("#EXTINF"):
        cur = s
    elif s.startswith("#KODIPROP"):
        cur += "\n" + s
    elif s and not s.startswith("#") and cur:
        entries.append({"raw": cur.split("\n")[0], "url": s,
                        "name": re.sub(r"^.*,", "", cur.split("\n")[0]),
                        "group": (re.search(r'group-title="([^"]*)"', cur) or [None, ""])[1]})
        cur = None

have = {e["name"].lower() for e in entries}
added = 0
for r in json.load(open(audit)):
    if r["rate"] < min_rate or r["name"].lower() in have:
        continue
    got = classify(r["core"] or r["name"], r["cat"], "sport")
    if not got:
        print("  unclassified:", r["name"], r["cat"])
        continue
    name, group = got
    if name.lower() in have:
        continue
    icon = (catalog.get(str(r["stream_id"])) or {}).get("icon") or ""
    attrs = f' tvg-name="{name}"'
    if icon:
        attrs += f' tvg-logo="{icon}"'
    attrs += f' group-title="{group}"'
    entries.append({"raw": f"#EXTINF:-1{attrs},{name}", "url": r["url"],
                    "name": name, "group": group, "new": True})
    have.add(name.lower())
    added += 1

out = [header]
order = GROUP_ORDER + [g for g in dict.fromkeys(e["group"] for e in entries) if g not in GROUP_ORDER]
for g in order:
    for e in sorted([x for x in entries if x["group"] == g], key=lambda x: x["name"].lower()):
        out += [e["raw"], e["url"]]
open(pl, "w", encoding="utf-8").write("\n".join(out) + "\n")
print(f"added {added}; playlist now {len(entries)} entries")
