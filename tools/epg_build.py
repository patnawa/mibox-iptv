#!/usr/bin/env python3
"""Attach guide data to the playlist.

Two sources:
  panel  /tmp/panel_epg.xml     the provider's own guide -- FR + beIN (58 beIN channels)
  ALL    /tmp/epg_ALL.xml.gz    epgshare01 merged rip (28k channels, trimmed on demand)

Matching is by normalised channel name: the rip's display-names come from
/tmp/all_channels.tsv (id<TAB>display names), the panel's from the XML itself.
Group decides which source wins. Only the ids actually used are trimmed out of the
rip, so the shipped guide stays small.

  epg_build.py report [M3U]    coverage per group, writes nothing
  epg_build.py build  [M3U]    writes OUT_M3U (tvg-id added) and OUT_EPG
"""
import html, json, os, re, subprocess, sys, time
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PANEL = "/tmp/panel_epg.xml"
AIS = "/tmp/ais_epg.xml"
ALLGZ = "/tmp/epg_ALL.xml.gz"
ALLTSV = "/tmp/all_channels.tsv"
OUT_M3U = os.path.join(ROOT, "final5.m3u.new")
OUT_EPG = os.path.join(ROOT, "epg.xml.new")
NOID = os.path.join(ROOT, "no-guide.txt")

QUALITY = re.compile(r"\b(FHD|UHD|4K|H\.?265|HEVC|HDR|HD|SD)\b", re.I)
PREFIX = re.compile(r"^\s*(?:\[[^\]]{1,8}\]|[A-Za-z]{2,4}\s*\||####[^#]*####)\s*")
COUNTRY = re.compile(r"\.(uk|th|fr|us|ar|qa|es|it|de|pt|nl|be|ca|ie|au|in|my|sg|ph|id|cn|jp|kr|mx|br|at|ch|cz)$", re.I)
ATTR = re.compile(r'(\w[\w-]*)="([^"]*)"')


LANGTAG = re.compile(r"\((?:UK|US|FR|NL|DE|PT|IT|ES|TR|PL|SE|DK|NO)\)\s*$", re.I)


def norm(name):
    s = html.unescape(name or "").strip()
    for _ in range(2):
        s = PREFIX.sub("", s)
    s = LANGTAG.sub(" ", s)
    s = s.replace("&", " and ")
    s = QUALITY.sub(" ", s)
    s = s.lower().replace("+", "plus")
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return " ".join(s.split())


def keys_for(text):
    n = norm(text)
    return [k for k in {n, n.replace(" ", "")} if k]


def rip_index():
    idx = {}
    for line in open(ALLTSV, encoding="utf-8", errors="replace"):
        if "\t" not in line:
            continue
        cid, names = line.rstrip("\n").split("\t", 1)
        names = [n for n in names.split(" | ") if n.strip()] or [COUNTRY.sub("", cid).replace(".", " ")]
        for text in names + [COUNTRY.sub("", cid).replace(".", " ")]:
            for k in keys_for(text):
                idx.setdefault(k, cid)
    return idx


def xml_index(path):
    idx = {}
    if not os.path.exists(path):
        return idx
    for ch in ET.parse(path).getroot().findall("channel"):
        cid = ch.get("id") or ""
        names = [d.text or "" for d in ch.findall("display-name")]
        for text in names + [COUNTRY.sub("", cid).replace(".", " ")]:
            for k in keys_for(text):
                idx.setdefault(k, cid)
    return idx


def preference(group):  # noqa: E302
    if "beIN" in group:
        return ["panel", "ALL"]
    if "Thai" in group:
        return ["AIS", "ALL", "panel"]
    if "LaLiga" in group:
        return ["ALL", "panel"]
    return ["ALL", "panel", "AIS"]


def read_m3u(path):
    head, blocks, cur = [], [], None
    for line in open(path, encoding="utf-8"):
        line = line.rstrip("\n")
        if not line.strip():
            continue
        if line.startswith("#EXTINF"):
            attrs = dict(ATTR.findall(line))
            cur = {"lines": [line], "attrs": attrs, "group": attrs.get("group-title", ""),
                   "name": attrs.get("tvg-name") or line.rsplit(",", 1)[-1].strip(), "url": None}
        elif cur is not None and line.startswith("#"):
            cur["lines"].append(line)
        elif cur is not None:
            cur["url"] = line
            cur["lines"].append(line)
            blocks.append(cur)
            cur = None
        else:
            head.append(line)
    return head, blocks


def match(blocks, idxs):
    used = {}
    for b in blocks:
        b["id"] = b["src"] = None
        if b["attrs"].get("tvg-id") and b.get("fixed_id"):
            b["id"], b["src"] = b["fixed_id"], b.get("fixed_src", "ALL")
            used[b["id"]] = b["src"]
            continue
        for src in preference(b["group"]):
            idx = idxs.get(src) or {}
            for k in keys_for(b["name"]):
                if k in idx:
                    b["id"], b["src"] = idx[k], src
                    used[idx[k]] = src
                    break
            if b["id"]:
                break
    return used


def xml_trim(path, src, used, days=4):
    if not os.path.exists(path):
        return []
    xml = ET.parse(path).getroot()
    lo = time.strftime("%Y%m%d", time.localtime(time.time() - 12 * 3600))
    hi = time.strftime("%Y%m%d", time.localtime(time.time() + days * 86400))
    body = []
    for c in xml.findall("channel"):
        if used.get(c.get("id")) == "panel":
            body.append(ET.tostring(c, encoding="unicode").strip())
    for p in xml.findall("programme"):
        if used.get(p.get("channel")) == "panel":
            s = (p.get("start") or "")[:8]
            if lo <= s <= hi:
                body.append(ET.tostring(p, encoding="unicode").strip())
    return body


def build(m3u, write=True):
    idxs = {"panel": xml_index(PANEL), "ALL": rip_index(), "AIS": xml_index(AIS)}
    head, blocks = read_m3u(m3u)
    used = match(blocks, idxs)
    ok = sum(1 for b in blocks if b["id"])
    print("guide: %d/%d entries matched (%d panel, %d rip)"
          % (ok, len(blocks), sum(1 for v in used.values() if v == "panel"),
             sum(1 for v in used.values() if v == "ALL")))

    out = list(head)
    for b in blocks:
        parts = []
        if b["id"]:
            parts.append('tvg-id="%s"' % b["id"])
        if "tvg-name" in b["attrs"]:
            parts.append('tvg-name="%s"' % b["attrs"]["tvg-name"])
        parts.append('group-title="%s"' % b["group"])
        out.append("#EXTINF:-1 %s,%s" % (" ".join(parts), b["name"]))
        out.extend(b["lines"][1:])

    rip_ids = [i for i, s in used.items() if s == "ALL"]
    body = xml_trim(PANEL, "panel", used) + xml_trim(AIS, "AIS", used)
    if rip_ids:
        ids_file = "/tmp/rip_ids.json"
        json.dump({"ids": {i: "used" for i in rip_ids}, "days": 4}, open(ids_file, "w"))
        subprocess.run([sys.executable, os.path.join(HERE, "trim_all.py"), ALLGZ,
                        "/tmp/rip_trim.xml", ids_file], check=True)
        raw = open("/tmp/rip_trim.xml", encoding="utf-8").read()
        raw = raw.split('generator-info-name="trim-all">', 1)[-1].rsplit("</tv>", 1)[0].strip()
        body += raw.split("\n") if raw.count("\n") > 2 else [raw]
    doc = ('<?xml version="1.0" encoding="UTF-8"?>\n<tv generator-info-name="trim">\n'
           + "\n".join(body) + "\n</tv>\n")
    print("epg: %d channels, %d programmes, %.2f MB"
          % (doc.count("<channel "), doc.count("<programme "), len(doc) / 1e6))
    if write:
        open(OUT_M3U, "w", encoding="utf-8").write("\n".join(out) + "\n")
        open(OUT_EPG, "w", encoding="utf-8").write(doc)
        with open(NOID, "w", encoding="utf-8") as fh:
            for b in blocks:
                if not b["id"]:
                    fh.write("%s\t%s\n" % (b["group"], b["name"]))
        print("wrote %s, %s, %s" % (OUT_M3U, OUT_EPG, NOID))


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "report"
    src = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "final5.m3u")
    if mode == "report":
        idxs = {"panel": xml_index(PANEL), "ALL": rip_index(), "AIS": xml_index(AIS)}
        head, blocks = read_m3u(src)
        from collections import Counter
        per = Counter()
        for b in blocks:
            hit = "none"
            for s in preference(b["group"]):
                for k in keys_for(b["name"]):
                    if k in idxs[s]:
                        hit = s
                        break
                if hit != "none":
                    break
            per[(b["group"], hit)] += 1
        for (g, s), n in sorted(per.items(), key=lambda kv: (kv[1], kv[0])):
            print("%4d  %-26s %s" % (n, g[:26], s))
    else:
        build(src)
