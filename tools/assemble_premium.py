#!/usr/bin/env python3
"""Rebuild the football and documentary groups from proven-working streams.

Input: probe results (one or more files, merged) for the candidates build_premium.py
emitted. For each target channel the best verified stream wins -- widest picture
first, then bitrate. Groups rebuilt here are listed in NEW_GROUPS; every other
group of the playlist is carried over untouched.

  assemble_premium.py RESULT.json [RESULT2.json ...]  ->  ../final5.m3u.new
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
M3U = os.path.join(ROOT, "final5.m3u")
OUT = os.path.join(ROOT, "final5.m3u.new")

# groups this script owns, in the order they should appear
NEW_GROUPS = ["Football / UK Sport", "Football / beIN", "LaLiga / Football", "Documentaries"]
REPLACED = set(NEW_GROUPS) | {"Premier League / UK Sport", "beIN Sports"}
# playlist order, new groups where the old ones stood
ORDER = ["Premium Movies", "Documentaries", "Movies & General", "Football / UK Sport",
         "Football / beIN", "LaLiga / Football", "World News HD", "Thai Premium",
         "Thai Free TV", "UK Live TV", "News & Sport", "4K / UHD"]

KODIPROP = ["#KODIPROP:inputstream=inputstream.ffmpegdirect",
            "#KODIPROP:inputstream.ffmpegdirect.is_realtime_stream=true"]


def entries_of(path):
    """-> (header lines, list of blocks as dicts with group/name/url/lines)"""
    head, blocks, cur = [], [], None
    for line in open(path, encoding="utf-8"):
        line = line.rstrip("\n")
        if not line.strip():
            continue
        if line.startswith("#EXTINF"):
            import re
            attrs = dict(re.findall(r'(\w[\w-]*)="([^"]*)"', line))
            name = line.rsplit(",", 1)[-1].strip()
            cur = {"lines": [line], "group": attrs.get("group-title", ""), "name": name,
                   "url": None, "attrs": attrs}
        elif cur is not None and line.startswith("#"):
            cur["lines"].append(line)
        elif cur is not None:
            cur["url"] = line
            cur["lines"].append(line)
            blocks.append(cur)
            cur = None
        else:
            head.append(line)
    return head, blocks


def rank(x):
    h = x.get("height") or 0
    w = x.get("width") or 0
    # a sane 16:9 frame beats a misparsed one; then wider, then faster
    sane = 1 if (h >= 400 and 1.2 <= (w / h if h else 0) <= 2.1) else 0
    return (sane, min(h, 2160), x.get("kbps") or 0)


def main():
    results = []
    for p in sys.argv[1:]:
        results.extend(json.load(open(p)))
    best = {}
    for r in results:
        if not r.get("ok"):
            continue
        k = r["name"]
        if k not in best or rank(r) > rank(best[k]):
            best[k] = r

    head, blocks = entries_of(M3U)
    kept = [b for b in blocks if b["group"] not in REPLACED]
    by_group = {}
    for b in kept:
        by_group.setdefault(b["group"], []).append(b)

    made = {}
    for name, r in best.items():
        made.setdefault(r["group"], []).append(r)

    out = [head[0]]
    missing = []
    total = 0
    for g in ORDER:
        if g in NEW_GROUPS:
            rows = sorted(made.get(g, []), key=lambda x: x["name"])
            if not rows:
                continue
            for r in rows:
                epg = (r.get("epg") or "").strip()
                idattr = ' tvg-id="%s"' % epg if epg else ""
                out.append('#EXTINF:-1%s tvg-name="%s" group-title="%s",%s'
                           % (idattr, r["name"], g, r["name"]))
                out.extend(KODIPROP)
                out.append(r["url"])
                total += 1
        for b in by_group.pop(g, []):
            out.extend(b["lines"])
            total += 1
    for g, bs in by_group.items():   # any group not in ORDER, kept as found
        for b in bs:
            out.extend(b["lines"])
            total += 1

    wanted = {r["name"] for r in best.values()}
    allnames = set()
    for g in NEW_GROUPS:
        allnames |= {r["name"] for r in made.get(g, [])}
    for p in sys.argv[1:]:
        for r in json.load(open(p)):
            if r["name"] not in allnames:
                missing.append(r["name"])

    open(OUT, "w", encoding="utf-8").write("\n".join(out) + "\n")
    print("premium groups: %d entries written, %d old entries dropped"
          % (sum(len(made.get(g, [])) for g in NEW_GROUPS),
             len(blocks) - len(kept)))
    print("playlist entries total: %d -> %s" % (total, OUT))
    if missing:
        print("no working stream for: " + ", ".join(sorted(set(missing))))


if __name__ == "__main__":
    main()
