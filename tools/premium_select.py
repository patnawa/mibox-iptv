#!/usr/bin/env python3
"""Propose premium sport alternates that the playlist is missing.

Reads the cached portal catalogue, picks known premium sport families (Sky
Bundesliga match-time feeds, Sky Calcio, DAZN event feeds, Movistar LaLiga,
Sport TV, ESPN/Ziggo, beIN TR, Viasat/Viaplay SE-DK, Canal+/Polsat PL, US
broadcast sport, beIN XTRA), drops anything the playlist already carries and
prefers HD/FHD over 4K/UHD copies.

Output feeds probe.py. Nothing is accepted until it passes stability.py.

Usage: tools/premium_select.py OUT.json
"""
import json, re, sys

ROOT = "/home/alpha/Desktop/GitHub/iptv"
CAT = json.load(open(f"{ROOT}/tools/portal_catalog.json"))
base, user, pw = CAT["base"], CAT["user"], CAT["pass"]

out_path = sys.argv[1]

# category id -> (country tag, group, [name substrings to take])
PLAN = {
    "9":    ("DE", "Football / Bundesliga & DE",
             ["Bundesliga", "SKY SPORT 1", "SKY SPORT 2", "SKY SPORT 3", "SKY SPORT 4",
              "SKY SPORT 5", "SKY SPORT 6", "SKY SPORT 7", "SKY SPORT 8", "SKY SPORT 9",
              "SKY SPORT 10", "Sky Sport Austria", "SKY SPORT Top Event", "SKY SPORT Mix",
              "DAZN 1", "DAZN 2"]),
    "1867": ("IT", "Football / Italy",
             ["SKY CALCIO", "SKY SPORT FOOTBALL", "SKY Sport Max", "SKY SPORT UNO",
              "SKY SPORT 24", "SKY SPORT ARENA", "SPORT ITALIA LIVE", "SPORT ITALIA"]),
    "1970": ("IT", "Football / Event feeds",
             ["DAZN ZONA EVENTS", "DAZN EVENTS", "DAZNZONA"]),
    "1666": ("ES", "Football / Spain",
             ["Movistar LALIGA", "Movistar Deportes", "M.LIGA CAMPEONES", "M+LIGA HYPERMOTION"]),
    "1993": ("ES", "Football / Event feeds", ["DAZN 0", "DAZN Baloncesto"]),
    "37":   ("PT", "Football / Portugal", ["SPORT TV", "DAZN"]),
    "1989": ("NL", "Football / Netherlands", ["ESPN SPORTS", "Ziggo Sport 1", "Ziggo Sport 2",
                                              "Ziggo Sport 3", "Ziggo Sport 4", "Ziggo Sport Voetbal"]),
    "1972": ("TR", "Football / Turkey", ["BEINSPORTS", "TIVIBUSPOR", "S SPORT", "SMARTSPOR"]),
    "149":  ("SE", "Football / Europe", ["VIA SPORT", "TV4 Sport Live", "TV4 Fotboll"]),
    "1807": ("DK", "Football / Europe", ["TV3 SPORT", "TV2 Sport", "VIASAT FOTBOLL"]),
    "134":  ("PL", "Football / Europe", ["CANAL SPORT", "Polsat Sport Premium", "ELEVEN SPORTS 4"]),
    "1909": ("US", "Sport / North America",
             ["ESPN", "FOX Sports", "NBA TV", "NFL Network", "NFL RedZone", "NHL Network",
              "Tennis Channel", "Golf Channel", "SEC Network", "BTN", "CBS Sports Network",
              "Willow", "MLB Network"]),
    "1971": ("AR", "Sport / Xtra", ["beIN SPORT XTRA", "beIN SPORTS XTRA", "beIN-SPORTS XTRA"]),
}

# names already carried by the playlist, normalised
have = set()
for line in open(f"{ROOT}/final5.m3u", encoding="utf-8"):
    if line.startswith("#EXTINF"):
        have.add(re.sub(r"\s*\((?:[A-Z]{2}|US|CA|AU)\)$", "", line.rsplit(",", 1)[1].strip()).lower())

BAD = re.compile(r"\b(4K|UHD|HDR|HEVC|H\.265)\b", re.I)
DECOR = re.compile(r"(\|\s*Match time|°+|#+|★+|\s*\|\s*$)", re.I)
QUAL = re.compile(r"\s*\b(FHD|HD|SD|4K|UHD)\b\s*$", re.I)

def clean(raw):
    n = raw.split("|", 1)[-1] if raw.count("|") and not raw.split("|", 1)[1].strip() == "" else raw
    n = raw.split("|", 1)[-1] if "|" in raw else raw
    n = re.sub(r"^[A-Z]{2}\|\s*", "", n) or n
    n = DECOR.sub("", n)
    n = re.sub(r"^\[USA\]\s*", "", n)
    n = re.sub(r"\s+\b(ES|IT|DE|PT|NL|TR|SE|DK|PL|AR|FR|MX|BR|US|UK)\b\s*$", "", n, flags=re.I)
    n = QUAL.sub("", n)
    n = re.sub(r"(?<=[A-Za-z])(?=\b)", "", n)
    n = re.sub(r"\s+", " ", n).strip(" -")
    n = re.sub(r"^(\w+?)\s?(\d)HD$", r"\1 \2", n)
    n = re.sub(r"\s?HD$", "", n)
    return n

cands, seen = [], set()
for cat in CAT["categories"]:
    plan = PLAN.get(cat["id"])
    if not plan:
        continue
    tag, group, pats = plan
    fam = {}
    for s in cat["streams"]:
        low = s["name"].lower()
        for p in pats:
            if p.lower() in low:
                fam.setdefault(clean(s["name"]).lower(), []).append(s)
                break
    for key, rows in fam.items():
        # prefer FHD, then HD, then plain; skip 4K/UHD/HDR copies entirely
        rows = [r for r in rows if not BAD.search(r["name"])] or rows
        rows.sort(key=lambda r: (0 if "FHD" in r["name"].upper() else
                                 1 if re.search(r"\bHD\b", r["name"], re.I) else 2))
        best = rows[0]
        name = f"{clean(best['name'])} ({tag})"
        if name.lower() in have or name in seen:
            continue
        seen.add(name)
        cands.append({
            "name": name, "url": f"{base}/live/{user}/{pw}/{best['id']}.ts",
            "kind": "portal", "stream_id": best["id"], "group": group,
            "cat": cat["name"], "epg": best.get("epg") or "",
        })

json.dump(cands, open(out_path, "w"), indent=1)
print(f"{len(cands)} premium candidates -> {out_path}")
