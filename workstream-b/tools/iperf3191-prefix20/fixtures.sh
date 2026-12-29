#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export LC_ALL=C TZ=UTC PATH=/usr/bin:/bin
dest=${1:-artifacts}
root=$(mktemp -d "$PWD/work.XXXXXX")
sha256sum -c SOURCE.sha256
tar xzf iperf-3.19.1.tar.gz -C "$root" --strip-components=1
for variant in stock prefix20; do
    if [[ $variant == prefix20 ]]; then
        patch --fuzz=0 -p1 -d "$root" <prefix20.patch
    fi
    dir="$dest/$variant"
    cp "$dir"/{iperf_config.h,version.h} "$root/src/"
    gcc -static -pthread -O2 -Wall -I"$root/src" fixture.c "$dir/libiperf.a" -lm -o "$dir/fixture"
done
