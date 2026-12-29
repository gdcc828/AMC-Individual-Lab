#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export LC_ALL=C TZ=UTC SOURCE_DATE_EPOCH=1753401600
export PATH=/usr/bin:/bin
unset CPATH C_INCLUDE_PATH LIBRARY_PATH LD_LIBRARY_PATH CONFIG_SITE PKG_CONFIG_PATH
umask 022
sha256sum -c SOURCE.sha256
dest=${1:-artifacts}
mkdir "$dest"
dest=$(realpath "$dest")
root=$(mktemp -d "$PWD/work.XXXXXX")
echo "Build tree: $root"
{
  gcc --version | head -1
  ld --version | head -1
  make --version | head -1
  dpkg-query -W gcc gcc-15 libc6-dev binutils make patch
  sha256sum /usr/bin/gcc /usr/bin/ld /usr/lib/x86_64-linux-gnu/libc.a
  echo "SOURCE_DATE_EPOCH=$SOURCE_DATE_EPOCH"
} > "$dest/toolchain.txt"
for variant in stock prefix20; do
  mkdir "$root/$variant" "$dest/$variant"
  tar xzf iperf-3.19.1.tar.gz -C "$root/$variant" --strip-components=1
  if [[ $variant == prefix20 ]]; then
    patch --fuzz=0 -p1 -d "$root/$variant" < prefix20.patch
  fi
  (
    cd "$root/$variant"
    out="$dest/$variant"
    sha256sum src/{iperf_api.c,net.c,net.h} > "$out/source.sha256"
    export CC=gcc CFLAGS="-O2 -g0 -ffile-prefix-map=$PWD=/build/iperf-3.19.1" LDFLAGS="-Wl,--build-id=sha1"
    ./configure --enable-static-bin --without-sctp --without-openssl --prefix=/opt/amc-iperf-offline >configure.log 2>&1
    make -j2 >build.log 2>&1
    cp src/version.h "$out/"
    cp src/iperf_config.h "$out/"
    cp src/.libs/libiperf.a "$out/"
    cp src/iperf3 "$out/iperf3-$variant"
    strip --strip-debug "$out/iperf3-$variant"
    file "$out/iperf3-$variant"
    if readelf -d "$out/iperf3-$variant" | grep -q NEEDED; then echo 'dynamic dependency' >&2; exit 1; fi
    timeout 60 make check >check.log 2>&1
    cp src/test-suite.log "$out/upstream-tests.log"
    "$out/iperf3-$variant" --version | head -1
  )
done
cp "$root/stock/LICENSE" "$dest/"
cmp "$dest/stock/iperf_config.h" "$dest/prefix20/iperf_config.h"
