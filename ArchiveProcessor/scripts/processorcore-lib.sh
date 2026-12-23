#!/bin/bash
# processorcore-lib.sh — build ProcessorCore as a static library, for the standalone swiftc harnesses that compile
# app sources importing it (VisionClient.swift does since a817b53cb).
#
# Usage: bash scripts/processorcore-lib.sh OUTDIR ARCHIVECORE_DIR
#   Writes OUTDIR/ProcessorCore.swiftmodule and OUTDIR/libProcessorCore.a against the ArchiveCore that
#   archivecore-cache.sh printed; pass OUTDIR to -I/-L and link -lProcessorCore before -lArchiveCore.
set -euo pipefail
out="${1:?usage: processorcore-lib.sh OUTDIR ARCHIVECORE_DIR}"
core="${2:?usage: processorcore-lib.sh OUTDIR ARCHIVECORE_DIR}"
cd "$(dirname "$0")/.."
sources=()
while IFS= read -r -d '' f; do sources+=("$f"); done \
    < <(find ProcessorCore/Sources/ProcessorCore -name '*.swift' -print0 | sort -z)
mkdir -p "$out"
xcrun swiftc -swift-version 6 -O -I "$core" -emit-module -emit-library -static -module-name ProcessorCore \
    -emit-module-path "$out/ProcessorCore.swiftmodule" -o "$out/libProcessorCore.a" "${sources[@]}"
