#!/bin/bash
# Refresh final5.m3u + epg.xml from the panel: pull catalogue, pick, probe, build, verify, guide.
# Usage: tools/refresh.sh [--no-box] (--no-box skips on-device verification)
set -u
cd "$(dirname "$0")/.." || exit 1
BOXVERIFY=1
[ "${1:-}" = "--no-box" ] && BOXVERIFY=0
LOG=refresh.log
say() { printf '%s %s\n' "$(date +%H:%M:%S)" "$*" | tee -a "$LOG"; }

say "1/6 pulling panel catalogue"
python3 tools/portal_pull.py tools/portal_catalog.json | tail -1 | tee -a "$LOG"

say "2/6 selecting premium sport/doc candidates"
python3 tools/portal_select.py /tmp/portal/portal_cands.json | head -1 | tee -a "$LOG"

say "2b adding uncovered catalogue areas (US/CA/AU sport, IT/ES depth, news, kids)"
python3 tools/select_stable.py /tmp/portal/extra_cands.json | head -1 | tee -a "$LOG"

say "3/6 probing panel candidates (single connection: jobs=1)"
python3 tools/probe.py /tmp/portal/portal_cands.json /tmp/portal/portal_results.json --secs 8 --jobs 1
python3 tools/probe.py /tmp/portal/portal_cands.json /tmp/portal/portal_results.json --secs 8 --jobs 1 --retry-failed
python3 tools/probe.py /tmp/portal/extra_cands.json /tmp/portal/extra_results.json --secs 8 --jobs 1
python3 tools/probe.py /tmp/portal/extra_cands.json /tmp/portal/extra_results.json --secs 8 --jobs 1 --retry-failed

say "3b retrying dead channels on their other feeds"
python3 tools/variants.py /tmp/portal/variant_cands.json
[ -s /tmp/portal/variant_cands.json ] && \
  python3 tools/probe.py /tmp/portal/variant_cands.json /tmp/portal/variant_results.json --secs 8 --jobs 1

say "3c probing the carried-over direct feeds"
python3 tools/m3u_to_cands.py final5.m3u.bak /tmp/portal/cur_cands.json >/dev/null
python3 tools/probe.py /tmp/portal/cur_cands.json /tmp/portal/old_results.json --secs 5 --jobs 8

say "4/6 merging results"
python3 - <<'PY'
import json
a=json.load(open('/tmp/portal/portal_cands.json')); ra=json.load(open('/tmp/portal/portal_results.json'))
x=json.load(open('/tmp/portal/extra_cands.json')); rx=json.load(open('/tmp/portal/extra_results.json'))
b=json.load(open('/tmp/portal/variant_cands.json')); rb=json.load(open('/tmp/portal/variant_results.json'))
json.dump(a+x+b, open('/tmp/portal/all_cands.json','w')); json.dump(ra+rx+rb, open('/tmp/portal/all_results.json','w'))
print('merged', len(a+x+b))
PY

say "5/6 building the playlist"
[ -f final5.m3u ] && cp final5.m3u final5.m3u.bak
python3 tools/build_playlist.py final5.m3u

if [ "$BOXVERIFY" = "1" ]; then
  say "5b verifying every entry on the Mi Box"
  IP=$(getent hosts vivapro.ddno.us | awk '{print $1}')
  python3 tools/verify_on_box.py final5.m3u "$IP" 8
  adb -s 10.8.0.156:5555 shell 'sh /data/local/tmp/boxverify.sh 2>/dev/null' > /tmp/boxverify_out.txt
  python3 tools/box_report.py /tmp/boxverify_out.txt | tee -a "$LOG"
  cp /tmp/boxverify_out.txt boxverify.txt
fi

say "6/6 rebuilding epg.xml"
python3 tools/make_epg.py | tee -a "$LOG"

say "done — review, then: git add -A && git commit -m 'refresh' && git push"
