#!/bin/bash
# Publish final5.m3u + epg.xml to the LAN web server on the Raspberry Pi (10.8.0.9)
# and refresh Televizo on the Mi Box from it. Nothing leaves the house: the Pi is
# only reachable on the LAN (and its tailnet), the box fetches 10.8.0.9.
#
#   tools/push_local.sh            publish, refresh playlist + guide, verify
#   tools/push_local.sh --no-epg   skip the guide update
#   tools/push_local.sh --no-app    only publish the files
#
# SSH: key auth as msc@10.8.0.9 must already work (done 2026-12-04).
set -u
cd "$(dirname "$0")/.." || exit 1
PI=10.8.0.9
PI_USER=msc
PI_ROOT=/srv/iptv
BASE=http://$PI:8080
SER=10.8.0.156:5555
DO_EPG=1; DO_APP=1
for a in "$@"; do
  [ "$a" = "--no-epg" ] && DO_EPG=0
  [ "$a" = "--no-app" ] && DO_APP=0
done

[ -s final5.m3u ] || { echo "final5.m3u missing"; exit 1; }
[ -s epg.xml ] || { echo "epg.xml missing"; exit 1; }
ssh -o BatchMode=yes -o ConnectTimeout=5 $PI_USER@$PI true 2>/dev/null \
  || { echo "no key-based ssh to $PI_USER@$PI"; exit 1; }

A() { adb -s "$SER" "$@"; }

# cold start to the groups grid; a deep activity stack would eat the taps
to_main() {
  A shell 'am force-stop com.ottplay.ottplay; am start -n com.ottplay.ottplay/.StartActivity' >/dev/null 2>&1
  for _ in $(seq 1 12); do
    sleep 1
    A shell 'dumpsys activity activities' 2>/dev/null | grep -q 'mResumedActivity.*\.MainActivity' && return 0
  done
  echo "could not bring Televizo to its main screen"; return 1
}

# app copy: guide URL in the header
python3 - "$BASE" <<'PY'
import sys
base = sys.argv[1]
src = open('final5.m3u', encoding='utf-8').read().splitlines()
src[0] = '#EXTM3U x-tvg-url="%s/epg.xml"' % base
open('/tmp/final5.local.m3u', 'w', encoding='utf-8').write('\n'.join(src) + '\n')
PY

echo "1/4 publishing to $PI"
rsync -q /tmp/final5.local.m3u $PI_USER@$PI:$PI_ROOT/final5.m3u || exit 1
rsync -q epg.xml $PI_USER@$PI:$PI_ROOT/epg.xml || exit 1
ssh $PI_USER@$PI "chmod 644 $PI_ROOT/*; touch $PI_ROOT/final5.m3u $PI_ROOT/epg.xml"
ssh $PI_USER@$PI 'systemctl is-active --quiet iptv-http.service' \
  || ssh $PI_USER@$PI "echo ${PI_PASS:-nc89cbr1} | sudo -S systemctl start iptv-http.service 2>/dev/null"
ssh $PI_USER@$PI 'systemctl is-active --quiet iptv-http.service' \
  || { echo "iptv-http.service on $PI is not running"; exit 1; }

want=$(grep -c '^#EXTINF' final5.m3u)
got=$(curl -s -m10 "$BASE/final5.m3u" | grep -c '^#EXTINF')
[ "$got" = "$want" ] || { echo "Pi serves $got channels, file has $want"; exit 1; }
curl -s -m10 -o /dev/null -w 'epg %{http_code} %{size_download}\n' "$BASE/epg.xml"

[ "$DO_APP" = "0" ] && { echo "published and served; app not touched"; exit 0; }

echo "2/4 refreshing playlist in Televizo"
to_main || exit 1
A shell 'input tap 1872 48'; sleep 2          # gear
A shell 'input tap 960 581'; sleep 2          # Update playlist
A shell 'input tap 1193 617'; sleep 1         # Yes
sleep 15

if [ "$DO_EPG" = "1" ]; then
  echo "3/4 refreshing the guide"
  A shell 'input tap 1872 48'; sleep 2
  A shell 'input tap 960 716'; sleep 2        # Update EPG data
  A shell 'input tap 1193 617'; sleep 1       # Yes
  sleep 12
  A shell 'input keyevent 4'; sleep 1
  A shell 'input keyevent 4'
else
  echo "3/4 guide skipped"
fi

echo "4/4 verifying the app holds the list"
to_main || exit 1
sleep 2
A shell 'uiautomator dump /sdcard/ui.xml >/dev/null 2>&1'
shown=$(A shell 'cat /sdcard/ui.xml' 2>/dev/null | tr '>' '>\n' \
  | grep -A2 'text="All channels"' | grep -oE 'text="[0-9]+"' | head -1 | tr -dc '0-9')
if [ "${shown:-0}" = "$want" ]; then
  echo "verified: app holds $shown channels (= $want in final5.m3u)"
else
  echo "WARN: app shows '${shown:-?}' channels, file has $want — open Settings > Update playlist by hand"
  exit 1
fi
