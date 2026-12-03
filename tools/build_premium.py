#!/usr/bin/env python3
"""Candidates for the premium football and documentary groups.

Each target channel is a regex over the portal's own channel names; every matching
panel stream becomes a probe candidate, and the stream's `epg` id travels with it so
the chosen entry can carry the right tvg-id.

Usage: build_premium.py OUT.json   ->  python3 probe.py OUT.json OUT.probed.json --jobs 8
"""
import json, re, sys

CAT = "/home/alpha/Desktop/iptv/tools/portal_catalog.json"
d = json.load(open(CAT))
BASE, USER, PW = d["base"], d["user"], d["pass"]

# (group, display name, regex over the panel's channel name, category ids or None)
FOOTBALL = "Football / UK Sport"
BEIN = "Football / beIN"
LALIGA = "LaLiga / Football"
DOCS = "Documentaries"

TARGETS = [
    (FOOTBALL, "Sky Sports Main Event", r"^UK\| *SKY SPORTS MAIN EVENT", ["1895"]),
    (FOOTBALL, "Sky Sports Premier League", r"^UK\| *SKY SPORTS PREMIER LEAGUE", ["1895"]),
    (FOOTBALL, "Sky Sports Football", r"^UK\| *SKY SPORTS FOOTBALL", ["1895"]),
    (FOOTBALL, "Sky Sports Action", r"^UK\| *SKY SPORTS ACTION", ["1895"]),
    (FOOTBALL, "Sky Sports Mix", r"^UK\| *SKY SPORTS MIX", ["1895"]),
    (FOOTBALL, "Sky Sports F1", r"^UK\| *SKY SPORTS F1", ["1895"]),
    (FOOTBALL, "Sky Sports Cricket", r"^UK\| *SKY SPORTS CRICKET", ["1895"]),
    (FOOTBALL, "Sky Sports Golf", r"^UK\| *SKY SPORTS GOLF", ["1895"]),
    (FOOTBALL, "Sky Sports Tennis", r"^UK\| *SKY SPORTS TENNIS", ["1895"]),
    (FOOTBALL, "Sky Sports Racing", r"^UK\| *SKY SPORTS RACING", ["1895"]),
    (FOOTBALL, "Sky Sports News", r"^UK\| *SKY SPORTS NEWS", ["1895"]),
    (FOOTBALL, "Sky Sports Plus", r"^UK\| *SKY SPORTS PLUS", ["1895"]),
    (FOOTBALL, "Sky LaLiga TV", r"SKY LALIGA TV", ["1895"]),
    (FOOTBALL, "TNT Sports 1", r"^UK\| *TNT SPORT 1", ["1895"]),
    (FOOTBALL, "TNT Sports 2", r"^UK\| *TNT SPORT 2", ["1895"]),
    (FOOTBALL, "TNT Sports 3", r"^UK\| *TNT SPORT 3", ["1895"]),
    (FOOTBALL, "TNT Sports 4", r"^UK\| *TNT SPORT 4", ["1895"]),
    (FOOTBALL, "Premier Sports 1", r"^UK\| *Premier Sports 1", ["1895"]),
    (FOOTBALL, "Premier Sports 2", r"^UK\| *Premier Sports 2", ["1895"]),
    (FOOTBALL, "Premier Sports Rugby", r"^UK\| *Premier Sports Rugby", ["1895"]),
    (FOOTBALL, "LFC TV", r"^UK\| *LFC TV", ["1895"]),
    (FOOTBALL, "MUTV", r"^UK\| *MUTV", ["1895"]),
    (FOOTBALL, "Racing UK", r"^UK\| *RACING UK", ["1895"]),
    (FOOTBALL, "FIFA+", r"^UK\| *FIFA\+", ["1895"]),
    (FOOTBALL, "Freesports", r"^UK\| *FREESPORTS", ["1895"]),

    (BEIN, "beIN Sports 1", r"beIN SPORTS (1 FHD|1 HD|1 4K|1 EN FHD|EN 1)($| )", ["62", "67"]),
    (BEIN, "beIN Sports 2", r"beIN SPORTS (2 FHD|2 HD|2 4K|EN 2 FHD|2 EN)($| )", ["62", "67"]),
    (BEIN, "beIN Sports 3", r"beIN SPORTS (3 FHD|3 HD|3 4K)($| )", ["62", "67"]),
    (BEIN, "beIN Sports 4", r"beIN SPORTS (4 FHD|4 HD|4 4K)($| )", ["62", "67"]),
    (BEIN, "beIN Sports 5", r"beIN SPORTS (5 FHD|5 HD|5 4K)($| )", ["62", "67"]),
    (BEIN, "beIN Sports 6", r"beIN SPORTS (6 FHD|6 HD|6 4K)($| )", ["62", "67"]),
    (BEIN, "beIN Sports 7", r"beIN SPORTS (7 FHD|7 HD|7 4K)($| )", ["62", "67"]),
    (BEIN, "beIN Sports 8", r"beIN SPORTS (8 ?FHD|8 HD|8 4K)($| )", ["62", "67"]),
    (BEIN, "beIN Sports 9", r"beIN SPORTS (9 FHD|9 HD|9 4K)($| )", ["62", "67"]),
    (BEIN, "beIN Sports News", r"beIN SPORTS NEWS", ["30"]),
    (BEIN, "beIN Sports Xtra 1", r"beIN SPORTS XTRA 1", ["67", "1909"]),
    (BEIN, "beIN Sports AFC", r"beIN AFC (FHD|HD|4k)", ["1967"]),

    (LALIGA, "DAZN LaLiga 1", r"DAZN LA LIGA 1 (FHD|HD)", ["38"]),
    (LALIGA, "DAZN LaLiga 2", r"DAZN LA LIGA 2 (FHD|HD)", ["38"]),
    (LALIGA, "DAZN LaLiga (FR) 1", r"FR\| DAZN LALIGA 1 (FHD|HD)", ["2012"]),
    (LALIGA, "DAZN LaLiga (FR) 2", r"FR\| DAZN LALIGA 2 (FHD|HD)", ["2012"]),
    (LALIGA, "DAZN F1 (ES)", r"DAZN F1( ESPA\u00d1A)? (FHD|HD)", ["38"]),

    (DOCS, "Discovery Channel", r"(UK\| *Discovery Channel HD|USA\] Discovery HD)", ["10", "1816"]),
    (DOCS, "Discovery Science", r"Discovery Science( HD)?", ["10"]),
    (DOCS, "Discovery History", r"Discovery History( HD)?$", ["10"]),
    (DOCS, "Discovery Turbo", r"Discovery Turbo HD", ["10", "1816"]),
    (DOCS, "Discovery+ Science", r"DISCOVERY\+ SCIENCE", ["10"]),
    (DOCS, "Discovery+ History", r"DISCOVERY\+ HISTORY", ["10"]),
    (DOCS, "Discovery+ Warfare", r"DISCOVERY\+ Warfare", ["10"]),
    (DOCS, "History", r"(UK\| *?Discovery History HD|USA\] History HD)", ["10", "1816"]),
    (DOCS, "History Hit", r"History Hit", ["10"]),
    (DOCS, "History & Warfare", r"History & Warfare", ["1816"]),
    (DOCS, "Military Heroes", r"Military Heroes", ["1816"]),
    (DOCS, "Modern Marvels", r"Modern Marvels", ["1816"]),
    (DOCS, "National Geographic", r"(USA\] National Geographic HD|UK\| *NAT GO(H|NATIONAL GEOGRAPHIC\+1))", ["10", "1816"]),
    (DOCS, "Nat Geo Wild", r"NAT GEO WILD|Nat Geo Wild HD", ["10", "1816"]),
    (DOCS, "Animal Planet", r"ANIMAL PLANET|Animal Planet HD", ["10", "1816"]),
    (DOCS, "Investigation Discovery", r"Investigation Discovery HD", ["1816"]),
    (DOCS, "Crime & Investigation", r"CRIME&INVESTIGATION HD|Crime \+ Investigation HD", ["10", "1816"]),
    (DOCS, "Crime & Justice", r"CRIME & JUSTICE", ["10"]),
    (DOCS, "True Crime UK", r"TRUE CRIME UK", ["10"]),
    (DOCS, "Science", r"(USA\] Science HD|UK\| *Discovery Science HD)", ["10", "1816"]),
    (DOCS, "Love Nature", r"Love Nature", ["10", "1816"]),
    (DOCS, "Curiosity Now", r"Curiosity Now", ["1816"]),
    (DOCS, "MagellanTV Wildest", r"MagellanTV Wildest", ["1816"]),
    (DOCS, "EarthX", r"EarthX", ["1816"]),
    (DOCS, "Cosmic Frontiers", r"Cosmic Frontiers", ["1816"]),
    (DOCS, "Alien Nation by DUST", r"Alien Nation by DUST", ["1816"]),
    (DOCS, "Mysterious Worlds", r"Mysterious Worlds", ["1816"]),
    (DOCS, "UnXplained Zone", r"UnXplained Zone", ["1816"]),
    (DOCS, "Mythbusters", r"Mythbusters", ["1816"]),
    (DOCS, "Documentary+", r"Documentary\+", ["10", "1816"]),
    (DOCS, "Travel Channel", r"TRAVEL CHANNEL|Travel Channel HD", ["10", "1816"]),
    (DOCS, "HGTV", r"HGTV HD", ["10", "1816"]),
    (DOCS, "Food Network", r"Food Network HD", ["10", "1816"]),
    (DOCS, "TLC", r"TLC HD", ["1816"]),
    (DOCS, "A&E", r"A&E HD", ["1816"]),
    (DOCS, "Destination America", r"Destination America HD", ["1816"]),
    (DOCS, "Discovery Life", r"Discovery Life", ["1816"]),
    (DOCS, "Outdoor Channel", r"Outdoor Channel HD", ["1816"]),
    (DOCS, "VICE", r"VICE HD", ["1816"]),
    (DOCS, "DMAX", r"^UK\| *DMAX$", ["10"]),
    (DOCS, "Quest Red", r"QUEST RED", ["10"]),
    (DOCS, "Travel + Adventure", r"Travel \+ Adventure", ["10"]),
    (DOCS, "History Unsealed", r"History Unsealed HD", ["10"]),
    (DOCS, "History Hunters", r"History Hunters", ["10"]),
]


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "/tmp/premium_cands.json"
    indexed = {c["id"]: c for c in d["categories"]}
    cands, seen = [], set()
    for group, name, pat, cats in TARGETS:
        rx = re.compile(pat, re.I)
        found = 0
        for cid in cats:
            cat = indexed.get(cid)
            if not cat:
                continue
            for s in cat["streams"]:
                if not rx.search(s["name"]):
                    continue
                c = {"name": name, "want": name, "group": group, "panel": s["name"],
                     "epg": s.get("epg") or "",
                     "url": "%s/%s/%s/%s" % (BASE, USER, PW, s["id"]),
                     "kind": "portal"}
                if c["url"] in seen:
                    continue
                seen.add(c["url"])
                cands.append(c)
                found += 1
        if not found:
            print("  ! no stream matched: %s / %s" % (group, name))
    json.dump(cands, open(out, "w"))
    print("%d candidates over %d targets -> %s" % (len(cands), len(TARGETS), out))


if __name__ == "__main__":
    main()
