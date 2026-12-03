#!/usr/bin/env python3
"""Pull the full catalogue (categories + live streams) of the Xtream panel into a cache file."""
import json, subprocess, sys, time

BASE = "http://vivapro.ddno.us:8080"
USER = "1c:86:9a:5f:01:e7"
PASS = "Hp8cTF0QZiCn6M9"
OUT = sys.argv[1] if len(sys.argv) > 1 else "/home/alpha/Desktop/iptv/tools/portal_catalog.json"

def api(params):
    url = f"{BASE}/player_api.php?username={USER}&password={PASS}" + params
    for attempt in range(3):
        try:
            out = subprocess.run(["curl", "-s", "-m", "40", url], capture_output=True, text=True).stdout
            return json.loads(out)
        except Exception as e:
            time.sleep(2)
    return []

cats = api("&action=get_live_categories")
result = {"base": BASE, "user": USER, "pass": PASS, "pulled": time.strftime("%F %T"), "categories": []}
for i, c in enumerate(cats):
    streams = api(f"&action=get_live_streams&category_id={c['category_id']}")
    result["categories"].append({"id": c["category_id"], "name": c["category_name"],
        "streams": [{"id": s.get("stream_id"), "name": s.get("name"),
                     "epg": s.get("epg_channel_id"), "icon": s.get("stream_icon"),
                     "num": s.get("num")} for s in streams]})
    if i % 20 == 0:
        print(f"  {i}/{len(cats)}", flush=True)
json.dump(result, open(OUT, "w"))
print(f"{len(result['categories'])} categories, "
      f"{sum(len(c['streams']) for c in result['categories'])} streams -> {OUT}")
