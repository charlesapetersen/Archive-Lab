#!/bin/bash
# $0 functional proof of W50.rc-proc-vertical-cjk-warning: compiles the production VisionClient and VerticalScript
# with a tiny command-line host and reads rendered pages (vertical and horizontal Japanese and Chinese, English,
# sideways English, blank). No app window, key, network or output folder; every page is in one temporary directory.
set -euo pipefail
. "$(dirname "$0")/../../ops/autonomous/heavy-enter.sh"
cd "$(dirname "$0")/.."

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

. scripts/vision-client-sources.sh
core="$(bash "$PWD/scripts/archivecore-cache.sh" "$(cd .. && pwd)" -O)"
bash "$PWD/scripts/processorcore-lib.sh" "$work/pc" "$core"
swiftc -parse-as-library \
    -I "$core" -L "$core" -I "$work/pc" -L "$work/pc" -lProcessorCore -lArchiveCore \
    "${vision_client_sources[@]}" \
    "$PWD/scripts/vertical-script-headless.swift" \
    -o "$work/vertical-script-headless"
"$work/vertical-script-headless"
