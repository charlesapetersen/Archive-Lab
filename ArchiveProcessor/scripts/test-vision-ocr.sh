#!/bin/bash
# $0 functional proof of the real in-process Apple Vision OCR backend. It compiles the production
# VisionClient with a deliberately tiny command-line test host, then sends it two CoreGraphics-generated
# PNGs (or, given image paths, reads those real photos and prints what came back; W40.d3). No app window, key, network, selected input folder, or output directory is involved.
set -euo pipefail
. "$(dirname "$0")/../../ops/autonomous/heavy-enter.sh"
cd "$(dirname "$0")/.."

work=$(mktemp -d)
cleanup() {
    rm -rf "$work"
}
trap cleanup EXIT

. scripts/vision-client-sources.sh
core="$(bash "$PWD/scripts/archivecore-cache.sh" "$(cd .. && pwd)" -O)"
bash "$PWD/scripts/processorcore-lib.sh" "$work/pc" "$core"
swiftc -parse-as-library \
    -I "$core" -L "$core" -I "$work/pc" -L "$work/pc" -lProcessorCore -lArchiveCore \
    "${vision_client_sources[@]}" \
    "$PWD/scripts/vision-ocr-headless.swift" \
    -o "$work/vision-ocr-headless"
"$work/vision-ocr-headless" "$@"
