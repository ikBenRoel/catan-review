#!/bin/bash
# Headless screenshot.  usage: night/shot.sh <url-or-path-under-web> <out.png> [WxH] [wait-ms]
#   night/shot.sh http://127.0.0.1:8800/ /tmp/app.png 1400x900      (review desk app; server must run)
#   night/shot.sh index.html /tmp/old.png                             (old page in web/)
set -e
L=$HOME/.local/lib/pwdeps/root/usr/lib/x86_64-linux-gnu
export LD_LIBRARY_PATH=$L:$L/nss
SIZE=${3:-1400x900}; WAIT=${4:-3000}
URL=$1
if [[ $URL != http* ]]; then
  cd "$(dirname "$0")/../web"
  PORT=$((8900 + RANDOM % 100))
  python3 -m http.server $PORT >/dev/null 2>&1 & SRV=$!
  trap "kill $SRV" EXIT
  sleep 1; URL="http://127.0.0.1:$PORT/$1"
fi
npx -y playwright@1.49.0 screenshot --wait-for-timeout=$WAIT --viewport-size=${SIZE/x/,} "$URL" "$2"
