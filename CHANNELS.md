# Channel map — 2026-12-05 rebuild

339 channels. Football and sport are built from the premium Xtream panel
(Sky/TNT/beIN/Sky Calcio/Bundesliga/Sport TV/DAZN…) and every one of them was
pulled from the Mi Box itself before being written in.

This rebuild replaced the 2026-12-03 list wholesale: the panel rotates stream
IDs, so the previous list had rotted into `placeholder.ts` 302s that look live
and play nothing. Ids were re-resolved from channel names, dead families are
listed below instead of being re-tested, and the re-ID sweep also opened
tennis/snooker, which now has its own group. Acceptance is three separated
probe passes plus an on-box pull (`tools/stability.py`, `tools/verify_on_box.py`).
Nothing is written to `final5.m3u` without review (`tools/sport_rebuild.py --write`).

## Groups

| group | n | first entries |
|---|---|---|

| Football / Matchday & PPV | 5 | beIN Sports 7, beIN Sports 8, beIN Sports 9, Premier Sports 1 … |
| Football / UK — Sky & TNT | 10 | Sky Sports Action, Sky Sports Football, Sky Sports Main Event, Sky Sports Mix … |
| Football / UK — Club & Free | 2 | Racing UK, LFC TV |
| Football / beIN Sports | 8 | beIN Sports 1, beIN Sports 1 English, beIN Sports 2, beIN Sports 2 English … |
| Sport / Tennis & Snooker | 5 | Tennis Channel 2 (US), Eurosport 1 (FR), Eurosport 2 (NL), Sky Sports Tennis … |
| Football / Bundesliga & DE | 16 | SKY SPORT 10 (DE), SKY SPORT 2 (DE), SKY SPORT 5 (DE), SKY SPORT 6 (DE) … |
| Football / Italy | 1 | Sky Sport Arena (IT) |
| Football / Spain | 21 | M.LIGA CAMPEONES (ES), M.LIGA CAMPEONES 2 (ES), M.LIGA CAMPEONES 6 (ES), M.LIGA CAMPEONES7 (ES) … |
| Football / Europe | 34 | beIN Sports 1 (TR), beIN Sports 2 (FR), Canal+ Sport (FR), DAZN 1 (PT) … |
| Football / Netherlands | 7 | Ziggo Sport 2 (NL), ESPN SPORTS 1 (NL), ESPN SPORTS 2 (NL), ESPN SPORTS 3 (NL) … |
| Football / Portugal | 4 | DAZN 4 (PT), SPORT TV 1 (PT), SPORT TV NBA (PT), SPORT TV+ (PT) |
| Sport / Motorsport & Extra | 6 | Sky Sports Cricket, Sky Sports F1, Sky Sports Golf, Sky Sports Racing … |
| Sport / North America | 16 | CBS Sports Network (US), ESPN+ 7 (US), Fox Sports 2 (US), Golf Channel (US) … |
| Sport / US & Asia | 2 | beIN Sports XTRA (US), Fox Sports 1 (US) |
| Sport / Americas | 6 | ESPN 2 (MX), Fox Sports 2 (MX), SporTV (BR), TNT Sports (AR) … |
| Sport / Australia | 2 | NITV (AU), SBS (AU) |
| Sport / Xtra | 8 | beIN SPORT XTRA 3 (AR), beIN SPORTS XTRA 1 (AR), beIN-SPORTS XTRA 2 (AR), beIN SPORT XTRA 4 (AR) … |
| Kids & Family | 9 | Canal J (FR), Cartoon Network (FR), Disney Channel (FR), Disney Junior (FR) … |
| News / World | 16 | Al Arabiya (AR), Al Hadath (AR), Al Jazeera Arabic (AR), Al Jazeera English … |
| Documentaries | 24 | Al Jazeera Documentary (AR), Animal (NL), Animal Planet (UK), Crime & Investigation (UK) … |
| Documentaries (US) | 18 | Animal Planet (US), BBC America (US), Curiosity Now (US), Destination America (US) … |
| Premium Movies | 15 | Cinemax 2 HD (CZ), Cinemax Asia, Cinemax Classics HD, Cinemax HD (CZ) … |
| Movies & General | 25 | AMC Europe, AMC HD, Bravo Vault, CBS 3 Omaha NE (KMTV) … |
| World News HD | 11 | Arirang World, BBC News, CNN International, Euronews English … |
| Thai Premium | 13 | Amarin TV, Channel 5 HD, Channel 7 HD, GMM 25 … |
| Thai Free TV | 47 | 13 Siam Thai, 3HD, Baan Baan TV 73, Boom … |
| UK Live TV | 3 | BBC News HD, BBC News North America HD, ITV HD |
| News & Sport | 5 | Fox Business Network, Fox News Channel, Fox News Radio HD, Fox Sports 1 HD … |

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
