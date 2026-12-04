#!/usr/bin/env python3
"""Assemble final5.m3u from probe results + curation tables.

Inputs
  tools/portal_catalog.json    panel catalogue (names, icons)
  /tmp/portal/portal_results.json  probe results for the panel candidates
  /tmp/portal/old_results.json    probe results for the previous playlist (direct feeds)
  final5.m3u.bak                previous playlist (for untouched groups)
Output: final5.m3u
"""
import json, os, re, sys

ROOT = "/home/alpha/Desktop/iptv"
CAT = json.load(open(f"{ROOT}/tools/portal_catalog.json"))
catalog = {str(s["id"]): s for c in CAT["categories"] for s in c["streams"]}
BASE, USER, PW = CAT["base"], CAT["user"], CAT["pass"]

# core -> (display name, group, tvg-id)
EPG = {
    # ids already present in epg.xml (schedulesdirect upstream)
    "Sky Sports Main Event": "I1000.49609.schedulesdirect.org",
    "Sky Sports Football": "I1001.104327.schedulesdirect.org",
    "Sky Sports Mix": "I1093.100265.schedulesdirect.org",
    "Sky Sports Premier League": "I1098.89362.schedulesdirect.org",
    "Premier Sports 1": "I867.79027.schedulesdirect.org",
    "History Hit (UK)": "I561.121657.schedulesdirect.org",
    "Discovery Turbo (UK)": "I434.24284.schedulesdirect.org",
    "Nat Geo Wild (UK)": "I780.23305.schedulesdirect.org",
    "Animal Planet (UK)": "I62.20707.schedulesdirect.org",
    "Crime & Investigation (UK)": "I591.62496.schedulesdirect.org",
    "TLC (US)": "I1236.17454.schedulesdirect.org",
    "Destination America (US)": "I286.16617.schedulesdirect.org",
    # ids supplied by tools/make_epg.py from the epgshare UK guide
    "TNT Sports 1": "TNT.Sports.1.HD.uk", "TNT Sports 2": "TNT.Sports.2.HD.uk",
    "TNT Sports 3": "TNT.Sports.3.HD.uk", "TNT Sports 4": "TNT.Sports.4.HD.uk",
    "LFC TV": "LFCTV.HD.uk", "MUTV": "MUTV.HD.uk",
    "Discovery Channel (UK)": "Discovery.HD.uk", "Discovery Science (UK)": "Disc.Science.uk",
    "Discovery History (UK)": "Disc.History.uk", "Nat Geo (UK)": "Nat.Geo.HD.uk",
    "Quest Red (UK)": "Quest.Red.uk", "DMAX (UK)": "DMAX.uk",
}

UKFOOT = "Football / UK — Sky & TNT"
UKCLUB = "Football / UK — Club & Free"
BEIN = "Football / beIN Sports"
EURO = "Football / Europe"
EXTRA = "Sport / Motorsport & Extra"
USASIA = "Sport / US & Asia"
NACAN = "Sport / North America"
AUS = "Sport / Australia"
AMER = "Sport / Americas"
AFR = "Sport / Africa"
ITESP = "Football / Italy & Spain"
WORLDNEWS = "News / World"
KIDS = "Kids & Family"
DOCS = "Documentaries"
DOCSUS = "Documentaries (US)"

def has(core, *words):
    return all(w.lower() in core.lower() for w in words)

def classify(core, cat, family):
    """Return (display name, group) for a core, or None."""
    c = core.strip()
    if family == "doc":
        return doc_name(c, cat)
    low = c.lower()
    low = re.sub(r"^[a-z]{2}\s*\|\s*", "", low)
    low = low.replace("[usa]", " ").strip()
    # ---- UK
    if cat.startswith("UK"):
        if low.startswith("sky sports main event"):
            return "Sky Sports Main Event", UKFOOT
        if low.startswith("sky sports football"):
            return "Sky Sports Football", UKFOOT
        if low.startswith("sky sports premier league"):
            return "Sky Sports Premier League", UKFOOT
        if low.startswith("sky sports action"):
            return "Sky Sports Action", UKFOOT
        if low.startswith("sky sports mix"):
            return "Sky Sports Mix", UKFOOT
        if low.startswith("sky sports plus"):
            return "Sky Sports Plus", UKFOOT
        if low.startswith("sky laliga"):
            return "Sky Sports LaLiga TV", UKFOOT
        if low.startswith("tnt sport"):
            return "TNT Sports " + re.sub(r"\D", "", low) [0], UKFOOT
        if low.startswith("sky sports news"):
            return "Sky Sports News", UKFOOT
        if low.startswith("sky sports f1"):
            return "Sky Sports F1", EXTRA
        if low.startswith("sky sports cricket"):
            return "Sky Sports Cricket", EXTRA
        if low.startswith("sky sports golf"):
            return "Sky Sports Golf", EXTRA
        if low.startswith("sky sports tennis"):
            return "Sky Sports Tennis", EXTRA
        if low.startswith("sky sports racing"):
            return "Sky Sports Racing", EXTRA
        if low.startswith("premier sports 1"):
            return "Premier Sports 1", UKCLUB
        if low.startswith("premier sports 2"):
            return "Premier Sports 2", UKCLUB
        if low.startswith("premier sports rugby"):
            return "Premier Sports Rugby", UKCLUB
        if low.startswith("lfc"):
            return "LFC TV", UKCLUB
        if low.startswith("mutv"):
            return "MUTV", UKCLUB
        if low.startswith("fifa"):
            return "FIFA+", UKCLUB
        if low.startswith("racing uk"):
            return "Racing UK", UKCLUB
        if low.startswith("freesports"):
            return "FreeSports", UKCLUB
    # ---- Argentina (runs before the AR| Arabic block, "ARG" also starts with "AR")
    if cat.startswith("ARG"):
        low = re.sub(r"^arg\|\s*", "", low)
        if re.match(r"espn", low):
            n = "ESPN+" if "+" in low else "ESPN" + (
                (" " + re.sub(r"\D", "", low)) if re.search(r"\d", low) else "")
            return f"{n} (AR)", AMER
        for a, b, g in (("tyc sports", "Tyc Sports (AR)", AMER), ("tnt sports", "TNT Sports (AR)", AMER),
                        ("fox sports", "Fox Sports (AR)", AMER), ("tv publica", "TV Pública (AR)", AMER),
                        ("c5n", "C5N (AR)", WORLDNEWS), ("tn hd", "TN (AR)", WORLDNEWS)):
            if low.startswith(a):
                return b, g
    # ---- beIN (Arabic / English) + Arabic news
    if cat.startswith("AR"):
        if "documentary" in cat.lower() and "jazeera" in low:
            n = re.sub(r"^ar\|\s*", "", c, flags=re.I)
            n = re.sub(r"\b(FHD|HD|SD)\b", "", n).strip().title()
            return f"{n} (AR)", DOCS
        if " News" not in cat and "ARABIC NEWS" in cat.upper():
            n = re.sub(r"^ar\|\s*", "", c, flags=re.I)
            n = re.sub(r"\b(FHD|HD|SD)\b", "", n).strip().title()
            for a, b in (("Aljazeera", "Al Jazeera Arabic"), ("Al Arabiya", "Al Arabiya"),
                         ("Al Hadath", "Al Hadath"), ("Al Mayadeen", "Al Mayadeen"),
                         ("Al Aan", "Al Aan"), ("Bbc", "BBC Arabic"),
                         ("Dw", "DW Arabic"), ("France 24", "France 24 Arabic")):
                if n.startswith(a) or a.lower() in n.lower():
                    return f"{b} (AR)", WORLDNEWS
            return f"{n} (AR)", WORLDNEWS
        if low.startswith("bein sports en"):
            return "beIN Sports " + low.split()[-1] + " English", BEIN
        m = re.match(r"bein sports (\d+)", low)
        if m and "en" in low:
            return f"beIN Sports {m.group(1)} English", BEIN
        if m:
            return f"beIN Sports {m.group(1)}", BEIN
        if "afc" in low:
            return "beIN Sports AFC", BEIN
    # ---- Italy
    if cat.startswith("IT"):
        if low.startswith("sky sport calcio"):
            return "Sky Calcio (IT)", EURO
        if "calcio" in low or "football" in low or "arena" in low or "max" in low:
            m = re.match(r"sky\s*sport\s*(calcio|football|arena|max)?", low)
            tail = (m.group(1) or "").title() if m else ""
            if tail:
                return f"Sky Sport {tail} (IT)", ITESP
        if "sky sport 24" in low:
            return "Sky Sport 24 (IT)", ITESP
        if "rai sport" in low:
            return "Rai Sport (IT)", ITESP
        if "sport italia" in low:
            return "Sport Italia (IT)", ITESP
        if "top calcio" in low:
            return "Top Calcio 24 (IT)", ITESP
        if "eurosport" in low:
            return "Eurosport 1 (IT)", EXTRA
        m = re.match(r"sky calcio (\d)", low)
        if m:
            return f"Sky Calcio {m.group(1)} (IT)", EURO
        for a, b in (("sky sport football", "Sky Sport Football (IT)"),
                     ("sky sport uno", "Sky Sport Uno (IT)")):
            if low.startswith(a):
                return b, EURO
        for a, b in (("sky sport f1", "Sky Sport F1 (IT)"), ("sky sport motogp", "Sky Sport MotoGP (IT)"),
                     ("sky sport tennis", "Sky Sport Tennis (IT)"), ("sky sport nba", "Sky Sport NBA (IT)")):
            if low.startswith(a):
                return b, EXTRA
    # ---- Germany
    if cat.startswith("DE"):
        m = re.match(r"sky sport bundesliga (\d+)", low)
        if m:
            return f"Sky Sport Bundesliga {m.group(1)} (DE)", EURO
        if low.startswith("sky sport premier league"):
            return "Sky Sport Premier League (DE)", EURO
        if low.startswith("sky sport top event"):
            return "Sky Sport Top Event (DE)", EURO
        m = re.match(r"sky sport ([12])", low)
        if m:
            return f"Sky Sport {m.group(1)} (DE)", EURO
        if low.startswith("dazn"):
            return f"DAZN {re.sub(chr(92)+'D','',low)[4:].strip() or ''} (DE)".replace("  ", " "), EURO
        if "eurosport" in low:
            return "Eurosport 1 (DE)", EXTRA
        if low.startswith("sportdigital"):
            return "Sportdigital (DE)", EXTRA
    # ---- Spain
    if cat.startswith("ES"):
        if "m+deportes" in low or "deportes" in low:
            return "Movistar Deportes (ES)", ITESP
        if "#vamos" in low:
            return "#VAMOS (ES)", ITESP
        if "movistar" in low:
            return "Movistar LaLiga (ES)", EURO
        if "la liga" in low or "laliga" in low:
            return "LaLiga TV Bar (ES)", EURO
        if "gol" in low:
            return "GOL TV (ES)", EURO
        if re.match(r".*dazn sports (\d)", low):
            return f"DAZN Sports {re.search(r'(\d)', low).group(1)} (ES)", ITESP
        if "dazn f1" in low:
            return "DAZN F1 (ES)", EXTRA
        if "dazn" in low:
            return "DAZN LaLiga (ES)", EURO
    # ---- Netherlands
    if cat.startswith("NL"):
        m = re.search(r"espn sports (\d)", low) or re.match(r"espn (\d)", low)
        if m:
            return f"ESPN {m.group(1)} (NL)", EURO
        if "ziggo sport voetbal" in low:
            return "Ziggo Sport Voetbal (NL)", EURO
        if "ziggo sport select" in low:
            return "Ziggo Sport Select (NL)", EURO
        if "eurosport 1" in low:
            return "Eurosport 1 (NL)", EXTRA
        if "eurosport 2" in low:
            return "Eurosport 2 (NL)", EXTRA
    # ---- Portugal
    if cat.startswith("PT"):
        m = re.match(r"sport tv (\d)", low)
        if m:
            return f"Sport TV {m.group(1)} (PT)", EURO
        m = re.match(r"dazn (\d)", low)
        if m:
            return f"DAZN {m.group(1)} (PT)", EURO
        if "eurosport 1" in low:
            return "Eurosport 1 (PT)", EXTRA
    # ---- Turkey
    if cat.startswith("TR"):
        m = re.match(r"bein ?sports (\d)", low)
        if m:
            return f"beIN Sports {m.group(1)} (TR)", EURO
        if low.startswith("tivibuspor"):
            return "Tivibu Spor 1 (TR)", EURO
        if low.startswith("s sport"):
            return "S Sport (TR)", EURO
    # ---- Australia
    if cat.startswith("AU"):
        m = re.match(r"fox sports (\d{3})", low)
        if m:
            return f"Fox Sports {m.group(1)} (AU)", AUS
        m = re.match(r"espn (\d)", low)
        if m:
            return f"ESPN {m.group(1)} (AU)", AUS
        m = re.match(r"bein sports (\d)", low)
        if m:
            return f"beIN Sports {m.group(1)} (AU)", EURO
        for a, b, g in (("channel 7", "Channel 7 (AU)", AUS), ("channel 9", "Channel 9 (AU)", AUS),
                        ("channel 10", "Channel 10 (AU)", AUS), ("abc one", "ABC (AU)", AUS),
                        ("abc me", "ABC ME (AU)", KIDS), ("sbs", "SBS (AU)", AUS),
                        ("nitv", "NITV (AU)", AUS), ("sky news extra", "Sky News Extra (AU)", WORLDNEWS),
                        ("fuel", "Fuel (AU)", EXTRA), ("outdoor", "Outdoor (AU)", EXTRA),
                        ("pac 12", "Pac-12 (AU)", AUS), ("acc tv", "ACC TV (AU)", AUS)):
            if low.startswith(a):
                return b, g
    # ---- Canada
    if cat.startswith("CA"):
        low = re.sub(r"^ca-vip\|\s*", "", low)
        m = re.match(r"tsn (\d)", low)
        if m:
            return f"TSN {m.group(1)} (CA)", NACAN
        m = re.match(r"sportsnet (\w+)", low)
        if m:
            return f"Sportsnet {m.group(1).title()} (CA)", NACAN
        if "nba tv" in low:
            return "NBA TV (CA)", NACAN
        if "nfl network" in low:
            return "NFL Network (CA)", NACAN
        if "nhl network" in low:
            return "NHL Network (CA)", NACAN
        if "golf channel" in low:
            return "Golf Channel (CA)", NACAN
        if "al jazeera" in low:
            return "Al Jazeera English", WORLDNEWS
    # ---- South Africa (DSTV) & Africa (runs before the ZA|/AF| generic fallbacks)
    if cat.startswith("ZA") or cat.startswith("AF"):
        m = re.match(r"(?:dstv\||\|af\|\s*)\s*supersport\s*(.+)", low, re.I)
        if m:
            tag = re.sub(r"\s*(FHD|HD|SD)$", "", (m.group(1) or "").strip(), flags=re.I)
            tag = tag.title()
            return f"SuperSport {tag} ({'ZA' if cat.startswith('ZA') else 'AF'})", AFR
        if "espn 2" in low or "espn 2" in low.replace("espen", "espn"):
            return "ESPN 2 (ZA)", AFR
        if "espn" in low:
            return "ESPN (ZA)", AFR
        for a, b in (("al jazeera", "Al Jazeera English"), ("africa news", "Africa News (ZA)")):
            if a in low:
                return b, WORLDNEWS
    # ---- Brazil / Mexico / Latin America
    if cat.startswith("BR") or cat.startswith("MX") or cat.startswith("LA"):
        if "espn" in low:
            n = "ESPN " + re.sub(r"\D", "", low.split("espn")[1]) if re.search(r"espn\s*\d", low) else "ESPN"
            return f"{n.strip()} ({'BR' if cat.startswith('BR') else 'MX' if cat.startswith('MX') else 'LatAm'})", AMER
        if "fox sports" in low:
            n = "Fox Sports " + re.sub(r"\D", "", low.split("fox sports")[1])
            return f"{n.strip()} ({'MX' if cat.startswith('MX') else 'LatAm'})", AMER
        for a, b, g in (("sportv", "SporTV (BR)", AMER), ("band sports", "Band Sports (BR)", AMER),
                        ("canal del futbol", "Canal del Fútbol (EC)", AMER),
                        ("movistar deportes", "Movistar Deportes (LatAm)", AMER),
                        ("amx noticias", "AMX Noticias (MX)", WORLDNEWS),
                        ("globo news", "Globo News (BR)", WORLDNEWS),
                        ("band news", "Band News (BR)", WORLDNEWS),
                        ("dw español", "DW Español (MX)", WORLDNEWS)):
            if low.startswith(a):
                return b, g
    # ---- France
    if cat.startswith("FR"):
        if "ENFANTS" in cat.upper():
            n = re.sub(r"^fr\|\s*", "", c, flags=re.I)
            n = re.sub(r"\b(FHD|HD|SD)\b", "", n).strip().title()
            n = n.replace("Disney Channel", "Disney Channel").replace("Nick Junior", "Nick Jr")
            return f"{n} (FR)", KIDS
        if "FRANCE NEWS" in cat.upper():
            n = re.sub(r"^fr\s*\|\s*", "", c, flags=re.I)
            n = re.sub(r"\b(FHD|HD|SD)\b", "", n).strip()
            n = n.replace("FRANCE 24", "France 24").replace("CNEWS", "CNews").replace("BFM TV", "BFM TV")
            return f"{n.strip()} (FR)", WORLDNEWS
        m = re.match(r"bein sports (\d)", low)
        if m:
            return f"beIN Sports {m.group(1)} (FR)", EURO
        if "canal+  sport" in low or "canal+ sport" in low:
            return "Canal+ Sport (FR)", EURO
        m = re.match(r"rmc sport (\d)", low)
        if m:
            return f"RMC Sport {m.group(1)} (FR)", EURO
        if "eurosport" in low:
            return "Eurosport 1 (FR)", EXTRA
        m = re.match(r"dazn laliga (\d)", low)
        if m:
            return f"DAZN LaLiga {m.group(1)} (FR)", EURO
    # ---- USA / India
    if "[usa]" in low or cat.startswith("US"):
        if "espn+" in low:
            return "ESPN+ " + re.sub(r"\D", "", low.split("espn+")[-1])[:1], NACAN
        if "espn2" in low:
            return "ESPN2 (US)", NACAN
        if "espnews" in low:
            return "ESPNews (US)", NACAN
        if "espnu" in low:
            return "ESPNU (US)", NACAN
        if low.endswith("espn hd") or "espn hd" in low:
            return "ESPN (US)", NACAN
        if "fox sports 2" in low:
            return "Fox Sports 2 (US)", NACAN
        if "fox sports 1" in low:
            return "Fox Sports 1 (US)", USASIA
        if "nfl redzone" in low:
            return "NFL RedZone (US)", NACAN
        if "nfl network" in low:
            return "NFL Network (US)", NACAN
        if "nba tv" in low:
            return "NBA TV (US)", NACAN
        if "mlb network" in low:
            return "MLB Network (US)", NACAN
        if "nhl network" in low:
            return "NHL Network (US)", NACAN
        if "cbs sports" in low:
            return "CBS Sports Network (US)", NACAN
        if "tennis channel" in low:
            return "Tennis Channel (US)", NACAN
        if "golf channel" in low:
            return "Golf Channel (US)", NACAN
        if "bein" in low:
            return "beIN Sports XTRA (US)", USASIA
    if cat.startswith("IN") or "star sports" in low or "sony" in low:
        n = re.sub(r"^(.*\|)?\s*", "", c).strip()
        n = re.sub(r"\b(FHD|HD|SD)\b", "", n).strip()
        return n.title().replace("Tv", "TV").replace("Ten", "Ten") + " (IN)", USASIA
    return None

DOCNAMES = {
    "Discovery Channel": "Discovery Channel (UK)", "Discovery Science": "Discovery Science (UK)",
    "Discovery Turbo": "Discovery Turbo (UK)", "Discovery History": "Discovery History (UK)",
    "NAT GO": "Nat Geo (UK)", "NAT GEO": "Nat Geo (UK)",
    "ANIMAL PLANET": "Animal Planet (UK)", "Love Nature": "Love Nature (UK)",
    "CRIME": "Crime & Investigation (UK)", "History Hit": "History Hit (UK)",
    "Documentary+": "Documentary+ (UK)", "DMAX": "DMAX (UK)", "QUEST RED": "Quest Red (UK)",
    "TRAVEL CHANNEL": "Travel Channel (UK)", "Food Network": "Food Network (UK)",
    "Outdoor TV": "Outdoor TV (UK)", "DISCOVERY+": "Discovery+ History (UK)",
}

def doc_name(core, cat):
    c = core.strip()
    if c in DOCNAMES:
        return DOCNAMES[c], DOCS
    low = c.lower()
    m = re.search(r"\[usa\]\s*(.*)", low)
    if m:
        base = m.group(1)
        base = re.sub(r"\s+hd$", "", base)
        pretty = {"discovery": "Discovery Channel", "history": "History", "history & warfare": "History & Warfare",
                  "national geographic": "Nat Geo", "nat geo wild": "Nat Geo Wild",
                  "animal planet": "Animal Planet", "science": "Science Channel",
                  "investigation discovery": "Investigation Discovery", "tlc": "TLC",
                  "love nature": "Love Nature", "curiosity now": "Curiosity Now",
                  "magellantv": "MagellanTV Wildest", "military heroes": "Military Heroes",
                  "travel channel": "Travel Channel", "destination america": "Destination America",
                  "discovery turbo": "Discovery Turbo", "discovery life": "Discovery Life",
                  "bbc america": "BBC America"}.get(base, base.title())
        return f"{pretty} (US)", DOCSUS
    flags = {"FR": " (FR)", "DE": " (DE)", "NL": " (NL)", "PT": " (PT)"}
    tag = next((v for k, v in flags.items() if cat.startswith(k)), "")
    n = re.sub(r"\b(FHD|HD|SD|4K|UHD)\b( \(H\.265\))?", "", c).strip()
    n = n.title().replace("Nat Geo", "Nat Geo").replace("Toute L'histoire", "Toute l'Histoire")
    n = n.replace("Planete+", "Planète+").replace("National Geographic", "Nat Geo")
    return f"{n}{tag}", DOCS

GROUP_ORDER = [UKFOOT, UKCLUB, BEIN, EURO, ITESP, EXTRA, USASIA, NACAN, AMER, AFR, AUS, KIDS, WORLDNEWS, DOCS, DOCSUS]

def quality(r):
    """Rank a working stream: 1080p beats 4K (lighter on a Mi Box), then bitrate."""
    h = r.get("height") or 0
    kbps = r.get("stream_kbps") or r.get("kbps") or 0
    if abs(h - 1080) <= 10: base = 40
    elif h >= 2160: base = 36 if kbps <= 25000 else 33
    elif h >= 1440: base = 38
    elif abs(h - 720) <= 10: base = 26
    elif h >= 1000: base = 30
    elif h >= 560: base = 12
    else: base = 6
    return base * 1000 + min(kbps, 40000) / 1000

def portal_entries():
    cands = json.load(open("/tmp/portal/all_cands.json"))
    results = json.load(open("/tmp/portal/all_results.json"))
    best = {}
    for c, r in zip(cands, results):
        if not r or not r.get("ok"):
            continue
        core = c["core"]
        if core not in best or quality(r) > quality(best[core][1]):
            best[core] = (c, r)
    rows = []
    for core, (c, r) in best.items():
        got = classify(core, c.get("cat", ""), c.get("family", "sport"))
        if not got:
            print("  !! unclassified:", core, c.get("cat"))
            continue
        name, group = got
        sid = str(c["stream_id"])
        icon = (catalog.get(sid) or {}).get("icon") or ""
        tvg = EPG.get(name, "")
        rows.append({"name": name, "group": group, "url": c["url"], "icon": icon,
                     "tvg": tvg, "core": core, "res": f'{r.get("width")}x{r.get("height")}',
                     "kbps": r.get("kbps")})
    return rows

def old_entries():
    """Survivors of the previous playlist, minus the groups we are rebuilding."""
    path = "/tmp/portal/old_results.json"
    if not os.path.exists(path):
        return []
    results = json.load(open(path))
    playlist = open(f"{ROOT}/final5.m3u.bak", encoding="utf-8").read().splitlines()
    entries, cur, props = [], None, []
    for line in playlist:
        s = line.strip()
        if s.startswith("#EXTINF"):
            cur, props = s, []
        elif s.startswith("#KODIPROP"):
            props.append(s)
        elif s and not s.startswith("#") and cur:
            entries.append({"raw": cur, "props": props, "url": s, "name": re.sub(r"^.*,", "", cur)})
            cur = None
    # groups we rebuild: their surviving feeds are carried over, remapped
    remap = {"Documentaries": DOCS, "beIN Sports": BEIN,
             "Premier League / UK Sport": UKFOOT, "LaLiga / Football": EURO}
    oknames = {}
    for r in results:
        if r:
            oknames[r["name"]] = r
    out = []
    for e in entries:
        g = (re.search(r'group-title="([^"]*)"', e["raw"]) or [None, ""])[1]
        r = oknames.get(e["name"])
        if not r or not r.get("ok"):
            continue
        out.append({**e, "group": remap.get(g, g), "src": g,
                    "kbps": r.get("stream_kbps") or r.get("kbps"),
                    "res": f'{r.get("width")}x{r.get("height")}'})
    return out

def write_m3u(rows, old, path):
    lines = ['#EXTM3U x-tvg-url="https://raw.githubusercontent.com/patnawa/mibox-iptv/main/epg.xml"']
    seen = set()
    extra_groups = [g for g in GROUP_ORDER if g not in [x["group"] for x in rows]]
    for g in GROUP_ORDER:
        grp = sorted([r for r in rows if r["group"] == g], key=lambda x: x["name"])
        grp = sorted(grp, key=lambda x: (0 if "src" in x else 1, x["name"]))
        for r in grp:
            if r["name"].lower() in seen:
                continue
            seen.add(r["name"].lower())
            attrs = ""
            if r["tvg"]:
                attrs += f' tvg-id="{r["tvg"]}"'
            attrs += f' tvg-name="{r["name"]}"'
            if r["icon"]:
                attrs += f' tvg-logo="{r["icon"]}"'
            attrs += f' group-title="{r["group"]}"'
            lines.append(f"#EXTINF:-1{attrs},{r['name']}")
            lines.append(r["url"])
    # previous groups, in their original order, only what still plays
    order = []
    for e in old:
        if e["group"] not in order:
            order.append(e["group"])
    for g in order:
        if g in GROUP_ORDER:
            continue
        for e in old:
            if e["group"] != g or e["name"].lower() in seen:
                continue
            seen.add(e["name"].lower())
            lines.append(e["raw"])
            lines.extend(e["props"])
            lines.append(e["url"])
    open(path, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    return len([l for l in lines if l.startswith("#EXTINF")])

if __name__ == "__main__":
    rows = portal_entries()
    old = old_entries()
    n = write_m3u(rows, old, sys.argv[1] if len(sys.argv) > 1 else f"{ROOT}/final5.m3u")
    from collections import Counter
    print(f"wrote {n} channels")
    for g, k in sorted(Counter([r["group"] for r in rows] + [e["group"] for e in old]).items()):
        print(f"  {k:>3}  {g}")
