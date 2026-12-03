#!/usr/bin/env python3
"""Keep the Thai groups alive and sharp.

Thai free-to-air sits on a handful of CDNs (thaimomo, byteark, v2h, x2.co.th) and often
publishes several renditions of the same channel. This collects every Thai stream found
in the public lists plus the ones already in the playlist, probes them, and replaces an
entry only when a working stream is at least as good.

  thai_build.py cands  -> /tmp/thai_cands.json   (feed to probe.py, jobs 8 is fine)
  thai_build.py merge  -> rewrites the Thai groups of final5.m3u from /tmp/thai_probed.json
"""
import json, os, re, sys

ROOT = "/home/alpha/Desktop/iptv"
M3U = os.path.join(ROOT, "final5.m3u")
OUT_M3U = os.path.join(ROOT, "final5.m3u.thai")
PROBED = "/tmp/thai_probed2.json"
CANDS = "/tmp/thai_cands.json"
LISTS = ["/tmp/th.m3u", "/tmp/tha.m3u", "/tmp/th_tha.m3u",
         "/tmp/thlists/kilirushi__iptv__th.m3u", "/tmp/th_digital.m3u",
         "/tmp/th_aria.m3u"]
THAI_GROUPS = ("Thai Free TV", "Thai Premium", "Thai")

NOISE = re.compile(r"\((\d{3,4}p|720|1080|[^)]*not 24/7[^)]*)\)|\[[^\]]*\]|\b(FHD|UHD|4K|HD|SD)\b", re.I)

def norm(name):
    s = (name or "").lower()
    s = NOISE.sub(" ", s)
    s = re.sub(r"[^a-z0-9\u0e00-\u0e7f]+", " ", s)
    return " ".join(s.split()).replace(" ", "")

def parse(path):
    """-> [(name, url, attrs)]"""
    out, cur = [], None
    for line in open(path, encoding="utf-8", errors="replace"):
        s = line.strip()
        if s.startswith("#EXTINF"):
            attrs = dict(re.findall(r'(\w[\w-]*)="([^"]*)"', s))
            cur = (s.rsplit(",", 1)[-1].strip(), attrs)
        elif s and not s.startswith("#") and cur:
            out.append((cur[0], s, cur[1]))
            cur = None
    return out

def cands():
    rows, seen = [], set()
    for path in LISTS:
        if not os.path.exists(path):
            continue
        for name, url, attrs in parse(path):
            if not url.startswith(("http", "rtmp", "rtsp")):
                continue
            if url in seen:
                continue
            seen.add(url)
            rows.append({"name": name, "key": norm(name), "url": url, "kind": "direct",
                         "tvg": attrs.get("tvg-id", "")})
    json.dump(rows, open(CANDS, "w"))
    from collections import Counter
    per = Counter(r["key"] for r in rows)
    print("%d Thai candidates over %d channel names" % (len(rows), len(per)))
    print("channels with 2+ variants:", sum(1 for v in per.values() if v > 1))

def score(r):
    h = r.get("height") or 0
    k = r.get("kbps") or 0
    return (1 if r.get("ok") else 0, min(h, 2160), k)

def merge():
    probed = json.load(open(PROBED))
    best = {}
    for r in probed:
        k = norm(r["name"])
        if r.get("ok") and (k not in best or score(r) > score(best[k])):
            best[k] = r
    lines = open(M3U, encoding="utf-8").read().splitlines()
    header = [l for l in lines if l.startswith("#EXTM3U")][:1]
    # rebuild entry list
    entries, cur = [], None
    for s in lines:
        if s.startswith("#EXTINF"):
            cur = {"extinf": s, "props": [], "url": None}
        elif s.startswith("#KODIPROP") and cur is not None:
            cur["props"].append(s)
        elif s and not s.startswith("#") and cur is not None:
            cur["url"] = s
            cur["name"] = s2 = re.sub(r"^.*,", "", cur["extinf"])
            cur["group"] = (re.search(r'group-title="([^"]*)"', cur["extinf"]) or [None, ""])[1]
            entries.append(cur); cur = None
    changed = kept = 0
    out = list(header)
    for e in entries:
        if e["group"] in THAI_GROUPS:
            k = norm(e["name"])
            b = best.get(k)
            if b and b["url"] != e["url"]:
                # replace the stream, keep the entry's identity
                e = dict(e, url=b["url"], props=[])
                if b.get("tvg") and 'tvg-id=' not in e["extinf"]:
                    e["extinf"] = e["extinf"].replace("#EXTINF:-1", '#EXTINF:-1 tvg-id="%s"' % b["tvg"], 1)
                changed += 1
            elif b:
                kept += 1
        out.append(e["extinf"])
        out.extend(e["props"])
        out.append(e["url"])
    # channels the Thai mux list carries that we did not: real broadcasters only
    EXTRAS = ["NBT 11 Central", "ASTV News 1", "TPTV", "Thai News", "ONE HD"]
    have = {norm(e["name"]) for e in entries}
    added = []
    for name in EXTRAS:
        b = best.get(norm(name))
        if not b or norm(name) in have:
            continue
        out.append('#EXTINF:-1 tvg-name="%s" group-title="Thai Free TV",%s' % (name, name))
        out.append(b["url"])
        added.append("%s (%sx%s)" % (name, b.get("width"), b.get("height")))
    open(OUT_M3U, "w", encoding="utf-8").write("\n".join(out) + "\n")
    print("thai: %d entries improved, %d already best, %d new -> %s"
          % (changed, kept, len(added), OUT_M3U))
    if added:
        print("  new:", ", ".join(added))

if __name__ == "__main__":
    (cands if sys.argv[1:2] == ["cands"] else merge)()
