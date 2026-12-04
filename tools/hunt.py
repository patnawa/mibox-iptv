#!/usr/bin/env python3
"""Build probe candidates for two jobs:

  hunt.py alternates OUT.json   -> other feeds of valuable channels that are dead
                                   or absent (ESPN, NBA TV, NFL Network, Sportsnet,
                                   Sky Calcio), searched across every catalogue.
  hunt.py variety OUT.json      -> deliberate breadth: Al Jazeera (AR/EN), SuperSport
                                   (Africa/ZA), Australia, LatAm.

Nothing already in final5.m3u and nothing already rejected in a previous audit is
proposed. Every survivor still has to pass stability.py before it is merged.
"""
import json, re, sys

ROOT = "/home/alpha/Desktop/iptv"
CAT = json.load(open(f"{ROOT}/tools/portal_catalog.json"))
byname = {str(c["id"]): c for c in CAT["categories"]}
base, user, pw = CAT["base"], CAT["user"], CAT["pass"]

PL = f"{ROOT}/final5.m3u"
AUDIT = "/tmp/portal/audit.json"

# category id -> substrings to look for
ALTERNATES = {
    "1611": ["AU| ESPN 1 FHD", "AU| ESPN 2"],
    "959":  ["DSTV| ESPN FHD", "DSTV| ESPN 2 FHD"],
    "1734": ["MX| ESPN 1", "MX| Espn 2"],
    "34":   ["BR| ESPN HD", "BR| ESPN 2 HD"],
    "1735": ["ARG| ESPN", "ARG| ESPN 2", "ARG| ESPN 3"],
    "976":  ["CA|NBA TV", "CA|NFL Network HD", "CA|Sportsnet One HD",
             "CA|Sportsnet Ontario HD", "CA|Sportsnet Pacific HD", "CA|Sportsnet 360 HD",
             "CA|Sportsnet East HD", "CA|Sportsnet West HD", "CA|SPORTSNET WORLD",
             "CA|SPORTSNET PPV", "CA|Sportsnet News"],
    "1975": ["CA-VIP| NBA TV", "CA-VIP| NFL Network", "CA-VIP| Sportsnet East",
             "CA-VIP| Sportsnet ONE", "CA-VIP| Sportsnet Ontario", "CA-VIP| Sportsnet Pacific",
             "CA-VIP| Sportsnet West"],
    "1867": ["SKY SPORT CALCIO FHD", "SKY CALCIO 1 FHD", "SKY CALCIO 2 FHD", "SKY CALCIO 3 FHD",
             "SKY CALCIO 4 FHD", "SKY CALCIO 5 FHD", "SKY CALCIO 6 FHD", "SKY CALCIO 7 FHD",
             "SKY CALCIO 1 HD", "SKY CALCIO 2 HD", "SKY CALCIO 3 HD", "SKY CALCIO 4 HD"],
}

VARIETY = {
    "461":  ["AL JAZEERA ARABIC FHD", "AL JAZEERA ARABIC HD", "AL JAZEERA MUBASHER"],
    "1849": ["AL JAZEERA DOCUMENTARY FHD"],
    "976":  ["CA|Al Jazeera English"],
    "28":   ["SuperSport 1 HD", "SuperSport 2 HD", "SuperSport 3 HD", "SuperSport 4 HD",
             "SuperSport 7 HD", "SuperSport 8 HD", "SuperSport 9 HD", "SuperSport 10 HD"],
    "959":  ["DSTV| SuperSport Football FHD", "DSTV| SuperSport Premier League FHD",
             "DSTV| SuperSport LaLiga FHD", "DSTV| SuperSport Cricket FHD",
             "DSTV| SuperSport Rugby FHD", "DSTV| SuperSport Variety 1 FHD",
             "DSTV| SuperSport Action FHD", "DSTV| SuperSport MotorSport HD"],
    "1611": ["AU| Channel 7 HD", "AU| Channel 9 GEM HD", "AU| Channel 10",
             "AU| ABC One HD", "AU| SBS HD", "AU| NITV", "AU| Sky News Extra 1 FHD",
             "AU| Fuel FHD", "AU| Outdoor FHD", "AU| PAC 12 FHD", "AU| ACC TV"],
    "1734": ["MX| AMX Noticias HD", "MX| DW Español FHD", "MX| Fox Sports 1",
             "MX| Fox Sports 2", "MX| Fox Sports 3"],
    "34":   ["BR| SporTV HD", "BR| Globe News HD", "BR| Band News HD"],
    "1735": ["ARG| TYC SPORTS", "ARG| TNT Sports HD", "ARG| TV Publica"],
    "31":   ["EC| CANAL DEL FUTBOL HD", "PR| Movistar Deportes"],
}


def norm(n):
    n = n.lower()
    n = re.sub(r'\[[^\]]*\]', ' ', n)
    n = re.sub(r'\b(uhd|fhd|hd|sd|h\.?265|hevc|4k|\+1|en|es|fr|de|it|pt|nl|tr|us|uk|usa|ca|au|ar)\b', ' ', n)
    n = re.sub(r'[^a-z0-9]+', ' ', n)
    return re.sub(r'\s+', ' ', n).strip()


def score(n):
    s, low = 0, n.lower()
    for k, v in (("fhd", 40), ("hd", 22), ("4k", 12), ("uhd", 10)):
        if k in low:
            s += v
    if re.search(r'\b(uhd|4k)\b', low):
        s += 5
    if "h.265" in low or "hevc" in low:
        s -= 6
    if re.search(r'\bsd\b', low):
        s -= 30
    return s


present = set()
for line in open(PL, encoding="utf-8"):
    m = re.match(r'#EXTINF:.*?,(.*)$', line.strip())
    if m:
        present.add(norm(m.group(1)))

tried = set()
try:
    for r in json.load(open(AUDIT)):
        tried.add(str(r["stream_id"]))
except Exception:
    pass

spec = ALTERNATES if (len(sys.argv) > 1 and sys.argv[1] == "alternates") else VARIETY
out, seen = [], set()
for cid, cores in spec.items():
    c = byname.get(str(cid))
    if not c:
        print("  missing category", cid)
        continue
    for core in cores:
        hits = [s for s in c["streams"]
                if core.lower() in re.sub(r"\s+", " ", s["name"] or "").lower()
                and str(s["id"]) not in tried]
        if not hits:
            continue
        best = max(hits, key=lambda s: score(s["name"]))
        key = norm(best["name"])
        if key in present or key in seen:
            continue
        seen.add(key)
        out.append({"name": re.sub(r"\s+", " ", best["name"]).strip(), "core": core,
                    "cat": c["name"], "stream_id": best["id"], "epg": best.get("epg"),
                    "kind": "portal", "url": f"{base}/{user}/{pw}/{best['id']}"})

json.dump(out, open(sys.argv[2], "w"), indent=1)
print(f"{len(out)} candidates")
for s in out:
    print(f"  {s['stream_id']:>7} {s['name'][:50]:52s} {s['cat'][:22]}")
