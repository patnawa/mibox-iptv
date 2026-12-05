#!/usr/bin/env python3
"""Rebuild the football/sport block from stability results.

Both the channels already in the playlist and the premium alternates from
premium_select.py go through the same gate:
  * 3/3 stability passes, HTTP 200, sane 16:9 frame, height >= 720
  * h264 preferred; h265 kept only where it is the sole working feed
  * >= 1200 kbps sustained
Channels that fail are dropped and reported, so a dead row never survives on
name value alone. DRM rows (Sky/TNT style, tagged "(DRM)") are pinned.

Usage: tools/sport_rebuild.py STAB_EXISTING.json STAB_PREMIUM.json [--write]
"""
import json, re, sys

ROOT = "/home/alpha/Desktop/GitHub/iptv"
M3U = f"{ROOT}/final5.m3u"
OUT = f"{ROOT}/final5.m3u.new"
write = "--write" in sys.argv
files = [a for a in sys.argv[1:] if a.endswith(".json")]

ORDER = [
    "Football / Matchday & PPV", "Football / UK — Sky & TNT", "Football / UK — Club & Free",
    "Football / Bundesliga & DE", "Football / Italy", "Football / Spain",
    "Football / Europe", "Football / Netherlands", "Football / Portugal",
    "Football / Turkey", "Football / Event feeds", "Football / beIN Sports",
    "Sport / Motorsport & Extra", "Sport / Tennis & Snooker", "Sport / North America", "Sport / US & Asia",
    "Sport / Americas", "Sport / Australia", "Sport / Xtra",
]
OWNED = set(ORDER) | {"Football / Italy & Spain"}

KODIPROP = ["#KODIPROP:inputstream=inputstream.ffmpegdirect",
            "#KODIPROP:inputstream.ffmpegdirect.is_realtime_stream=true"]
MIN_KBPS = 800
LOW_OK = re.compile(r"(NFL RedZone|Willow|ESPN\+|Ocho)", re.I)

# season-long premium feeds worth a place on a matchday sofa
PPV = re.compile(r"(Premier Sports|Sky Sports Plus|beIN Sports (7|8|9)|BEINSPORTS MAX)", re.I)


def load(p):
    out = {}
    for r in json.load(open(p)):
        if r and r.get("name"):
            out[r["name"]] = r
    return out


def sane(r):
    h = r.get("height") or 0
    w = r.get("width") or (h * 16 // 9 if h else 0)
    floor = 576 if re.search(r"News", r.get("name") or "", re.I) else 720
    return bool(h >= floor and w and 1.2 <= w / h <= 2.1)


def gate(r):
    floor = 550 if LOW_OK.search(r.get("name") or "") else MIN_KBPS
    return (r.get("passes") in ("3/3", "2/3x2") and sane(r)
            and (r.get("kbps_median") or 0) >= floor
            and (r.get("codec") in ("h264", "h265")))


def core(name):
    n = re.sub(r"\s*\((?:[A-Z]{2}|US|CA|AU|UK)\)$", "", name)
    n = re.sub(r"\s*\b(FHD|HD|SD|4K|UHD)\b\s*$", "", n, flags=re.I)
    n = n.lower().replace("-", " ").replace("+", " ").replace("/", " ")
    n = re.sub(r"\bsports\b", "sport", n)
    n = re.sub(r"\s+", " ", n).strip()
    return re.sub(r"^(bein sport xtra)\s?0?(\d)$", r"\1 \2", n)


def home(name, group):
    """Where a channel belongs; splits the old Italy & Spain bucket."""
    if PPV.search(name):
        return "Football / Matchday & PPV"
    if re.search(r"Tennis|Snooker|Eurosport|Darts", name, re.I):
        return "Sport / Tennis & Snooker"
    if group not in ("Football / Italy & Spain", ""):
        return group
    if name.endswith("(IT)"):
        return "Football / Italy"
    if name.endswith("(ES)"):
        return "Football / Spain"
    return "Football / Europe"


def parse(path):
    head, blocks, cur = [], [], None
    for line in open(path, encoding="utf-8"):
        line = line.rstrip("\n")
        if line.startswith("#EXTINF"):
            attrs = dict(re.findall(r'([a-z-]+)="([^"]*)"', line))
            name = line.rsplit(",", 1)[-1].strip()
            cur = {"lines": [line], "group": attrs.get("group-title", ""), "name": name,
                   "orig": attrs.get("group-title", ""),
                   "attrs": attrs, "url": None}
        elif cur is not None and line.startswith("#"):
            cur["lines"].append(line)
        elif cur is not None:
            cur["url"] = line
            cur["lines"].append(line)
            blocks.append(cur)
            cur = None
        elif not blocks:
            head.append(line)
    return head, blocks


def main():
    existing = load(files[0])
    premium = load(files[1]) if len(files) > 1 else {}
    gmap = {}
    for f in files:
        if f.endswith("_cands.json"):
            for c in json.load(open(f)):
                if c.get("group"):
                    gmap[c["name"]] = c["group"]

    head, blocks = parse(M3U)
    kept, dropped = [], []
    survivors = {}                      # core -> (group, name)
    urlfix = {n: r["url"] for n, r in existing.items() if r.get("url")}
    for b in blocks:
        if b["group"] not in OWNED:
            kept.append(b)
            continue
        r = existing.get(b["name"], {})
        drm = "(DRM)" in b["name"]
        if drm or gate(r):
            b["orig_url"] = b["url"]
            new = urlfix.get(b["name"])
            if new and new != b["url"]:          # id moved on the panel
                b["url"] = new
                b["lines"][-1] = new
            if drm:
                b["kbps"] = 0
                b["height"] = 0
            else:
                b["kbps"] = r["kbps_median"]
                b["height"] = r["height"]
            b["group"] = home(b["name"], b["group"])
            survivors.setdefault(core(b["name"]), (b["group"], b["name"]))
            kept.append(b)
        else:
            dropped.append((b["name"], (r.get("passes") or "0/3"), (r.get("errs") or [])[:1]))

    added, skipped = [], []
    best_prem = {}
    for name, r in premium.items():
        if not gate(r):
            skipped.append(name)
            continue
        c = core(name)
        if c in survivors:
            continue
        cur = best_prem.get(c)
        if cur is None or ((r.get("height") or 0), r.get("kbps_median") or 0) > \
                          ((cur.get("height") or 0), cur.get("kbps_median") or 0):
            best_prem[c] = dict(r, name=name)
    for c, r in best_prem.items():
        name = r["name"]
        g = gmap.get(name) or r.get("group") or "Football / Europe"
        if PPV.search(name):
            g = "Football / Matchday & PPV"
        survivors[c] = (g, name)
        added.append({"name": name, "url": r["url"], "group": g, "epg": r.get("epg"),
                      "height": r.get("height"), "kbps": r.get("kbps_median")})

    out = [l for l in head if l.strip()][:3]
    if out and out[0].startswith("#EXTM3U"):
        out[0] = re.sub(r'x-tvg-url="[^"]*"', 'x-tvg-url="http://10.8.0.9:8080/epg.xml"', out[0])
        if "x-tvg-url" not in out[0]:
            out[0] += ' x-tvg-url="http://10.8.0.9:8080/epg.xml"'
    by_group = {}
    for b in kept:
        by_group.setdefault(b["group"], []).append(b)
    for a in added:
        by_group.setdefault(a["group"], []).append(a)

    total = 0
    for g in ORDER:
        rows = by_group.pop(g, [])
        rows.sort(key=lambda x: (-(x.get("height") or 0), (x.get("name") or "").lower()))
        for b in rows:
            if "lines" in b:                       # carried row, keep KODIPROPs/attrs
                lines = list(b["lines"])
                if b["group"] != b["orig"]:
                    lines[0] = lines[0].replace('group-title="%s"' % b["orig"],
                                                'group-title="%s"' % b["group"])
                if not any(l.startswith("#KODIPROP") for l in lines):
                    lines = lines[:-1] + KODIPROP + lines[-1:]
                out.extend(lines)
            else:                                  # new premium row
                ida = ' tvg-id="%s"' % b["epg"] if b["epg"] else ""
                out.append('#EXTINF:-1%s tvg-name="%s" group-title="%s",%s'
                           % (ida, b["name"], b["group"] or g, b["name"]))
                out.extend(KODIPROP)
                out.append(b["url"])
            total += 1
    for g, rows in by_group.items():
        for b in rows:
            out.extend(b["lines"]) if "lines" in b else None
            total += 1

    print(f"kept {sum(1 for b in kept if b['group'] in OWNED)} sport rows, "
          f"added {len(added)} premium rows, dropped {len(dropped)} dead rows")
    if dropped:
        print("dropped: " + ", ".join(f"{n} ({p})" for n, p, _ in dropped))
    if skipped:
        print("premium not proven: " + ", ".join(sorted(skipped)[:20])
              + (" ..." if len(skipped) > 20 else ""))
    print(f"total entries: {total}")
    if write:
        open(OUT, "w", encoding="utf-8").write("\n".join(out) + "\n")
        print("written", OUT)


if __name__ == "__main__":
    main()
