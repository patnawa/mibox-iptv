#!/bin/bash
# Push final5.m3u + epg.xml to the Mi Box and refresh the app from the box itself.
# Nothing is uploaded anywhere: the playlist/EPG live in /sdcard/iptv and the app
# reads them from a loopback-only HTTP server (tools/box-local-serve.sh).
#
#   tools/push_local.sh            push, refresh playlist + guide, verify
#   tools/push_local.sh --no-epg   skip the guide update
#   tools/push_local.sh --no-app    only put the files on the box
set -u
cd "$(dirname "$0")/.." || exit 1
SER=10.8.0.156:5555
ROOT=/sdcard/iptv
DO_EPG=1; DO_APP=1
for a in "$@"; do
  [ "$a" = "--no-epg" ] && DO_EPG=0
  [ "$a" = "--no-app" ] && DO_APP=0
done

[ -s final5.m3u ] || { echo "final5.m3u missing"; exit 1; }
[ -s epg.xml ] || { echo "epg.xml missing"; exit 1; }

A() { adb -s "$SER" "$@"; }
A get-state >/dev/null 2>&1 || { adb connect "$SER" >/dev/null 2>&1; sleep 2; }
A get-state >/dev/null 2>&1 || { echo "box $SER not reachable"; exit 1; }

# cold start to the groups grid; a deep activity stack would eat the taps
to_main() {
  A shell 'am force-stop com.ottplay.ottplay; am start -n com.ottplay.ottplay/.StartActivity' >/dev/null 2>&1
  for _ in $(seq 1 12); do
    sleep 1
    A shell 'dumpsys activity activities' 2>/dev/null | grep -q 'mResumedActivity.*\.MainActivity' && return 0
  done
  echo "could not bring Televizo to its main screen"; return 1
}

# app copy: loopback guide in the header
python3 - <<'PY'
src = open('final5.m3u', encoding='utf-8').read().splitlines()
src[0] = '#EXTM3U x-tvg-url="http://127.0.0.1:8080/epg.xml"'
open('/tmp/final5.local.m3u', 'w', encoding='utf-8').write('\n'.join(src) + '\n')
PY

echo "1/4 pushing playlist + guide"
A shell "mkdir -p $ROOT"
A push /tmp/final5.local.m3u "$ROOT/final5.m3u" >/dev/null || exit 1
A push epg.xml "$ROOT/epg.xml" >/dev/null || exit 1
# fresh mtime = fresh Last-Modified, so the app's "Updated" stamp means something
A shell "touch $ROOT/final5.m3u $ROOT/epg.xml"

echo "2/4 starting the box-side server"
tools/box-local-serve.sh start || exit 1

[ "$DO_APP" = "0" ] && { echo "files in place, server up; app not touched"; exit 0; }

echo "3/4 refreshing playlist in Televizo"
to_main || exit 1
A shell 'input tap 1872 48'; sleep 2          # gear
A shell 'input tap 960 581'; sleep 2          # Update playlist
A shell 'input tap 1193 617'; sleep 1         # Yes
sleep 15

if [ "$DO_EPG" = "1" ]; then
  echo "4/4 refreshing the guide"
  A shell 'input tap 1872 48'; sleep 2
  A shell 'input tap 960 716'; sleep 2        # Update EPG data
  A shell 'input tap 1193 617'; sleep 1       # Yes
  sleep 12
  A shell 'input keyevent 4'; sleep 1
  A shell 'input keyevent 4'
else
  echo "4/4 guide skipped"
fi

echo "verifying"
to_main || exit 1
sleep 2
want=$(grep -c '^#EXTINF' final5.m3u)
A shell 'uiautomator dump /sdcard/ui.xml >/dev/null 2>&1'
got=$(A shell 'cat /sdcard/ui.xml' 2>/dev/null | tr '>' '>\n' \
  | grep -A2 'text="All channels"' | grep -oE 'text="[0-9]+"' | head -1 | tr -dc '0-9')
if [ "${got:-0}" = "$want" ]; then
  echo "verified: app holds $got channels (= $want in final5.m3u)"
else
  echo "WARN: app shows '${got:-?}' channels, file has $want — open Settings > Update playlist by hand"
  exit 1
fi
