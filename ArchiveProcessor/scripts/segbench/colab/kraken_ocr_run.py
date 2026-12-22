"""Run the BHL Kraken/BLLA + PP-OCRv6 medium configuration on staged JPEGs.

References stay on the Mac. This process checkpoints private page readings.
Run under the heavy lock when using --device cpu or mps on the Mac.
"""

import argparse
import hashlib
from importlib import metadata, resources
import io
import json
import os
from pathlib import Path
import random
import re
from time import monotonic
from urllib.request import urlopen

KRAKEN_REVISION = "3e6893a0d5eb06273494bfcdb9d3cac6159e0611"
WEIGHTS_SHA256 = "15313b51ace64cbfa81f8f6ef25ad64f04e5a6fb7f7823e67b107527bc081ac9"
WEIGHTS_URL = "https://zenodo.org/records/21788410/files/medium.safetensors"
AGREEMENT_ONLY = {"p086", "p094", "p096"}


def read_jobs(manifest, panel):
    rows = [json.loads(line) for line in manifest.read_text().splitlines()]
    expected = 99 if panel == "truth99" else 895
    if len(rows) != expected or len({row["id"] for row in rows}) != expected:
        raise ValueError(f"expected {expected} distinct {panel} pages")
    for row in rows:
        if not re.fullmatch(r"[\w.()-]+", row["id"]) or row["id"] in {".", ".."}:
            raise ValueError("invalid page ID")
        if not re.fullmatch(r"[0-9a-f]{64}", row["sha256"]):
            raise ValueError("invalid image digest")
    if panel == "truth99":
        if not AGREEMENT_ONLY <= {row["id"] for row in rows}:
            raise ValueError("expected the agreement-only pages in the owner manifest")
        rows = [row for row in rows if row["id"] not in AGREEMENT_ONLY]
    rows.sort(key=lambda row: row["id"])
    random.Random("W52.proc-local-compact-managed-ocr").shuffle(rows)
    if panel == "public895":
        # Cover historical print in the first slice while retaining every frozen page.
        rows.sort(key=lambda row: row["stratum"] != "L8")
    return rows


def image_bytes(root, row):
    data = (root / "images" / Path(row["image"]).name).read_bytes()
    if hashlib.sha256(data).hexdigest() != row["sha256"]:
        raise ValueError("staged image digest mismatch")
    return data


def slice_jobs(config, jobs):
    """Select a contiguous slice while every pack retains the full frozen manifest."""
    start = config.get("page_start", 0)
    stop = config.get("page_stop", len(jobs))
    if type(start) is not int or type(stop) is not int or not 0 <= start < stop <= len(jobs):
        raise ValueError("invalid page slice")
    return jobs[start:stop]


def verify_weights(path):
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != WEIGHTS_SHA256:
            raise ValueError("PP-OCRv6 recognizer digest mismatch")


def load_weights():
    # One 63,779,644-byte weight file lives on the runtime's local disk.
    path = Path("/content/kraken-ppocrv6-medium.safetensors")
    if not path.is_file():
        with urlopen(WEIGHTS_URL, timeout=120) as response:
            data = response.read(63_779_645)
        if hashlib.sha256(data).hexdigest() != WEIGHTS_SHA256:
            raise ValueError("PP-OCRv6 recognizer download digest mismatch")
        path.write_bytes(data)
    return path


def save(path, payload):
    temporary = path.with_suffix(".part")
    with temporary.open("w") as stream:
        json.dump(payload, stream, ensure_ascii=False)
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(path)


def collect(root, jobs, weights, out, args, config):
    import torch
    from kraken.configs import RecognitionInferenceConfig, SegmentationInferenceConfig
    from kraken.tasks import RecognitionTaskModel, SegmentationTaskModel
    from PIL import Image

    if args.device == "cuda" and not torch.cuda.is_available():
        raise RuntimeError("CUDA is required for this pack")
    dist = metadata.distribution("kraken")
    direct = json.loads(dist.read_text("direct_url.json") or "{}")
    revision = direct.get("vcs_info", {}).get("commit_id")
    if args.device == "cuda" and revision != KRAKEN_REVISION:
        raise ValueError("install the pinned GPU-aware Kraken revision")
    verify_weights(weights)
    blla = resources.files("kraken").joinpath("blla.mlmodel").read_bytes()
    settings = {
        "panel": config["panel"], "weights": WEIGHTS_SHA256, "blla": hashlib.sha256(blla).hexdigest(),
        "kraken": dist.version, "revision": revision, "torch": torch.__version__,
        "transformers": metadata.version("transformers"), "safetensors": metadata.version("safetensors"),
        "device": args.device, "batch_size": 32, "precision": "32-true",
        "gpu": torch.cuda.get_device_name(0) if args.device == "cuda" else None,
        "jobs": {row["id"]: row["sha256"] for row in jobs},
    }
    out.mkdir(parents=True, exist_ok=True)
    run = out / "settings.json"
    if run.exists() and json.loads(run.read_text()) != settings:
        raise ValueError("saved readings use different inputs or inference settings")
    save(run, settings)
    readings = out / "pages"
    readings.mkdir(exist_ok=True)
    selected = slice_jobs(config, jobs)
    pending = [row for row in selected if not (readings / (row["id"] + ".json")).exists()]
    if pending:
        segmenter = SegmentationTaskModel.load_model()
        recognizer = RecognitionTaskModel.load_model(str(weights))
        segmentation = SegmentationInferenceConfig(text_direction="horizontal-lr", accelerator=args.device,
                                                   precision="32-true")
        recognition = RecognitionInferenceConfig(batch_size=32, num_line_workers=0, padding=16,
                                                 bidi_reordering=True, accelerator=args.device, precision="32-true")
        start = monotonic()
        for i, row in enumerate(pending):
            if i and monotonic() - start >= config["seconds"]:
                break
            data = image_bytes(root, row)
            with Image.open(io.BytesIO(data)) as source:
                image = source.convert("RGB")
            start_page = monotonic()
            try:
                layout = segmenter.predict(im=image, config=segmentation)
                segmented = monotonic()
                lines = list(recognizer.predict(image, layout, recognition)) if layout.lines else []
                text = "\n".join(record.prediction for record in lines)
                result = {
                    "text": text, "status": "ok" if text.strip() else "blank",
                    "lines": len(layout.lines or []), "recognized": len(lines),
                    "segmentation_s": segmented - start_page, "recognition_s": monotonic() - segmented,
                }
            except Exception as exc:
                result = {"text": "", "status": "error", "error": f"{type(exc).__name__}: {exc}"[:300]}
            result.update(id=row["id"], sha256=row["sha256"], seconds=monotonic() - start_page)
            save(readings / (row["id"] + ".json"), result)
            print(f"{i + 1}/{len(pending)} {result['status']} {result['seconds']:.2f}s", flush=True)
            if i == 2 and all(
                json.loads((readings / (probe["id"] + ".json")).read_text())["status"] == "error"
                for probe in pending[:3]
            ):
                raise RuntimeError("first three attempts all failed")
    complete = sum((readings / (row["id"] + ".json")).is_file() for row in selected)
    save(out / "slice.json", {"pages": complete, "expected": len(selected), "complete": complete == len(selected)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pack", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--datasets", type=Path)
    parser.add_argument("--weights", type=Path)
    parser.add_argument("--device", default="cuda", choices=("cuda", "mps", "cpu"))
    parser.add_argument("--validate", action="store_true")
    args = parser.parse_args()
    config = json.loads((args.pack / "colab-pack.json").read_text())
    panel = config["panel"]
    if panel not in ("truth99", "public895") or not 0 < config["seconds"] <= 45 * 60:
        raise ValueError("invalid panel or slice duration")
    packed = args.pack / "datasets"
    datasets = args.datasets or (packed if packed.is_dir() else Path(os.environ.get("DRIVE_ROOT", "")) / "datasets")
    root = datasets / panel
    jobs = read_jobs(root / f"{panel}.jsonl", panel)
    selected = slice_jobs(config, jobs)
    if args.validate:
        for row in selected:
            image_bytes(root, row)
        if args.weights:
            verify_weights(args.weights)
        print(f"{len(selected)} staged inputs validated against {len(jobs)} frozen pages")
        return
    collect(root, jobs, args.weights or load_weights(), args.out, args, config)


if __name__ == "__main__":
    main()
