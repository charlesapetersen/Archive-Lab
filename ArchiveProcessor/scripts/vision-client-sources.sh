#!/bin/bash
# vision-client-sources.sh — sourced from ArchiveProcessor/ by the standalone swiftc harnesses that compile the
# production VisionClient. Sets `vision_client_sources`: the one list of what VisionClient.swift needs, so a source it
# gains is added once (S-450). Compile it against archivecore-cache.sh and processorcore-lib.sh; `OCRResult`,
# `OCRError` and `DocumentClassification` come from the harness.
vision_client_sources=(
    "$PWD/macOS/Sources/ArchiveProcessor/Models/DefaultsKeys.swift"
    "$PWD/macOS/Sources/ArchiveProcessor/OCR/VisionQueue.swift"
    "$PWD/macOS/Sources/ArchiveProcessor/OCR/PageVisionCache.swift"
    "$PWD/macOS/Sources/ArchiveProcessor/OCR/CPUPageGeometryCache.swift"
    "$PWD/macOS/Sources/ArchiveProcessor/OCR/ImageEncoding.swift"
    "$PWD/macOS/Sources/ArchiveProcessor/OCR/VisionClient.swift"
    "$PWD/macOS/Sources/ArchiveProcessor/OCR/ReadQualityFlag.swift"
    "$PWD/macOS/Sources/ArchiveProcessor/OCR/VerticalScript.swift"
)
