# Channel map — 2026-12-03 rebuild

287 channels. The football, sport and documentary groups are now built from a
premium Xtream panel (Sky/TNT/beIN/Sky Calcio/Bundesliga/Sport TV/DAZN…) and
every one of them was pulled from the Mi Box itself before being written in.

Two further audits widened the list. The first added 31 channels from the
previously uncovered US, Canada, Italy, Spain, Arabic/French news and kids
catalogues. The second hunted working alternates for valuable dead feeds and
opened LatAm, Africa and Australia. Every channel is accepted only after three
separate probe passes **and** a pull from the box; the riskiest ones (external
DNS, H.265, MPEG-2) are then opened in the app and confirmed decoding. See
`tools/stability.py`, `tools/hunt.py`.

## Groups

| group | n | what is in it |
|---|---|---|
| Football / UK — Sky & TNT | 15 | Sky Sports Main Event (HD feed, the 4K one is 28 Mbps and buys nothing), Football, Premier League, Action, Mix, Plus, News; TNT Sports 1-4 |
| Football / UK — Club & Free | 3 | LFC TV, Premier Sports 1, Racing UK |
| Football / beIN Sports | 20 | beIN 1-9 (Arabic), beIN 1-2 English, beIN FR 1-3, beIN TR 1-5 |
| Football / Europe | 43 | Sport TV 1-5 + DAZN (PT), ESPN 1-4 + Ziggo (NL), Fox Sports 501-507 (AU), Sky Sport Bundesliga 1-4 + Sky Sport 1/2/Premier League/Top Event (DE), Movistar LaLiga + GOL TV (ES), RMC Sport 1-2 + Canal+ Sport (FR), Sky Sport Uno (IT), Tivibu Spor + S Sport (TR) |
| Football / Italy & Spain | 4 | Sky Sport Arena (IT), #VAMOS + Movistar Deportes (ES), DAZN Sports 1 (ES) |
| Sport / Motorsport & Extra | 12 | Sky Sports F1/Cricket/Golf/Tennis/Racing, Sky Sport MotoGP/NBA/Tennis (IT), Eurosport (NL), Sportdigital (DE) |
| Sport / US & Asia | 2 | Fox Sports 1 (US), beIN XTRA |
| Sport / North America | 5 | ESPN U, Fox Sports 2 (US); TSN 2, TSN 5, NBA TV (CA) |
| Sport / Australia | 2 | SBS, NITV (ABC/Channel 9/10/Sky News/Fuel/Outdoor/Pac-12 are dead) |
| Kids & Family | 9 | Cartoon Network, Boomerang, Disney/Disney Junior, Nickelodeon, Nick Jr, Teletoon+, Canal J, Gulli, Piwi (FR) |
| News / World | 16 | Al Jazeera Arabic/Mubasher/English, Al Arabiya, Al Hadath, Al Mayadeen, BBC Arabic, DW Arabic, France 24 + Arabic, BFM, CNews, LCI, i24, TV5Monde, Euronews, C5N, TN |
| Sport / Americas | 7 | ESPN + ESPN 2 + ESPN+ (AR), ESPN + SporTV (BR), ESPN 2 + Fox Sports 1/2 (MX), TNT Sports (AR) |
| Documentaries | 55 | Discovery Channel/Science/Turbo/History (UK), Nat Geo + Wild, Animal Planet, Crime & Investigation, History Hit, DMAX, Quest Red, plus Planète/Histoire/Nat Geo (FR), History/Love Nature/Animal Planet (NL) |
| Documentaries (US) | 18 | Discovery, History, Nat Geo + Wild, Science, ID, TLC, Military Heroes, MagellanTV, Destination America, Curiosity |

The Thai, movie, news and free-TV groups are carried over from the previous list,
with only the entries that still answer dropped.

## Why these sources

The old list scraped free HLS feeds (iptv-org style). Those carry no Sky Sports,
no TNT, and their documentary channels come and go weekly — half of them pointed
at the wrong channel or were dead. The panel gives real premium feeds of the
channels that actually show football, and its edge servers deliver 1.5-2 MB/s
(12-16 Mbps) to this connection, which is what a stable picture needs.

## Evidence

`boxverify.txt` holds the on-device measurements: for every entry the box
follows the panel redirect and pulls 6-14 s of the stream itself, recording
HTTP code, bytes and speed. Roughly 100 entries move >1 MB/s on the box's Wi-Fi;
the rest are slower-starting but deliver.

Panel quirks worth knowing:

* `max_connections: 1` — never probe two panel streams at once, or edges answer
  555/509. The prober sleeps between items for this reason.
* A panel URL answers `302` to a **single-use** edge token; the location must be
  opened exactly once. `tools/probe.py` does that.
* Edges often close the socket after a few MB. Players reconnect seamlessly; the
  verifier treats "bytes delivered" as the verdict, not "connection kept".
* The India edge (192.142.31.30) is dead from here, and most Italian Calcio feeds
  still fail (`no video parsed`), so Sky Calcio 1-7, DAZN LaLiga (FR) and
  STAR/SONY (IN) are not in the list. Sky Sport Arena (IT) does work and is carried.
* US/Canadian sport is mostly audio-only or dead: ESPN, ESPN2, NBA TV, NFL Network,
  NHL Network and all Sportsnet feeds answer but deliver no video — on the US and
  CA edges alike (`CA-VIP` included). ESPN U, Fox Sports 2, TSN 2, TSN 5 and
  **NBA TV (CA)** are the working exceptions. The CA edge itself is healthy: NBA TV
  pulled 10 MB from the box, so the dead ids are the fault, not the host.
* ESPN does work through cheaper regional edges: BR, MX and AR each carry it at
  2-5 Mbps 1080p, and those are now in the list under `Sport / Americas`.
* Africa is a dead end for now: all SuperSport feeds (`|AF|` 1-10 and the DSTV
  SuperSport bouquet) and both DSTV ESPN feeds failed 3/3.
* Italy: the whole `253xxx` Calcio family (Sky Sport Calcio FHD, Sky Calcio 1-7
  FHD/HD) is dead; only the older `172193` Sky Sport Arena id plays.
* Australia is half-dead: SBS and NITV work, while ABC, Channel 9/10, Sky News
  Extra, Fuel, Outdoor, Pac-12 and ACC fail.
* Two Al Jazeera feeds (`getaj.net`) 302 to an external HTTPS host. The box's
  static curl reports 000 on them because it has no resolver, but the app plays
  them fine — so verify external-host channels in the app, not with box curl.

## Refresh

The playlist and guide are served by the Raspberry Pi (`10.8.0.9:8080`, files in
`/srv/iptv`, systemd unit `iptv-http.service`) — LAN only, nothing external.

```sh
tools/refresh.sh              # pulls the panel, re-probes, rebuilds, verifies on the box
tools/refresh.sh --no-box     # faster, PC-side probing only
tools/push_local.sh           # publish the new files to the Pi + refresh the app
```

`refresh.sh` alone only updates the files in this folder — `push_local.sh` is what
publishes them and updates Televizo. The GitHub repo is a backup copy only; the box
does not use it. `tools/box-local-serve.sh start|status|stop` drives the old
on-box loopback server, kept as a fallback if the Pi is unavailable.

Scripts: `portal_pull.py` (catalogue), `portal_select.py` (which channels),
`probe.py` (resolution/bitrate/stability, own TS+SPS parser, no ffmpeg needed),
`variants.py` (other feeds for dead channels), `build_playlist.py` (names,
groups, guides), `make_epg.py` (guide), `verify_on_box.py` + `box_report.py`
(the real test).

## Verified playback (not just bytes)

With the new list loaded in Televizo on the box, Sky Sports Main Event ran at
**19.6 MB in 10 s (15.6 Mbps)** — the box's own Wi-Fi counter, with the channel
open in the player. The Guide (40 channels with programmes, 2467 entries) came
down from the same raw URL.

If a channel ever shows "EPG not available", the box has not downloaded the
guide yet: Settings → Update EPG data.
