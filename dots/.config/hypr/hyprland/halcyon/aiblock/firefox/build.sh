#!/bin/sh
# Builds aiblock-mv2.xpi and aiblock-mv3.xpi (unsigned) into OUT (default: dist/ next to this script).
#   sh build.sh [OUT]
set -e
here="$(cd "$(dirname "$0")" && pwd)"
out="${1:-$here/dist}"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
mkdir -p "$out"
for v in v2 v3; do
  mkdir -p "$work/$v" && cp -r "$here/src/." "$work/$v/" && cp "$here/manifest.$v.json" "$work/$v/manifest.json"
  rm -f "$out/aiblock-m$v.xpi"
  if command -v zip >/dev/null; then (cd "$work/$v" && zip -qr -X "$out/aiblock-m$v.xpi" .)
  else python3 -c "import shutil,sys; shutil.make_archive(sys.argv[1], 'zip', sys.argv[2])" "$work/aiblock-m$v" "$work/$v" &&
    mv "$work/aiblock-m$v.zip" "$out/aiblock-m$v.xpi"; fi
done
ls -l "$out"/aiblock-m*.xpi
