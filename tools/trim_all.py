#!/usr/bin/env python3
"""Trim the 200 MB merged rip down to the channels this playlist uses.

ElementTree cannot hold the decompressed file, so blocks are cut out of a sliding
buffer: <channel ...>...</channel> kept when the id is wanted, <programme ...> kept
when its channel is wanted and its start date is inside the window.

  trim_all.py IN.xml.gz OUT.xml IDS.json [--days N]
  IDS.json: {"ids": {"<channel id>": "why", ...}, "days": 4}
"""
import gzip, json, os, re, sys, time

CH = b"<channel "
PR = b"<programme "
CH_END = b"</channel>"
PR_END = b"</programme>"
CH_ID = re.compile(rb'<channel\s+id="([^"]+)"')
PR_CH = re.compile(rb'channel="([^"]+)"')
PR_START = re.compile(rb'start="(\d{8})')


def trim(src, out, wanted, days=4):
    lo = time.strftime("%Y%m%d", time.localtime(time.time() - 12 * 3600))
    hi = time.strftime("%Y%m%d", time.localtime(time.time() + days * 86400))
    f = gzip.open(src, "rb")
    buf = b""
    out_ch, out_pr = [], []
    npg = 0
    while True:
        chunk = f.read(1 << 22)
        if not chunk:
            break
        buf += chunk
        while True:
            a = buf.find(CH)
            b = buf.find(PR)
            if a < 0 and b < 0:
                break
            if a < 0:
                a = 1 << 60
            if b < 0:
                b = 1 << 60
            if a < b:
                end = buf.find(CH_END, a)
                if end < 0:
                    break
                block = buf[a:end + len(CH_END)]
                m = CH_ID.search(block)
                if m and m.group(1).decode("utf-8", "replace") in wanted:
                    out_ch.append(block)
                buf = buf[end + len(CH_END):]
            else:
                end = buf.find(PR_END, b)
                if end < 0:
                    break
                block = buf[b:end + len(PR_END)]
                m = PR_CH.search(block)
                if m and m.group(1).decode("utf-8", "replace") in wanted:
                    s = PR_START.search(block)
                    if not s or lo <= s.group(1).decode() <= hi:
                        out_pr.append(block)
                        npg += 1
                buf = buf[end + len(PR_END):]
    f.close()
    with open(out, "wb") as g:
        g.write(b'<?xml version="1.0" encoding="UTF-8"?>\n<tv generator-info-name="trim-all">\n')
        for blk in out_ch:
            g.write(blk + b"\n")
        for blk in out_pr:
            g.write(blk + b"\n")
        g.write(b"</tv>\n")
    print("kept %d channels, %d programmes -> %s (%.2f MB)"
          % (len(out_ch), npg, out, os.path.getsize(out) / 1e6))


if __name__ == "__main__":
    src, out, ids_file = sys.argv[1:4]
    d = json.load(open(ids_file))
    trim(src, out, set(d["ids"]), d.get("days", 4))
