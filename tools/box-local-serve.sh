#!/bin/bash
# Loopback HTTP server ON the Mi Box, serving /sdcard/iptv to 127.0.0.1 only.
# Televizo's playlist and EPG point at http://127.0.0.1:8080/... so nothing is
# fetched from the internet and no outside host ever sees the box.
#
#   tools/box-local-serve.sh start    install busybox if needed, start on 127.0.0.1:8080
#   tools/box-local-serve.sh status   is it answering?
#   tools/box-local-serve.sh stop     kill it
#
# The server does not survive a reboot (no root for a boot hook); run `start`
# after booting, or just run tools/push_local.sh which starts it for you.
# Playback is unaffected while it is down — only playlist/EPG refreshes need it.
set -u
ADB="adb -s 10.8.0.156:5555"
BB=/data/local/tmp/busybox
ROOT=/sdcard/iptv
PORT=8080

ensure_busybox() {
  $ADB shell "[ -x $BB ]" >/dev/null 2>&1 || {
    echo "pushing busybox"
    $ADB push "$(dirname "$0")/bin/busybox-armv7l" "$BB" >/dev/null || return 1
    $ADB shell "chmod 755 $BB"
  }
}

case "${1:-start}" in
  start)
    ensure_busybox || { echo "busybox push failed"; exit 1; }
    $ADB shell "mkdir -p $ROOT"
    if $ADB shell "/data/local/tmp/curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:$PORT/epg.xml" 2>/dev/null | grep -q 200; then
      echo "already running on 127.0.0.1:$PORT"
      exit 0
    fi
    $ADB shell "nohup $BB httpd -p 127.0.0.1:$PORT -h $ROOT >/dev/null 2>&1 &" >/dev/null
    sleep 1
    code=$($ADB shell "/data/local/tmp/curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:$PORT/epg.xml" 2>/dev/null)
    [ "$code" = "200" ] && echo "serving $ROOT on 127.0.0.1:$PORT" || { echo "start failed (http $code)"; exit 1; }
    ;;
  status)
    code=$($ADB shell "/data/local/tmp/curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:$PORT/epg.xml" 2>/dev/null)
    if [ "$code" = "200" ]; then echo "up (127.0.0.1:$PORT)"; else echo "down (http ${code:-none})"; fi
    ;;
  stop)
    $ADB shell "pkill -f 'busybox httpd'" >/dev/null 2>&1
    echo stopped
    ;;
  *)
    echo "usage: $0 start|status|stop"; exit 2
    ;;
esac
