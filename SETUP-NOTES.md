# Mi Box S — IPTV / YouTube ad-free setup (work record)

Recorded 2026-11-30. Device worked on: Xiaomi Mi Box S (MIBOX4), Android 9 / SDK 28,
armeabi-v7a (32-bit), 2 GB RAM, serial 18762280122283, USB-ADB + 10.8.0.156:5555.

## Goal
Ad-free, fast Android TV box: SmartTube replaces stock YouTube, Google ad packages
disabled, and a curated IPTV playlist (world news HD, beIN Sports, Thai free TV,
Thai premium channels) with a working guide.

## What is in this folder
- `final5.m3u` — 200-channel curated playlist (groups: Premium Movies, Documentaries,
  Movies & General, Premier League / UK Sport, LaLiga / Football, beIN Sports,
  World News HD, Thai Premium, Thai Free TV, UK Live TV, News & Sport).
- `epg.xml` — trimmed guide, 1.56 MB, 34 matched tvg-ids, 1960 programmes.
- `repo/` — git clone of the public host, remote origin
  https://github.com/patnawa/mibox-iptv.git (branch main).

## Public URLs (what the box actually uses)
- https://raw.githubusercontent.com/patnawa/mibox-iptv/main/final5.m3u
- https://raw.githubusercontent.com/patnawa/mibox-iptv/main/epg.xml
The playlist header carries `x-tvg-url` pointing at the raw epg.xml, so the guide is
picked up automatically by players that read the header.

## Apps on the box
- SmartTube 32.80 (armeabi-v7a) — YouTube without ads. Stock YouTube disabled; only
  one YouTube client should be default.
- Kodi 21.3 + IPTV Simple Client 21.11.0 — primary player. Open source, no premium
  gates, buffer control available.
- Televizo (com.ottplay.ottplay) — fast free fallback, no premium needed for playback.
- TiviMate (ar.tvplayer.tv) — best guide, but buffer/decoder/second-EPG-source and the
  Playlist URL field are premium-locked.

## Playlist / EPG workflow
1. Edit `final5.m3u` or `epg.xml` here (keep the repo copies in sync).
2. Copy both into `repo/`, then:
   `cd repo && git add -A && git commit -m "update" && git push`
3. Kodi and Televizo pick changes up on their next refresh.

No PC server is needed anymore. The old `python3 -m http.server 8080` serving
10.8.0.187:8080 was used earlier and was stopped after the GitHub move.

## Kodi configuration that was applied
- `userdata/addon_data/pvr.iptvsimple/instance-settings-1.xml` — m3uUrl + epgUrl set to
  the GitHub raw URLs, m3uCache on.
- `userdata/advancedsettings.xml` — legacy cache block (512 MB memorysize, readfactor 20,
  buffermode 1, curlretries 5, curlclienttimeout 25). Kodi 21 logs this as loaded but
  supersedes it with GUI cache values.

## Open TODO
- Set the real cache numbers in Kodi: Settings level → Expert, then
  Settings → Services → Caching → memory size ~512 MB, read factor 20.
  The XML block alone does not take effect in Kodi 21.

## Known gaps
- Thai channels have no EPG (no public Thai guide); EPG-matched UK/US rows do show
  titles. Thai Premium rows read "EPG not available".
- Some Thai premium streams are source-side SD (True4U, MONO 29 only offer 576p on
  that CDN). Sharper/higher-bitrate variants and official broadcaster CDNs
  (Channel 5, MCOT, CH7, NBT, Thai PBS) were substituted where they exist — the
  remaining blur is upstream, not the box.
- TiviMate is stuck on the old `http://10.8.0.187:8080/final5.m3u` URL because the
  free tier locks the URL field. Playback still works (streams go to CDNs directly and
  TiviMate holds a cached list) but it will not refresh. Fix: delete and re-add the
  playlist once premium is active, or just use Kodi/Televizo.
- Box is armeabi-v7a: arm64-only APKs are useless on it.

## Useful box commands
- Connect: `adb connect 10.8.0.156:5555` (or USB, serial above); always pass `-s <serial>`
  when more than one device is attached.
- Kodi PVR refresh: force-stop `org.xbmc.kodi` and relaunch.
- Kodi log: `/sdcard/Android/data/org.xbmc.kodi/files/.kodi/temp/kodi.log`
- Kodi cached playlist/EPG copy: `.../addon_data/pvr.iptvsimple/iptv.m3u.cache-1` and
  `xmltv.xml.cache-1`.
- Verify a stream is really playing: `adb shell dumpsys audio | grep "new player piid"`.

## Verification done
- Kodi: log lines `Loaded 200 channels`, `Loaded '34' EPG channels`; Thai Premium and
  beIN Sports playback confirmed via audio-player entries.
- Televizo: playlist reloaded to 200 channels from the raw URL; Amarin TV played.
- GitHub: both raw URLs return HTTP 200 with the PC server stopped.

## Note on sources
Streams are public/free-to-air HLS endpoints gathered from iptv-org indexes, broadcaster
CDNs and public EPG projects. They rot over time — expect to re-probe and replace dead
ones.

## 2026-12-01 — "Premier League group cannot open" (fixed)

**Symptom.** Every channel in `Premier League / UK Sport` failed in Kodi with
`CVideoPlayer::OpenInputStream - error opening`; the rest of the playlist was fine.

**Root cause.** The 8 Sky/TNT entries come from the Xtream portal `vivapro.ddno.us:8080`,
which answers with a 302 to an edge node (`192.142.x.x:8089/live/play/<token>/<id>`).
**Those play tokens are single-use.** Proven directly:

    hit 1 -> 200      hit 2 -> 555      hit 3 -> 555      hit 4 (with Range) -> 555
    (a token reused ~40 min later -> 509 = expired)

Kodi's default file path (`CFileCache` + `CCurlFile`) opens a URL twice — a probe/size pass
and then the read pass — and reuses the *already-redirected* edge URL. Second open burns an
already-used token, so the edge returns **555** and the channel never starts:

    CCurlFile::Open - <http://192.142.28.22:8089/live/play/<token>/237524> Failed with code 555

Nothing was wrong with the streams (both the portal and the edge serve fine from a PC) or
with the box. User-Agent was ruled out: 10 different UAs all returned 200. Concurrency was
ruled out: 3 parallel fetches all returned 200.

**Fix.** Route those entries through `inputstream.ffmpegdirect`, which makes a single
connection and never reopens the redirected URL. Added per entry in `final5.m3u`:

    #KODIPROP:inputstream=inputstream.ffmpegdirect
    #KODIPROP:inputstream.ffmpegdirect.is_realtime_stream=true

Verified on the box: `inputstream.ffmpegdirect: OpenStream()` -> `Input #0, mpegts`
(1920x1080 h264 50fps + EAC3), `Player.GetActivePlayers` = video, speed 1, no 555.

**Still dead, by design.** `Premier Sports 1/2` are DASH **CENC** (`.../dash/enc/.../cenc.mpd`).
The MPD declares Widevine (`edef8ba9`) + PlayReady (`9a04f079`) but carries **no `<laurl>`**,
so there is no license server to ask — they cannot decrypt on any player. Renamed with a
`(DRM)` suffix and pinned to `inputstream.adaptive` + `manifest_type=mpd` so they fail
cleanly instead of stalling the group.

**Direct-stream replacement tried and rejected.** iptv-org was probed for these channels;
from Thailand the UK feeds are geo-blocked (403 on every stmify/CDN URL, 404 on the
`37.49.224.5` mirrors). Only `TNTSportsPremium.cl` played. The portal stays the right source.

### Useful for next time
- Kodi JSON-RPC (drive playback without the remote): enable `services.webserver`, then
  `adb forward tcp:19090 tcp:9090` and speak JSON-RPC over TCP.
  `PVR.GetChannels {channelgroupid:6}`, `Player.Open {item:{channelid:N}}`,
  `Player.GetActivePlayers` (empty = it died), `Player.GetProperties {speed}` (1 = playing).
- Kodi must be the **foreground** app or MediaCodec has no surface: you get
  `VideoView creation failed!!` and a software-decode fallback that looks like a stream defect.
- A live channel that "opens then instantly closes" with no 555 is usually this surface
  problem, not the stream.
- The single-use-token trap applies to **any** portal of this kind: if a channel works in a
  PC player but not on the box, hit the edge URL twice with curl before blaming the box.

## 2026-12-01 — one IPTV app: **Televizo** (TiviMate and Kodi removed)

Three IPTV apps were competing. Tested each against the same Premier League stream
(`Sky Sports MAIN EVENT`, a single-use-token portal URL) and measured real throughput
(`/proc/net/xt_qtaguid/stats`, rx bytes per app uid) rather than trusting the UI:

| app | plays token channels | EPG | playlist refresh | verdict |
|---|---|---|---|---|
| **Televizo 1.9.9.44** | **yes, 14-15 MB/8s** | yes, logos + programme titles | from the GitHub raw URL | **keep** |
| Kodi 21.3 | yes, but only after the `ffmpegdirect` KODIPROP patch | yes | yes | removed (heavy: ~70 MB data, needs a patch to work at all) |
| TiviMate 4.7.0 | n/a | best guide | **no** — free tier locks the URL field, stuck on the dead `http://10.8.0.187:8080/final5.m3u`, categories render empty | removed |

Why Televizo wins: ExoPlayer re-requests the **portal** URL on every open, so it always gets a
fresh redirect token — it never hits the single-use-token 555 bug that made Kodi need the
KODIPROP patch in the first place. It needs no premium for playback, has a real guide, and its
playlist lives on the GitHub raw URL so edits here propagate on refresh.

Verified after consolidation: Sky Sports MAIN EVENT, TNT Sports and Sky Sports PLUS all
pulled 2-15 MB/8s (i.e. genuinely playing, not stalled).

**Restore either app** (both were removed with data kept): reinstall from the APK —
`adb install apk/TiviMate-4.7.0-base.apk` — Kodi needs a fresh armv7 APK from kodi.tv.
The `#KODIPROP` lines left in `final5.m3u` are inert for every player except Kodi; they cost
nothing and make the playlist Kodi-correct if it ever comes back.

### Final app roster (3rd party)
`com.ottplay.ottplay` Televizo (IPTV) · `org.smarttube.stable` SmartTube (YouTube, no ads) ·
`org.videolan.vlc` VLC · `com.leanbitlab.ltvL` launcher.
Play Store removed again after the A/B test: it was ~109 MB of RAM in two processes and
Televizo runs fine without it (install apps with `adb install`; restore with
`adb shell pm install-existing com.android.vending`).
Box after all work: **48 -> 47 packages, MemAvailable ~1.14 GB** (was 848 MB at the start).

### Driving a leanback TV app over adb, without a remote
- `uiautomator dump` **steals focus** on this box and the launcher takes the screen back —
  which looks exactly like the app crashing. Use `screencap` crop + `input tap x y`, and
  assert with `dumpsys activity activities | grep mResumedActivity`.
- `input tap` needs `x y` **space-separated** (`tap 159 625`), not `x,y`.
- Screencap never shows the video plane: a playing channel is a black rectangle. Prove
  playback with per-uid rx bytes, not pixels.
- A playing live channel's top-left counter is a **clock** (04:49 PM), not elapsed time.
- Televizo activities: `.StartActivity` -> `.MainActivity` -> `.channelList.ChannelListActivity`
  -> `.channelDetails.ChannelDetailsActivity` (playback starts on the details screen).
  `.MainActivity` is not exported, so always launch `.StartActivity`.

## 2026-12-01 — verified the app really pulls the list from GitHub

Televizo -> Settings -> Playlists shows the source and its last download:

    Free IPTV
    https://raw.githubusercontent.com/patnawa/mibox-iptv/main/final5.m3u
    Updated: 1 December 2026 — 05:22:40 PM

**Round-trip proof** (do this whenever you doubt the chain):
1. append a throwaway channel to `final5.m3u`, commit, push;
2. poll until raw serves it (`curl ...?cb=$RANDOM | grep <marker>`) — the CDN caches
   for a few minutes, so a push is **not** visible immediately (took 8 x 15 s here);
3. in the app: Settings -> Update playlist -> **Yes**, wait ~20 s;
4. the new group appears in the groups drawer. Removing the marker and repeating made it
   disappear again -> the box's list is genuinely GitHub's content, not a stale local copy.

`ZZ-GITHUB-TEST` / `GITHUB-PULL-OK` was that marker; it is gone from the playlist and from
the box. Current group counts on the box match the file exactly, e.g.
`Premier League / UK Sport 10`, `All channels 200`, `Documentaries 35`, `Thai Free TV 47`.

**"How often to update?" = Everyday**, but it did not refresh on its own between
30 Nov 22:40 and 1 Dec 17:22 despite many app restarts — treat auto-update as
unreliable and hit **Update playlist** after any GitHub edit (or do it over adb).

### Reading the app's state over adb (no root, config is in private storage)
- `uiautomator dump` **works** on `.playlists.PlaylistActivity`, `.settings.SettingsActivity`
  and `.channelList.ChannelListActivity` (gives the URL + Updated stamp, channel and group
  names) but returns `ERROR: null root node` on some screens/dialogs — retry or read a
  screenshot instead.
- Screenshot **byte size identifies the screen state** without looking at it:
  plain Settings = 57,250 B, confirm dialog = 65,202 B, dialog result = 82,330 B,
  groups drawer with the marker = 84,890 B, without = 82,330 B. Cheap state oracle.
- On `.MainActivity` the top-right icon opens **Settings**; on a channel list the same
  position is **View** (view mode) — different screens, same coordinates. The top bar
  descriptions are `Navigate up / Search… / Multiple favorites / Sorting / View`.
- Top-level activities: `.StartActivity` -> `.MainActivity`; `SettingsActivity`,
  `PlaylistActivity`, `MoreSettingsActivity`, `channelList.ChannelListActivity`.

## 2026-12-01 — Premier League group: 8 of 10 verified playing

Tested every channel of `Premier League / UK Sport` on the box in Televizo, measuring per-uid
rx bytes (`/proc/net/xt_qtaguid/stats`, uid 10070) for 7 s after a 14 s settle:

    Premier Sports 1 (DRM)       0 MB  FAIL   <- CENC DASH, no license URL
    Premier Sports 2 (DRM)       0 MB  FAIL   <- CENC DASH, no license URL
    Sky Sports ACTION            6 MB  PLAYING
    Sky Sports FOOTBALL          8 MB  PLAYING
    Sky Sports MAIN EVENT       21 MB  PLAYING
    Sky Sports MIX                1 MB  PLAYING
    Sky Sports PLUS               4 MB  PLAYING
    Sky Sports PREMIER LEAGUE    2 MB  PLAYING
    TNT Sports                    2 MB  PLAYING
    TNT Sports HD ARG             1 MB  PLAYING

The 8 Sky/TNT feeds are the single-use-token portal channels that used to fail in Kodi —
they work in Televizo with no patch, because ExoPlayer re-requests the portal URL each open.

The 2 `(DRM)` channels also carry live EPG, so a tile appearing in the list proves nothing;
they fail because the MPD declares Widevine/PlayReady but ships no `<laurl>` — there is no
license server to ask, so no player can decrypt them. Replacements were searched again:
the only external Premier Sports feeds are `amg19223-*.playout.now3.amagi.tv`, which return
**403 to every User-Agent** (browser, VLC, okhttp) and to a premierleague-style Referer —
geo-locked to the Philippines. Nothing better exists, so they stay, labelled, in the group.

## 2026-12-01 — dead DRM channels removed

`Premier Sports 1 (DRM)` and `Premier Sports 2 (DRM)` deleted from `final5.m3u` (commit
`0a5758d`), together with their `#KODIPROP:inputstream=inputstream.adaptive` lines.
`Premier League / UK Sport` is now 8 entries, all verified playing.

Applied on the box and verified: groups drawer reads `Premier League / UK Sport  8`,
`grep -c DRM` over the app's UI dump returns 0, and Sky Sports MAIN EVENT still pulls
11 MB/7 s after the edit.

To re-add them if a license server ever appears:
    #EXTINF:-1 group-title="Premier League / UK Sport",Premier Sports 1
    #KODIPROP:inputstream=inputstream.adaptive
    #KODIPROP:inputstream.adaptive.manifest_type=mpd
    https://otte.live.fly.ww.aiv-cdn.net/lhr-nitro/live/clients/dash/enc/m6sqanvm2m/out/v1/f6beb46c6e9a4132ad739f3ca27df6aa/cenc.mpd

## 2026-12-03 — football / sport / documentary rebuilt on a premium panel

The old sport and documentary groups were scraped free feeds: no Sky Sports, no real
TNT, and 4/8 of the UK group and 5/14 of the beIN group were dead or mislabelled.

They now come from the Xtream panel already used for the Sky/TNT token channels
(`vivapro.ddno.us:8080`, `max_connections: 1`). Work done with `tools/`:

1. `portal_pull.py` cached the whole catalogue: 188 categories, 7294 streams.
2. `portal_select.py` picked 149 premium sport/doc channels by name (Sky Sports,
   TNT, Premier Sports, beIN 1-9 + EN/FR/TR, Sky Sport DE/IT, Sport TV, DAZN,
   ESPN NL, Fox AU, Movistar, RMC, Discovery/Nat Geo/History tiers).
3. `probe.py` probed each one (own TS + H.264/HEVC SPS parser — ffmpeg's static
   build segfaults on this box, PyAV misreads these streams): resolution, fps,
   bitrate, liveness. 105 worked; `variants.py` retried the rest on their other
   feeds and recovered 12 more.
4. The previous playlist was re-probed the same way (164/198 alive) and only its
   survivors were carried over.
5. `build_playlist.py` wrote 241 channels in 15 groups with clean names and guide ids.
6. The result was verified **on the Mi Box**, not just here: a static armv7 curl was
   pushed to `/data/local/tmp/curl` and every entry was fetched from the box itself
   (`tools/verify_on_box.py`, evidence in `boxverify.txt` — HTTP code, bytes, speed).

Edge facts: a panel URL 302s to a single-use token, so the location must be opened
once; edges close after a few MB and the player reconnects; two concurrent panel
probes make the edges answer 555/509. The Indian and Italian-Calcio edges are dead
from here, so Sky Calcio 1-7 / ESPN AU / STAR-SONY IN are left out.

Guide: 43 channels with programmes (was 34), 2467 programmes (was 1960), using the
existing schedulesdirect ids plus the epgshare01 UK guide for TNT 1-4, LFC TV,
Discovery/Nat Geo/Quest/DMAX UK.

Refresh with `tools/refresh.sh` (add `--no-box` to skip on-device verification).
See `CHANNELS.md` for the group map and the panel quirks.

## 2026-12-04 — playlist + guide now live ON the box (no outside host)

The box used to pull both files from `raw.githubusercontent.com`. It no longer
contacts any host for the list or the guide: they sit in `/sdcard/iptv/` on the
box itself and Televizo reads them from a **loopback-only** HTTP server
(`127.0.0.1:8080`). Only the channel streams themselves go to the internet, which
they always did.

What the box holds now:

* playlist source `IPTV box` → `http://127.0.0.1:8080/final5.m3u`
* guide source `Local EPG` → `http://127.0.0.1:8080/epg.xml`
* files `/sdcard/iptv/final5.m3u` and `/sdcard/iptv/epg.xml`
* server: busybox `httpd` from `/data/local/tmp/busybox`, bound to 127.0.0.1 only
  (nothing on the LAN or internet can reach it)
* the GitHub playlist/EPG entries were deleted from the app

Why a loopback server at all: Televizo can attach a playlist file, but its EPG
field only accepts `http(s)://`/`ftp://`, and `file://` gives "EPG not found".
A local HTTP server makes both work the same way HTTP always did, including the
normal "Update playlist" button and the daily auto-update — while staying on the box.

Also installed for this: **Fossify File Manager** (`org.fossify.filemanager`), because
the ROM only ships a stub DocumentsUI so the "attach a file" picker did nothing.

### Refresh (from this folder)

```sh
tools/push_local.sh             # push files, start server, update playlist + guide, verify
tools/push_local.sh --no-epg    # playlist only
tools/push_local.sh --no-app    # just copy the files, leave the app alone
```

It cold-starts Televizo, drives Settings → Update playlist / Update EPG data, and
then checks the on-screen channel count against `grep -c '^EXTINF' final5.m3u`
(currently 241) — so a silent half-refresh is caught.

Server control: `tools/box-local-serve.sh start|status|stop`.

### After a reboot

The server dies with the boot (no root means no boot hook). Fix: run
`tools/box-local-serve.sh start`, or just `tools/push_local.sh` which starts it.
Until then playback is unaffected — only refreshes fail, and the last playlist and
guide stay cached in the app.

### GitHub is now only a backup

The repo is unchanged and still good to have: if the box is wiped, re-add the raw
playlist URL once (`https://raw.githubusercontent.com/patnawa/mibox-iptv/main/final5.m3u`)
to get going, then switch back to the local file. Nothing about the box points there
unless you add it.

### Verified

* playlist refresh from `127.0.0.1:8080` → 241 channels, marker group appears and
  disappears with the file (proved the app reads the served copy, not a stale cache)
* guide refresh from `127.0.0.1:8080` → "Updated" stamp moves, programme titles and
  the full day's schedule render on channel details
* playback after the switch: TNT Sports 1 pulled 5.8 MB/8 s (0.23 MB/8 s while the
  portal token was still opening), i.e. genuinely streaming

## 2026-12-04 — moved the hosting to the Raspberry Pi (10.8.0.9)

The loopback server on the box worked, but a **reboot kills it** and Televizo's
guide cache does not survive a reboot either (the playlist does — see the reboot
test below). Hosting on the always-on Pi removes that chore: the box now reads the
same two files from `http://10.8.0.9:8080/`, which is still LAN-only, so no outside
host is involved and the house is not exposed.

Server (on the Pi, as user `msc`):

* `systemd` unit `iptv-http.service` — `python3 -m http.server 8080` rooted at
  `/srv/iptv`, `enabled` so it comes back by itself after a reboot
* files `/srv/iptv/final5.m3u` (header `x-tvg-url=http://10.8.0.9:8080/epg.xml`)
  and `/srv/iptv/epg.xml`
* port 8080 is not forwarded by the router → LAN only. The Pi also runs Tailscale
  (`100.119.122.39`) if the list ever needs to be reached from outside
* access: ssh key `alpha@…id_ed25519` added to `msc`'s `authorized_keys`

App on the box now: playlist `IPTV` → `http://10.8.0.9:8080/final5.m3u`,
guide `IPTV EPG` → `http://10.8.0.9:8080/epg.xml`. The box-side busybox server is
stopped (`tools/box-local-serve.sh` still exists as a fallback, e.g. if the Pi is
down and you must refresh with the PC off).

### Reboot test on the box (2026-12-04, before the move)

`adb reboot` → device back in 50 s. Result:

* busybox httpd: gone (expected, no root boot hook)
* playlist: **survived** — 241 channels and every group still listed from the app's
  own cache, Sky Sports Main Event still pulled 8.9 MB/8 s
* guide: **did not survive** — channel rows read "EPG not available" / "No data"

So a reboot alone never breaks playback; it leaves the box without an up-to-date
guide until something serves it. That asymmetry is why the guide now comes from the
Pi rather than the box.

### Verified after the move

* playlist + EPG fetch the Pi from the box itself (HTTP 200 on both, from the box)
* refresh through `tools/push_local.sh` → 241 channels, guide stamp moves, the
  day's schedule renders
* playback: Sky Sports Main Event 10.6 MB / 8 s

## 2026-12-04 — box moved to 5 GHz; the Wi-Fi ceiling was the stall

The football channels were not a source problem. Measured the link, not the player:

* box Wi-Fi: **2.4 GHz**, 2432 MHz, −57 dBm, 60 Mbps PHY → **11.9 Mbps** real
  (40 MB pulled from the Pi: 1.49 MB/s)
* the feeds, probed: beIN Sports 4 64.6 Mbps, beIN 1/2 English ~40, TNT Sports 4 31,
  Sky Sports Action 30, TNT Sports 1 27, Sky Sports Main Event 21.9

So every football feed was larger than the pipe. 2.4 GHz was turned off on the router;
the box re-associated to the 5 GHz BSS of `BE6500` by itself:

* now 5200 MHz, 260 Mbps PHY, same IP
* same 40 MB test: **14.6 MB/s = 116 Mbps** (≈10×)
* beIN Sports 4 (the heaviest) plays with steady traffic and no gaps; audio track
  `state:started`; no buffering spinner

Things learned while measuring:

* "0 bytes in 5 s" from Televizo is **not** a stall — ExoPlayer fills its buffer and
  stops reading. Judge by the audio track state, not by the byte counter.
* probe.py's kbps is a peak, not a sustained rate: the panel serves ~12 Mbps per
  connection whatever the stream claims. That is why the 4K Main Event feed is not
  worth using — the entry now points at the HD feed (237518) instead of 4K (237519).
* Televizo's Network buffer size is a **Premium** setting (only "Normal" is free).
* 5 GHz RSSI here is −73 (worse than 2.4's −57). It works, but a USB-Ethernet
  adapter (drivers `asix`, `ax88179`, `r8152`, `smsc95xx` are in the kernel,
  `EthernetTracker` uses `eth\d`) is the durable answer if 5 GHz turns flaky.

## 2026-12-04 — stability audit; 31 vetted channels added across new catalogues

The question was how to raise quality and variety with *stable* channels. A single
probe is not evidence: the panel hands out single-use edge tokens and flapping
origins pass once. So acceptance now requires repeatability.

New tooling:

* `tools/select_stable.py` — proposes channels only from catalogue areas the
  playlist lacks (US, Canada, Australia, Italy/Spain depth, Arabic/French news,
  kids), de-duplicated against the current list. It now runs inside `refresh.sh`,
  so the extra set is re-probed every refresh and dies out on its own.
* `tools/stability.py` — probes every candidate in **three time-separated passes**
  and ranks by pass rate; only 3/3 is accepted.
* `tools/merge_audited.py` — merges accepted rows sorted into their groups.

Result of the first audit: 66 candidates, 33 passed 3/3, 31 were added (2 were
duplicate names). On the box every single one of the 31 pulled real video —
32 strong, 1 weak, 0 dead — so 272 channels now.

What the data says about the "other" catalogues:

* ES is rich and fast: #VAMOS 26 Mbps, DAZN Sports 1 20 Mbps, both 1080p.
* Arabic/French news is reliable: Al Hadath, Al Arabiya, France 24 Arabic all
  1080p; BBC Arabic/DW/Euronews 720p.
* Kids (FR) is solid, 720p, 9 channels.
* US/Canada is mostly broken: ESPN, ESPN2, NBA TV, NFL Network, NHL Network,
  ESPN News, Tennis Channel, all Sportsnet feeds answer but return no video.
  Only ESPN U, Fox Sports 2, TSN 2 and TSN 5 carry video and were kept.
* Italy: only Sky Sport Arena plays; the Calcio/Football/Max/24 feeds fail.

Also fixed `tools/box_report.py` — it split on `|`, so channel names containing a
pipe were reported dead even when the box pulled 20 MB from them.

## 2026-12-04 (later) — alternates for dead favourites; LatAm/Africa/AU breadth

Second pass, same 3-pass gate plus a box pull, plus an app decode check for the
risky ones.

New tool `tools/hunt.py` builds two candidate sets:

* `hunt.py alternates` — other feeds of valuable dead/absent channels across every
  catalogue: ESPN and ESPN2, NBA TV, NFL Network, Sportsnet, Sky Calcio.
* `hunt.py variety` — deliberate breadth: Al Jazeera (AR/EN/Doc/Mubasher),
  SuperSport, Australia, Argentina/Brazil/Mexico/LatAm.

71 candidates, three passes each. 16 reached 3/3, 15 were merged:
Al Jazeera Mubasher/Arabic/English/Documentary, NBA TV (CA), NITV and SBS (AU),
ESPN (BR/AR/MX), ESPN 2 (MX), ESPN+ (AR), SporTV (BR), Fox Sports 1/2 (MX),
TNT Sports (AR). The Al Jazeera Arabic HD 720p duplicate was dropped because the
1080p FHD feed won.

On the box: 12 strong, 1 weak (SporTV), 3 dead-on-curl. Two of those three are
the `getaj.net` Al Jazeera feeds — the box's static curl has no resolver, so it
returns 000 on any external hostname while the app plays them fine. Confirmed in
the app: Al Jazeera Arabic FHD, Al Jazeera Documentary and Fox Sports 1 (MPEG-2)
all opened a real decoder (1920x1080, and 1280x720 for the MPEG-2 stream) with
audio `state:started`. 287 channels.

Wired in so it self-maintains: every accepted core was added to the
`tools/select_stable.py` WANT tables, and `refresh.sh` already re-probes the whole
current playlist through `m3u_to_cands.py`, so a channel that dies is dropped and
a sibling core is proposed in its place.

What the probe data says about the new areas:

* Brazil/Mexico/Argentina carry ESPN at 2-5 Mbps 1080p — cheap but real. Mexico's
  Fox Sports 1/2 are MPEG-2 720p and decode fine on the box.
* NBA TV works on the Canadian id (175780, 10 MB pulled on the box); the US id is
  dead. That is the one US sport favourite recovered.
* Every SuperSport feed (`|AF|` 1-10, DSTV SuperSport bouquet) and both DSTV ESPN
  feeds are dead 0/3. Africa stays out of the list.
* Every `253xxx` Sky Calcio feed (Sky Sport Calcio FHD, Sky Calcio 1-7 FHD/HD) is
  dead; the older Sky Sport Arena id remains the only Italian sport feed.
* All Sportsnet feeds, both NFL Network feeds, CA Sportsnet PPV/World/News and
  CA NFL Network fail. CA TSN 1/3 also fail.
* Australia: SBS and NITV work; ABC, Channel 9/10, Sky News Extra, Fuel, Outdoor,
  Pac-12, ACC, Channel 7 (already carried) fail.

## TiViMate (Mi Box)

TiViMate 5.3.3 cannot import this playlist over m3u — every file, including
small attribute-free ones, CRLF ones and public iptv-org lists, imports as
"Channels: 1". The files are fine; the box pulls all of them. Use the panel as
an **Xtream Codes** source instead (Settings > Playlists > Add playlist >
Xtream Codes, server `http://vivapro.ddno.us:8080`, same user/pass), which
registers the full 7,297-channel catalogue in one go. The curated m3u stays the
source for Televizo and Kodi.

`tools/verify_on_box.py` now resolves the panel host at runtime — the hard-coded
IP was an edge node, not the host, and returned NODEDIRECT for every row.
