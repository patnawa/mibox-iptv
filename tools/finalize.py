#!/usr/bin/env python3
"""Last pass before the playlist ships.

  * inside Documentaries, a channel that exists in an English (UK/US) feed does not
    also need its FR/NL/DE/PT/IT twin
  * no exact duplicate rows (same name and url)
  * keeps the group order and every other line untouched

  finalize.py IN.m3u OUT.m3u
"""
import re, sys
from collections import OrderedDict

LANG = re.compile(r"\s*\((?P<lang>UK|US|FR|NL|DE|PT|IT|ES|TR|PL|SE|DK|NO)\)\s*$")
DOC_GROUPS = ("Documentaries", "Documentaries (US)")


def base_of(name):
    m = LANG.search(name)
    return (name[:m.start()].strip(), m.group("lang")) if m else (name, None)


def main(src, dst):
    lines = open(src, encoding="utf-8").read().splitlines()
    head = [l for l in lines if l.startswith("#EXTM3U")][:1]
    rows, cur = [], None
    for s in lines:
        if s.startswith("#EXTINF"):
            cur = {"extinf": s, "props": [], "group": (re.search(r'group-title="([^"]*)"', s) or [None, ""])[1],
                   "name": s.rsplit(",", 1)[-1].strip()}
        elif s.startswith("#KODIPROP") and cur is not None:
            cur["props"].append(s)
        elif s and not s.startswith("#") and cur is not None:
            cur["url"] = s
            rows.append(cur)
            cur = None

    english = set()
    for r in rows:
        if r["group"] in DOC_GROUPS:
            b, lang = base_of(r["name"])
            if lang in ("UK", "US", None):
                english.add(b.lower())

    kept, dropped, seen = [], [], set()
    for r in rows:
        key = (r["name"], r["url"])
        if key in seen:
            continue
        b, lang = base_of(r["name"])
        if r["group"] in DOC_GROUPS and lang in ("FR", "NL", "DE", "PT", "IT", "ES", "TR", "PL") \
                and b.lower() in english:
            dropped.append(r["name"])
            continue
        seen.add(key)
        kept.append(r)

    out = list(head)
    for r in kept:
        out.append(r["extinf"])
        out.extend(r["props"])
        out.append(r["url"])
    open(dst, "w", encoding="utf-8").write("\n".join(out) + "\n")
    print("%d -> %d entries (%d duplicates, %d non-English doc twins dropped)"
          % (len(rows), len(kept), len(rows) - len(kept) - len(dropped), len(dropped)))
    if dropped:
        print("  dropped:", ", ".join(dropped))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
