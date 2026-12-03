#!/usr/bin/env python3
"""Probe IPTV streams without ffmpeg: liveness, codec, resolution, real bitrate.

Handles three stream shapes:
  * HLS master playlist  -> picks the highest-bandwidth variant, reads RESOLUTION,
    fetches real media segments and measures bytes/duration.
  * HLS media playlist   -> same, straight from its segments.
  * raw MPEG-TS over HTTP (Xtream panels) -> timed download, then parses
    PAT/PMT and the H.264/HEVC SPS for resolution.

Portal URLs answer 302 to a SINGLE-USE edge token, so the edge is fetched once only.

Usage: probe.py IN.json OUT.json [--secs 6] [--jobs 8]
Input: [{"name":..,"url":..,"kind":"direct"|"portal","headers":{..}}, ...]
"""
import json, os, re, socket, subprocess, sys, threading, queue, time
from urllib.parse import urljoin

UA = "okhttp/4.9.3"
TMP = "/tmp/probe_tmp"
os.makedirs(TMP, exist_ok=True)

# ---------------------------------------------------------------- helpers
def curl(url, out=None, seconds=8, headers=None, headers_only=False, follow=False):
    """One HTTP pass. follow=True adds -L, so a 301/302/307 costs a SINGLE request:
    on the portal that matters, the edge token is single-use and a second open is 555."""
    cmd = ["curl", "-s", "--compressed", "-m", str(seconds), "-A", UA,
           "-w", "%{http_code}|%{content_type}|%{size_download}|%{speed_download}|%{redirect_url}|%{url_effective}"]
    if follow:
        cmd.insert(1, "-L")
    for k, v in (headers or {}).items():
        cmd += ["-H", f"{k}: {v}"]
    if headers_only:
        cmd += ["-o", "/dev/null"]
    else:
        cmd += ["-o", out or os.devnull]
    cmd.append(url)
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=seconds + 8)
        raw = (p.stdout or "").strip()
        parts = raw.split("|")
        if len(parts) < 5:
            return {"code": 0, "err": (raw or p.stderr or "no output")[:80]}
        code, ctype, size, speed, loc = parts[:5]
        final = parts[5] if len(parts) > 5 else ""
        return {"code": int(code or 0), "ctype": ctype, "size": int(float(size or 0)),
                "speed": float(speed or 0), "loc": loc, "final": final}
    except subprocess.TimeoutExpired:
        return {"code": 0, "err": "timeout"}
    except Exception as e:
        return {"code": 0, "err": f"{type(e).__name__}:{e}"}

# ------------------------------------------------------- bit reader + SPS
class BR:
    def __init__(self, b):
        self.b = b; self.i = 0
    def u(self, n):
        v = 0
        for _ in range(n):
            byte = self.b[self.i >> 3] if (self.i >> 3) < len(self.b) else 0
            v = (v << 1) | ((byte >> (7 - (self.i & 7))) & 1)
            self.i += 1
        return v
    def ue(self):
        z = 0
        while self.u(1) == 0:
            z += 1
            if z > 32: return 0
        return (1 << z) - 1 + self.u(z)
    def se(self):
        k = self.ue()
        return (k + 1) // 2 if k & 1 else -(k // 2)

def unescape(b):
    out = bytearray(); i = 0; n = len(b)
    while i < n:
        if i + 2 < n and b[i] == 0 and b[i+1] == 0 and b[i+2] == 3:
            out += b[i:i+2]; i += 3
        else:
            out.append(b[i]); i += 1
    return bytes(out)

def split_nals(es):
    """Split an Annex-B byte stream into (nal_type, rbsp)."""
    idx = [m.start() for m in re.finditer(b'\x00\x00\x01', es)]
    out = []
    for a, b in zip(idx, idx[1:] + [len(es)]):
        nal = es[a+3:b]
        if nal:
            out.append(nal)
    return out

SCALING = [(16,16),(16,8),(8,8),(8,16)]  # unused placeholder

def parse_h264_sps(rbsp):
    br = BR(rbsp[1:])  # skip nal header
    prof = br.u(8); br.u(8); br.u(8)
    br.ue()  # sps_id
    chroma = 1
    if prof in (100,110,122,244,44,83,86,118,128,138,139,134,135):
        chroma = br.ue()
        if chroma == 3: br.u(1)
        br.ue(); br.ue(); br.u(1)
        if br.u(1):
            n = 8 if chroma != 3 else 12
            for i in range(n):
                if br.u(1):
                    size = 16 if i < 6 else 64
                    last = nxt = 8
                    for _ in range(size):
                        if nxt: nxt = (last + br.se() + 256) % 256
                        last = nxt or last
    br.ue()
    poct = br.ue()
    if poct == 0: br.ue()
    elif poct == 1:
        br.u(1); br.se(); br.se()
        for _ in range(br.ue()): br.se()
    br.ue(); br.u(1)
    w_mbs = br.ue() + 1
    h_maps = br.ue() + 1
    frame_mbs_only = br.u(1)
    if not frame_mbs_only: br.u(1)
    br.u(1)
    cl = cr = ct = cb = 0
    if br.u(1):
        cl, cr, ct, cb = br.ue(), br.ue(), br.ue(), br.ue()
    if chroma == 0: cux, cuy = 1, 2 - frame_mbs_only
    else:
        subw = 1 if chroma == 3 else 2
        subh = 1 if chroma == 1 else 2
        cux, cuy = subw, subh * (2 - frame_mbs_only)
    w = w_mbs * 16 - (cl + cr) * cux
    h = h_maps * 16 * (2 - frame_mbs_only) - (ct + cb) * cuy
    fps = None
    try:
        if br.u(1):  # vui present
            if br.u(1):
                if br.u(8) == 255: br.u(32)
            if br.u(1): br.u(1)
            if br.u(1):
                br.u(4)
                if br.u(1): br.u(24)
            if br.u(1): br.ue(); br.ue()
            if br.u(1):
                nut = br.u(32); ts = br.u(32)
                if nut: fps = round(ts / (2.0 * nut), 2)
    except Exception:
        pass
    return {"codec": "h264", "width": w, "height": h, "fps": fps}

def parse_h265_sps(rbsp):
    br = BR(rbsp[2:])
    br.u(4); sub = br.u(3); br.u(1)
    # profile_tier_level
    br.u(2); br.u(1); br.u(5)
    br.u(32); br.u(1); br.u(1); br.u(1); br.u(1); br.u(44); br.u(8)
    sp = []; lp = []
    if sub > 0:
        for _ in range(sub):
            sp.append(br.u(1)); lp.append(br.u(1))
        for _ in range(8 - sub): br.u(2)
        for i in range(sub):
            if sp[i]: br.u(88)
            if lp[i]: br.u(8)
    br.ue()
    chroma = br.ue()
    if chroma == 3: br.u(1)
    w = br.ue(); h = br.ue()
    if br.u(1):
        br.ue(); br.ue(); br.ue(); br.ue()
    return {"codec": "h265", "width": w, "height": h, "fps": None}

def _pkt(data, i):
    """Return (pid, pusi, payload_start) for the TS packet at i."""
    b1, b3 = data[i+1], data[i+3]
    pid = ((b1 & 0x1f) << 8) | data[i+2]
    pusi = bool(b1 & 0x40)
    afc = (b3 >> 4) & 3
    off = i + 4
    if afc & 2:
        off += 1 + data[i+4]
    if off >= i + 188:
        return pid, pusi, None
    return pid, pusi, off

def _section(data, off):
    """Section body (table id first) from a PUSI payload, or None."""
    p = data[off]
    s = off + 1 + p
    if s + 8 > len(data) or data[s] == 0xFF:
        return None
    length = ((data[s+1] & 0x0f) << 8) | data[s+2]
    return data[s:s+3+length]

def analyse_ts(data):
    """Return {codec,width,height,fps,audio,ts_packets} from a TS chunk."""
    info = {"ts_packets": 0, "audio": []}
    if len(data) < 188 * 8:
        return info
    if data[0] != 0x47:
        p = data.find(b'\x47')
        if p > 0: data = data[p:]
        if data[0] != 0x47: return info
    n = len(data) - 187
    pmt_pid = None
    # pass 1: PAT
    for i in range(0, n, 188):
        if data[i] != 0x47: continue
        info["ts_packets"] += 1
        pid, pusi, off = _pkt(data, i)
        if pid == 0 and pusi and off is not None:
            sec = _section(data, off)
            if sec and sec[0] == 0x00:
                p = 8
                while p + 4 <= len(sec) - 4:
                    prog = (sec[p] << 8) | sec[p+1]
                    epid = ((sec[p+2] & 0x1f) << 8) | sec[p+3]
                    if prog:
                        pmt_pid = epid
                        break
                    p += 4
    # pass 2: PMT
    vpid = vtype = None
    aud = []
    for i in range(0, n, 188):
        if data[i] != 0x47: continue
        pid, pusi, off = _pkt(data, i)
        if pmt_pid is not None and pid == pmt_pid and pusi and off is not None:
            sec = _section(data, off)
            if sec and sec[0] == 0x02:
                pil = ((sec[10] & 0x0f) << 8) | sec[11]
                p = 12 + pil
                while p + 5 <= len(sec) - 4:
                    st = sec[p]
                    epid = ((sec[p+1] & 0x1f) << 8) | sec[p+2]
                    el = ((sec[p+3] & 0x0f) << 8) | sec[p+4]
                    if st in (0x1b, 0x24, 0x02, 0x10) and vtype is None:
                        vtype, vpid = st, epid
                    elif st in (0x0f, 0x11, 0x03, 0x04, 0x81, 0x87, 0x1c):
                        aud.append({0x0f: "aac", 0x11: "latm", 0x03: "mp2", 0x04: "mp3",
                                    0x81: "ac3", 0x87: "eac3", 0x1c: "mp2"}.get(st, hex(st)))
                    p += 5 + el
            break
    if vpid is None:
        # fallback: busiest PID
        counts = {}
        for i in range(0, n, 188):
            if data[i] != 0x47: continue
            pid, pusi, off = _pkt(data, i)
            if pid: counts[pid] = counts.get(pid, 0) + 1
        if counts:
            vpid = max(counts, key=counts.get)
            vtype = 0x1b
    info["audio"] = sorted(set(aud))
    # pass 3: elementary stream
    es = bytearray()
    pts_first = pts_last = None
    for i in range(0, n, 188):
        if data[i] != 0x47: continue
        pid, pusi, off = _pkt(data, i)
        if pid == vpid and off is not None and len(es) < 2_000_000:
            p = off
            if pusi:
                b = data[off:off+14]
                if len(b) >= 14 and b[0] == 0 and b[1] == 0 and b[2] == 1 and (b[7] & 0x80):
                    pts = (((b[9] >> 1) & 7) << 30) | (b[10] << 22) | (((b[11] >> 1) & 0x7f) << 15) \
                        | (b[12] << 7) | ((b[13] >> 1) & 0x3f)
                    if pts_first is None: pts_first = pts
                    pts_last = pts
                p = off + 9 + data[off+8]
            if p < i + 188:
                es += data[p:i+188]
    if vtype:
        for nal in split_nals(bytes(es)):
            if vtype == 0x1b and (nal[0] & 0x1f) == 7:
                try: info.update(parse_h264_sps(unescape(nal))); break
                except Exception as e: info["sps_err"] = str(e)[:50]
            elif vtype in (0x24,) and ((nal[0] >> 1) & 0x3f) == 33:
                try: info.update(parse_h265_sps(unescape(nal))); break
                except Exception as e: info["sps_err"] = str(e)[:50]
    if vtype:
        info.setdefault("codec", {0x1b: "h264", 0x24: "h265", 0x02: "mpeg2", 0x10: "mpeg4"}.get(vtype, hex(vtype)))
    if pts_first is not None and pts_last is not None and pts_last > pts_first:
        span = (pts_last - pts_first) / 90000.0
        if span > 0.5:
            info["span_s"] = round(span, 2)
            info["stream_kbps"] = round(len(data) * 8 / span / 1000)
    return info

# ------------------------------------------------------------- probing
def read_playlist(text):
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    variants = []
    segs = []
    dur = 0
    i = 0
    while i < len(lines):
        l = lines[i]
        if l.startswith("#EXT-X-STREAM-INF"):
            bw = int((re.search(r'BANDWIDTH=(\d+)', l) or [0, 0])[1])
            res = re.search(r'RESOLUTION=(\d+)x(\d+)', l)
            co = re.search(r'CODECS="([^"]+)"', l)
            nxt = lines[i+1] if i + 1 < len(lines) else None
            if nxt and not nxt.startswith("#"):
                variants.append({"url": nxt, "bw": bw,
                                 "w": int(res.group(1)) if res else None,
                                 "h": int(res.group(2)) if res else None,
                                 "codecs": co.group(1) if co else None})
                i += 1
        elif l.startswith("#EXTINF"):
            try: dur += float(l.split(":")[1].split(",")[0])
            except Exception: pass
            if i + 1 < len(lines) and not lines[i+1].startswith("#"):
                segs.append(lines[i+1])
                i += 1
        i += 1
    return variants, segs, dur

def probe_one(c, secs=7):
    t0 = time.time()
    r = {"name": c["name"], "url": c["url"], "kind": c.get("kind", "direct")}
    hdrs = c.get("headers") or {}
    url = c["url"]
    # ONE pass only: -L follows the portal 302 inside the same request, so the
    # single-use edge token is spent exactly once (a separate probe pass burns it).
    if r["kind"] == "portal" or "ddno" in url:
        r["kind"] = "portal"
    f = os.path.join(TMP, f"p{threading.get_ident()}.bin")
    h = curl(url, out=f, seconds=secs, headers=hdrs, follow=True)
    r["code"] = h["code"]
    if h.get("loc"):
        r["edge"] = h["loc"]
    if h["code"] in (0,) and not os.path.exists(f):
        r.update(ok=False, err=h.get("err", "fetch failed")); return r
    try:
        body = open(f, "rb").read()
    except Exception:
        body = b""
    if body.startswith(b"#EXTM3U") or (h.get("ctype") or "").find("mpegurl") >= 0:
        text = body.decode("utf-8", "replace")
        variants, segs, dur = read_playlist(text)
        base = h.get("final") or url
        if variants:
            v = max(variants, key=lambda x: x["bw"] or 0)
            r["variant"] = f"{v['w']}x{v['h']}@{v['bw']//1000}k" if v["w"] else f"@{v['bw']//1000}k"
            if v["w"]: r["width"], r["height"] = v["w"], v["h"]
            h2 = curl(urljoin(base, v["url"]), out=f, seconds=secs, headers=hdrs, follow=True)
            if h2["code"] != 200:
                r.update(ok=False, err=f"variant http {h2['code']}"); return r
            base = urljoin(base, v["url"])
            variants2, segs, dur = read_playlist(open(f, "rb").read().decode("utf-8", "replace"))
        # media playlist: pull up to 3 segments and measure
        if segs:
            pick = segs[-3:]
            total = 0; dur_sum = 0.0; tsdata = b""
            sf = os.path.join(TMP, f"s{threading.get_ident()}.bin")
            for s in pick:
                hs = curl(urljoin(base, s), out=sf, seconds=secs, headers=hdrs, follow=True)
                if hs["code"] == 200 and hs["size"] > 1000:
                    total += hs["size"]
                    dur_sum += (dur / len(segs)) if segs else 0
                    if len(tsdata) < 1_500_000:
                        tsdata += open(sf, "rb").read(800_000)
            if total and dur_sum:
                r["kbps"] = round(total * 8 / dur_sum / 1000)
                r["segments"] = len(pick)
            if tsdata:
                r.update({k: v for k, v in analyse_ts(tsdata).items() if v or k in ("codec","width","height")})
            r["ok"] = bool(r.get("kbps", 0) > 150)
            if not r["ok"]: r["err"] = "segments too slow"
        else:
            r.update(ok=False, err="no segments in playlist")
    else:
        # raw TS (or unknown): body is already a timed sample
        # speed_download is bytes/byte-second already measured by curl
        r["kbps"] = round((h["speed"] or 0) * 8 / 1000)
        r["bytes"] = h["size"]
        if not r["kbps"] and h["size"]:
            r["kbps"] = round(h["size"] * 8 / secs / 1000)
        r.update({k: v for k, v in analyse_ts(body).items() if v})
        r["ok"] = bool(h["size"] > 300_000 and r["kbps"] > 120 and (r.get("codec") or r.get("width")))
        if not r["ok"] and not r.get("err"):
            r["err"] = "no video parsed"
    for std in (2160, 1440, 1080, 720, 576, 480, 360):
        if r.get("height") and abs(r["height"] - std) <= 10:
            r["height"] = std
    if r.get("fps") and (r["fps"] < 5 or r["fps"] > 61):
        r["fps"] = None
    r["total_s"] = round(time.time() - t0, 1)
    return r

def main():
    inp, outp = sys.argv[1], sys.argv[2]
    secs = float(sys.argv[sys.argv.index("--secs") + 1]) if "--secs" in sys.argv else 7
    jobs = int(sys.argv[sys.argv.index("--jobs") + 1]) if "--jobs" in sys.argv else 8
    cands = json.load(open(inp))
    results = [None] * len(cands)
    prev = json.load(open(outp)) if os.path.exists(outp) else []
    if "--resume" in sys.argv or "--retry-failed" in sys.argv:
        retry = "--retry-failed" in sys.argv
        for i in range(min(len(prev), len(results))):
            if prev[i] and (prev[i].get("ok") or not retry):
                results[i] = prev[i]
    q = queue.Queue()
    for i in range(len(cands)):
        if results[i] is None:
            q.put(i)
    lock = threading.Lock()
    def worker():
        while True:
            try: i = q.get_nowait()
            except queue.Empty: return
            time.sleep(0.6)  # panel allows one connection at a time
            try: res = probe_one(cands[i], secs)
            except Exception as e:
                res = {"name": cands[i]["name"], "url": cands[i]["url"], "ok": False,
                       "err": f"crash {type(e).__name__}:{str(e)[:60]}"}
            with lock:
                results[i] = res
                json.dump(results, open(outp, "w"), indent=1)
    ts = [threading.Thread(target=worker) for _ in range(max(1, jobs))]
    [t.start() for t in ts]
    [t.join() for t in ts]
    ok = sum(1 for r in results if r and r.get("ok"))
    print(f"probed {len(results)}: {ok} ok, {len(results)-ok} failed -> {outp}")

if __name__ == "__main__":
    main()
