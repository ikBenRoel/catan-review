#!/bin/bash
# Screenshot a page of web/ headlessly.  usage: night/shot.sh <path-under-web> <out.png> [WxH]
# e.g. night/shot.sh v2/index.html /tmp/x.png 1400x900
set -e
L=$HOME/.local/lib/pwdeps/root/usr/lib/x86_64-linux-gnu
export LD_LIBRARY_PATH=$L:$L/nss
cd "$(dirname "$0")/../web"
PORT=$((8800 + RANDOM % 100))
python3 -m http.server $PORT >/dev/null 2>&1 & SRV=$!
trap "kill $SRV" EXIT
sleep 1
SIZE=${3:-1400x900}
npx -y playwright@1.49.0 screenshot --wait-for-timeout=1500 --viewport-size=${SIZE/x/,} "http://127.0.0.1:$PORT/$1" "$2"
