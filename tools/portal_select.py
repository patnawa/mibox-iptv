#!/usr/bin/env python3
"""Pick premium football / sport / documentary channels out of the portal catalogue.

Explicit channel 'cores' are matched as substrings; for each core the best variant
(4K > FHD > HD > plain) is kept, so one entry per real channel.
"""
import json, re, sys

CAT = "/home/alpha/Desktop/iptv/tools/portal_catalog.json"
d = json.load(open(CAT))
base, user, pw = d["base"], d["user"], d["pass"]
byname = {c["id"]: c for c in d["categories"]}

SPORT = {
    "1895": ["SKY SPORTS MAIN EVENT", "SKY SPORTS FOOTBALL", "SKY SPORTS PREMIER LEAGUE",
             "SKY SPORTS ACTION", "SKY SPORTS MIX", "SKY SPORTS PLUS", "SKY SPORTS F1",
             "SKY SPORTS CRICKET", "SKY SPORTS GOLF", "SKY SPORTS TENNIS", "SKY SPORTS RACING",
             "SKY SPORTS NEWS", "SKY LALIGA TV", "TNT SPORT 1", "TNT SPORT 2", "TNT SPORT 3",
             "TNT SPORT 4", "Premier Sports 1", "Premier Sports 2", "Premier Sports Rugby",
             "LFC TV", "MUTV", "FIFA+", "RACING UK", "FREESPORTS"],
    "62": ["beIN SPORTS 1 ", "beIN SPORTS 2 ", "beIN SPORTS 3 ", "beIN SPORTS 4 ",
           "beIN SPORTS 5 ", "beIN SPORTS 6 ", "beIN SPORTS 7 ", "beIN SPORTS 8", "beIN SPORTS 9 ",
           "beIN SPORTS 1 EN", "beIN SPORTS EN 2"],
    "1967": ["beIN AFC"],
    "1867": ["SKY CALCIO 1", "SKY CALCIO 2", "SKY CALCIO 3", "SKY CALCIO 4", "SKY CALCIO 5",
             "SKY CALCIO 6", "SKY CALCIO 7", "SKY SPORT FOOTBALL", "SKY SPORT UNO",
             "SKY SPORT F1", "SKY SPORT MOTOGP", "SKY SPORT TENNIS", "SKY SPORT NBA"],
    "9": ["SKY SPORT Bundesliga 1", "SKY SPORT Bundesliga 2", "SKY SPORT Bundesliga 3",
          "SKY SPORT Bundesliga 4", "SKY SPORT 1 ", "SKY SPORT 2 ", "SKY SPORT Premier League",
          "SKY SPORT Top Event", "DAZN 1", "DAZN 2", "Sportdigital"],
    "1666": ["LALIGA", "LA LIGA", "DAZN", "MOVISTAR", "GOL", "ESPN"],
    "1989": ["ESPN SPORTS 1", "ESPN SPORTS 2", "ESPN SPORTS 3", "ESPN SPORTS 4",
             "Ziggo Sport Voetbal", "Ziggo Sport Select", "EuroSport 1", "EuroSport 2"],
    "37": ["SPORT TV 1", "SPORT TV 2", "SPORT TV 3", "SPORT TV 4", "SPORT TV 5",
           "DAZN 1", "DAZN 2", "DAZN 3"],
    "1972": ["BEINSPORTS 1", "BEINSPORTS 2", "BEINSPORTS 3", "BEINSPORTS 4", "BEINSPORTS 5",
             "TIVIBUSPOR 1", "S SPORT FHD"],
    "1611": ["Fox Sports 501", "Fox Sports 502", "Fox Sports 503", "Fox Sports 504",
             "Fox Sports 505", "Fox Sports 506", "Fox Sports 507", "ESPN 1", "ESPN 2",
             "beIN Sports 1", "beIN Sports 3"],
    "612": ["BEIN SPORTS 1", "BEIN SPORTS 2", "BEIN SPORTS 3", "CANAL+ SPORT", "RMC SPORT 1",
            "RMC SPORT 2", "EUROSPORT"],
    "2012": ["DAZN LALIGA 1", "DAZN LALIGA 2"],
    "1909": ["[USA] ESPN HD", "[USA] ESPN2 HD", "[USA] FOX Sports 1 HD", "[USA] beIN SPORTS XTRA"],
    "1861": ["STAR SPORTS 1", "STAR SPORTS 2", "SONY TEN 2", "SONY TEN 3", "SONY SPORTS TEN"],
}
DOC = {
    "10": ["Discovery Channel", "Discovery Science", "Discovery Turbo", "Discovery History",
           "History", "NAT GO", "NAT GEO", "ANIMAL PLANET", "Love Nature", "CRIME",
           "DMAX", "QUEST RED", "History Hit", "Documentary+", "TRAVEL CHANNEL",
           "DISCOVERY+", "Outdoor TV", "Food Network"],
    "1816": ["[USA] Discovery HD", "[USA] History HD", "[USA] National Geographic HD",
             "[USA] Nat Geo Wild HD", "[USA] Animal Planet HD", "[USA] Science HD",
             "[USA] Investigation Discovery HD", "[USA] TLC HD", "[USA] Love Nature",
             "[USA] Curiosity Now", "[USA] MagellanTV", "[USA] Military Heroes",
             "[USA] Travel Channel", "[USA] Destination America", "[USA] Discovery Turbo",
             "[USA] Discovery Life", "[USA] History & Warfare", "[USA] BBC America HD"],
    "786": ["PLANETE", "HISTOIRE", "DISCOVERY", "NAT GEO", "NATIONAL GEOGRAPHIC", "VIASAT",
            "SCIENCE", "ANIMAL", "CURIOSITY"],
    "1921": ["DISCOVERY", "NAT GEO", "SPIEGEL", "HISTORY", "WELT", "TERRA"],
    "1992": ["DISCOVERY", "NAT GEO", "HISTORY", "VIASAT", "LOVE NATURE", "ANIMAL"],
    "1919": ["DISCOVERY", "NAT GEO", "HISTORY", "ODISEIA", "CRIME", "NATURE"],
}

def score(n):
    s = 0
    low = n.lower()
    for k, v in (("4k", 50), ("uhd", 45), ("fhd", 30), ("hd", 18), ("h.265", 4)):
        if k in low: s += v
    if re.search(r'\bsd\b', low): s -= 25
    if re.search(r'(\+1|hdr|fhd\.\.|hd\.)$', low): s -= 3
    return s

def pick(spec):
    out = []
    for cid, cores in spec.items():
        c = byname.get(cid)
        if not c:
            continue
        for core in cores:
            hits = [s for s in c["streams"] if core.lower() in re.sub(r"\s+", " ", s["name"] or "").lower()]
            if not hits:
                continue
            best = max(hits, key=lambda s: score(s["name"]))
            out.append({**best, "core": core, "cat": c["name"]})
    # a core can appear in several categories: keep the highest-scoring single entry
    uniq = {}
    for s in out:
        k = s["core"].lower()
        if k not in uniq or score(s["name"]) > score(uniq[k]["name"]):
            uniq[k] = s
    return list(uniq.values())

def entry(s, kind):
    return {"name": re.sub(r"\s+", " ", s["name"]).strip(), "core": s["core"], "kind": "portal",
            "family": kind, "cat": s["cat"], "stream_id": s["id"], "epg": s.get("epg"),
            "url": f"{base}/{user}/{pw}/{s['id']}"}

sport = pick(SPORT)
doc = pick(DOC)
out = [entry(s, "sport") for s in sport] + [entry(s, "doc") for s in doc]
json.dump(out, open(sys.argv[1] if len(sys.argv) > 1 else "/tmp/portal/portal_cands.json", "w"), indent=1)
print(f"sport {len(sport)}  doc {len(doc)}  total {len(out)}")
for s in sport + doc:
    print(f"  {'S' if s['core'] in str(SPORT) else 'D'} {s['id']:>7} {s['name'][:48]:50s} {s['cat'][:20]}")
