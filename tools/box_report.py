#!/usr/bin/env python3
"""Summarise the on-device verification output: which channels the box really pulls."""
import sys
from collections import Counter

path = sys.argv[1] if len(sys.argv) > 1 else "/tmp/boxverify_out.txt"
ok, weak, dead = [], [], []
for line in open(path, encoding="utf-8", errors="replace"):
    line = line.rstrip("\n")
    if "|" not in line:
        continue
    name, rest = line.rsplit("|", 1)      # names may contain "|"
    parts = [name, rest]
    fields = parts[1].split()
    if len(fields) < 3:
        dead.append((name, parts[1]))
        continue
    code, size, speed = fields[0], fields[1], fields[2]
    if code == "NODEDIRECT":
        dead.append((name, "no redirect"))
        continue
    try:
        size, speed = float(size), float(speed)
    except ValueError:
        dead.append((name, code))
        continue
    kbps = speed * 8 / 1000
    if code == "200" and size > 1_000_000 and kbps > 1200:
        ok.append((name, kbps))
    elif code == "200" and size > 300_000:
        weak.append((name, kbps))
    else:
        dead.append((name, f"http {code} {int(size)}B"))
print(f"box verification: {len(ok)} strong, {len(weak)} weak, {len(dead)} dead")
if weak:
    print("weak (may stutter on 2 GB box):", ", ".join(n for n, _ in weak[:15]))
if dead:
    print("dead on the box:", ", ".join(n for n, _ in dead[:20]))
