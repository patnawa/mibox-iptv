#!/usr/bin/env python3
"""Pick candidate channels from catalogue areas the playlist does not cover yet.

Each core is matched as a substring in the category; the best variant of a core is
kept. Cores already present in final5.m3u (after normalising) are dropped, so this
only ever proposes genuinely new channels.

Usage: tools/select_stable.py OUT.json
"""
import json, re, sys

CAT = "/home/alpha/Desktop/iptv/tools/portal_catalog.json"
PL = "/home/alpha/Desktop/iptv/final5.m3u"
d = json.load(open(CAT))
base, user, pw = d["base"], d["user"], d["pass"]
byname = {c["id"]: c for c in d["categories"]}

# category id -> cores to look for
WANT = {
    # US sport
    "1909": ["[USA] ESPN HD", "[USA] ESPN2 HD", "[USA] ESPNews HD", "[USA] ESPNU HD",
             "[USA] FOX Sports 1 HD", "[USA] FOX Sports 2 HD", "[USA] NFL Network HD",
             "[USA] NFL RedZone HD", "[USA] NBA TV HD", "[USA] MLB Network HD",
             "[USA] NHL Network HD", "[USA] CBS Sports Network HD", "[USA] Tennis Channel HD",
             "[USA] Golf Channel HD"],
    # Canada sport
    "976": ["CA|TSN 1 HD", "CA|TSN 2 HD", "CA|TSN 3 HD", "CA|TSN 4 HD", "CA|TSN 5 HD",
            "CA|Sportsnet One HD", "CA|Sportsnet Ontario HD", "CA|Sportsnet Pacific HD",
            "CA|Sportsnet 360 HD", "CA|Sportsnet East HD", "CA|Sportsnet West HD",
            "CA|NBA TV HD", "CA|NFL Network HD", "CA|NHL Network HD", "CA|Golf Channel HD",
            "CA|Al Jazeera English"],
    # Australia sport
    "1611": ["AU| ESPN 1 FHD", "AU| ESPN 2 FHD", "AU| beIN Sports 1 FHD",
             "AU| Fox Sports 501 FHD", "AU| Fox Sports 502 FHD", "AU| Fox Sports 503 FHD",
             "AU| Fox Sports 504 FHD", "AU| Fox Sports 505 FHD", "AU| Fox Sports 506 FHD",
             "AU| NITV", "AU| SBS HD", "AU| Outdoor FHD"],
    # Italy / Spain football depth
    "1867": ["IT| SKY SPORT CALCIO HD", "IT| SKY SPORT FOOTBALL HD", "IT| SKY SPORT ARENA HD",
             "IT| SKY Sport Max HD", "IT| SKY SPORT 24 HD", "IT| RAI SPORT HD",
             "IT| SPORT ITALIA HD", "IT| TOP CALCIO 24 HD", "IT| EUROSPORT 1 HD"],
    "1666": ["ES| Movistar LALIGA FHD ES", "ES| Movistar LALIGA 1 FHD ES",
             "ES| Movistar LALIGA 2 FHD", "ES| M+DEPORTES FHD", "ES| #VAMOS FHD ES"],
    "38": ["ES| DAZN SPORTS 1 FHD ES", "ES| DAZN SPORTS 2 FHD ES",
           "ES| DAZN LALIGA FHD ES", "ES| DAZN F1 FHD ES"],
    "9": ["DE| DAZN 1 HD", "DE| DAZN 2 HD", "DE| Eurosport 1 HD"],
    # international news
    "461": ["AR|AL JAZEERA ARABIC NOW HD", "AR|AL JAZEERA ARABIC FHD", "AR|AL JAZEERA MUBASHER FHD",
            "AR|AL ARABIYA FHD", "AR|AL HADATH FHD",
            "AR|BBC Arabic", "AR|DW ARABIC HD", "AR|France 24 Arabic HD",
            "AR|AL MAYADEEN TV", "AR|AL AAN TV"],
    "1849": ["AR|AL JAZEERA DOCUMENTARY FHD"],
    "725": ["FR|FRANCE 24 HD", "FR|EURONEWS HD", "FR|BFM TV HD", "FR|CNEWS PRIME FHD",
            "FR|LCI HD", "FR|I24 NEWS HD", "FR|TV5MONDE INFO FHD"],
    # Americas sport
    "34": ["BR| ESPN HD", "BR| SporTV HD"],
    "1734": ["MX| Espn 2", "MX| Fox Sports 1", "MX| Fox Sports 2"],
    "1735": ["ARG| ESPN+", "ARG| TNT Sports HD"],
    # kids
    "93": ["FR|CARTOON NETWORK HD", "FR|BOOMERANG HD", "FR|DISNEY CHANNEL HD",
           "FR|DISNEY JUNIOR HD", "FR|NICKELODEON HD", "FR|NICK JUNIOR HD",
           "FR|TELETOON+ HD", "FR|CANAL J HD", "FR|GULLI HD", "FR|PIWI HD"],
}

def norm(n):
    n = n.lower()
    n = re.sub(r'\[[^\]]*\]', ' ', n)
    n = re.sub(r'\b(uhd|fhd|hd|sd|h\.?265|hevc|4k|\+1|en|es|fr|de|it|pt|nl|tr|us|uk|usa|ca|au|ar)\b', ' ', n)
    n = re.sub(r'[^a-z0-9]+', ' ', n)
    return re.sub(r'\s+', ' ', n).strip()

present = set()
for line in open(PL, encoding="utf-8"):
    m = re.match(r'#EXTINF:.*?,(.*)$', line.strip())
    if m:
        present.add(norm(m.group(1)))

def score(n):
    s, low = 0, n.lower()
    for k, v in (("fhd", 40), ("hd", 22), ("4k", 12), ("uhd", 10)):
        if k in low: s += v
    if re.search(r'\b(uhd|4k)\b', low): s += 5
    if "h.265" in low or "hevc" in low: s -= 6
    if re.search(r'\bsd\b', low): s -= 30
    return s

out, seen = [], set()
for cid, cores in WANT.items():
    c = byname.get(cid)
    if not c:
        continue
    for core in cores:
        hits = [s for s in c["streams"] if core.lower() in re.sub(r"\s+", " ", s["name"]).lower()]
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

json.dump(out, open(sys.argv[1], "w"), indent=1)
print(f"{len(out)} new candidates across {len(WANT)} categories")
for s in out:
    print(f"  {s['stream_id']:>7} {s['name'][:52]:54s} {s['cat'][:22]}")
