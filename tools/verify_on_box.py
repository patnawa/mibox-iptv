#!/usr/bin/env python3
"""Generate + run a verification script on the Mi Box: for each playlist entry,
follow the panel redirect on the box itself and measure 8 s of real throughput."""
import json, re, socket, subprocess, sys

ROOT = "/home/alpha/Desktop/iptv"
ADB = ["adb", "-s", "10.8.0.156:5555"]
PLAYLIST = sys.argv[1] if len(sys.argv) > 1 else f"{ROOT}/final5.m3u"
# the panel host IP is DHCP-assigned and rotates: resolve it here, never hard-code
PANEL_IP = sys.argv[2] if len(sys.argv) > 2 else socket.gethostbyname("vivapro.ddno.us")
SECS = sys.argv[3] if len(sys.argv) > 3 else "8"

entries = []
cur = None
for line in open(PLAYLIST, encoding="utf-8"):
    s = line.strip()
    if s.startswith("#EXTINF"):
        cur = re.sub(r"^.*,", "", s)
    elif s and not s.startswith("#") and cur:
        entries.append((cur, s))
        cur = None

lines = ["#!/system/bin/sh", "C=/data/local/tmp/curl"]
for name, url in entries:
    host_opt = f'--resolve vivapro.ddno.us:8080:{PANEL_IP} ' if "ddno.us" in url else ""
    lines.append("L=$($C -s -m 15 " + host_opt + '-A okhttp/4.9.3 -o /dev/null -w "%{redirect_url}" "' + url + '")')
    lines.append('if [ -z "$L" ]; then echo "' + name + '|NODEDIRECT"; else')
    lines.append('  R=$($C -s -m ' + SECS + ' -A okhttp/4.9.3 -o /dev/null -w "%{http_code} %{size_download} %{speed_download}" "$L")')
    lines.append('  echo "' + name + '|$R"; fi')
script = "\n".join(lines) + "\n"
open("/tmp/boxverify.sh", "w").write(script)

subprocess.run(ADB + ["shell", "am", "force-stop", "com.ottplay.ottplay"], capture_output=True)
subprocess.run(ADB + ["push", "/tmp/boxverify.sh", "/data/local/tmp/boxverify.sh"], capture_output=True)
print(f"{len(entries)} entries -> /data/local/tmp/boxverify.sh")
