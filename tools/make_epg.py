#!/usr/bin/env python3
"""Build epg.xml: keep the guide we already had, add UK channels from epgshare01,
trim to a rolling window, and keep only channels the playlist actually references."""
import gzip, re, subprocess, sys, time, os
from datetime import datetime, timezone, timedelta

ROOT = "/home/alpha/Desktop/iptv"
PLAYLIST = f"{ROOT}/final5.m3u"
OLD = f"{ROOT}/epg_old.xml"
UK_URL = "https://epgshare01.online/epgshare01/epg_ripper_UK1.xml.gz"
CACHE = "/tmp/portal/uk1.xml"
DAYS = 3

# playlist channel name -> uk guide id
UK_MAP = {
    "TNT Sports 1": "TNT.Sports.1.HD.uk", "TNT Sports 2": "TNT.Sports.2.HD.uk",
    "TNT Sports 3": "TNT.Sports.3.HD.uk", "TNT Sports 4": "TNT.Sports.4.HD.uk",
    "LFC TV": "LFCTV.HD.uk", "MUTV": "MUTV.HD.uk",
    "Discovery Channel (UK)": "Discovery.HD.uk", "Discovery Science (UK)": "Disc.Science.uk",
    "Discovery Turbo (UK)": "Disc.Turbo.uk", "Discovery History (UK)": "Disc.History.uk",
    "Nat Geo (UK)": "Nat.Geo.HD.uk", "Nat Geo Wild (UK)": "Nat.Geo.Wild.uk",
    "Animal Planet (UK)": "Animal.Planet.uk", "Crime & Investigation (UK)": "Crime+Inv.HD.uk",
    "Quest Red (UK)": "Quest.Red.uk", "DMAX (UK)": "DMAX.uk",
    "Sky Sports Football": "Sky.Sports.Football.HD.uk",
}

def fetch_uk():
    if not os.path.exists(CACHE) or time.time() - os.path.getmtime(CACHE) > 12 * 3600:
        raw = subprocess.run(["curl", "-s", "-m", "120", UK_URL], capture_output=True).stdout
        with open(CACHE, "wb") as f:
            f.write(gzip.decompress(raw))
    return open(CACHE, encoding="utf-8", errors="replace").read()

def parse(text):
    """Return (channel_blocks:dict id->xml, programmes:dict id->[xml blocks])."""
    chans, progs = {}, {}
    for m in re.finditer(r"<channel\b.*?</channel>", text, re.S):
        b = m.group(0)
        cid = re.search(r'id="([^"]+)"', b).group(1)
        chans[cid] = b
    for m in re.finditer(r"<programme\b.*?</programme>", text, re.S):
        b = m.group(0)
        cid = re.search(r'channel="([^"]+)"', b).group(1)
        st = re.search(r'start="(\d{14})', b)
        progs.setdefault(cid, []).append((st.group(1) if st else "0", b))
    return chans, progs

def stamp(dt):
    return dt.strftime("%Y%m%d%H%M%S +0000")

def main():
    playlist = open(PLAYLIST, encoding="utf-8").read()
    used = set(re.findall(r'tvg-id="([^"]+)"', playlist))
    names = set(re.findall(r"^#EXTINF:.*,(.+)$", playlist, re.M))
    print(f"playlist references {len(used)} ids, {len(names)} names")

    out_chans, out_progs = [], []
    # 1. what we already had
    if os.path.exists(OLD):
        chans, progs = parse(open(OLD, encoding="utf-8", errors="replace").read())
        for cid in used & set(chans):
            out_chans.append(chans[cid])
            out_progs += [b for _, b in progs.get(cid, [])]
    kept_old = len(out_chans)

    # 2. UK channels from epgshare
    uk_needed = {n: i for n, i in UK_MAP.items() if n in names}
    chans, progs = parse(fetch_uk())
    now = datetime.now(timezone.utc)
    lo, hi = stamp(now - timedelta(hours=6)), stamp(now + timedelta(days=DAYS))
    added = 0
    for name, uid in uk_needed.items():
        if uid not in chans:
            print("  missing in guide:", name, uid)
            continue
        # id in the playlist is the guide id itself
        out_chans.append(chans[uid])
        rows = [b for st, b in progs.get(uid, []) if lo[:-6] <= st[:-6] <= hi[:-6]]
        out_progs += rows
        added += 1
    print(f"channels: {kept_old} kept + {added} UK = {len(out_chans)}; programmes: {len(out_progs)}")
    with_open = open(f"{ROOT}/epg.xml", "w", encoding="utf-8")
    with_open.write('<?xml version="1.0" encoding="UTF-8"?>\n<tv generator-info-name="mibox-iptv">\n')
    for c in out_chans:
        with_open.write(c.strip() + "\n")
    for p in sorted(out_progs):
        with_open.write(p.strip() + "\n")
    with_open.write("</tv>\n")
    with_open.close()
    print("wrote", f"{ROOT}/epg.xml", os.path.getsize(f"{ROOT}/epg.xml"), "bytes")

if __name__ == "__main__":
    main()
