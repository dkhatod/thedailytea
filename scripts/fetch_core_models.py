"""Fetch the three core picture models at pinned revisions and verify SHA-256."""

from __future__ import annotations

import hashlib
import shutil
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODELS = {
    "u2netp.onnx": (
        "https://huggingface.co/tomjackson2023/rembg/resolve/"
        "cd3a3d6767a7859efea31ef0f2f373582cf06d82/u2netp.onnx",
        "309c8469258dda742793dce0ebea8e6dd393174f89934733ecc8b14c76f4ddd8",
    ),
    "realesr-general-x4v3.onnx": (
        "https://huggingface.co/Samo629/real-esrgan-onnx/resolve/"
        "4e98d089bf844f4ddeb2e76248e5c94d3938bf7c/realesr-general-x4v3.onnx",
        "ee28b94a5d06ff32c4920370417e094d1dc7aae4e568e2502afb3371377e41fd",
    ),
    "ppocr-v4-det.onnx": (
        "https://huggingface.co/SWHL/RapidOCR/resolve/"
        "1cfba2e90fc938db55889873735088de210cc173/PP-OCRv4/ch_PP-OCRv4_det_infer.onnx",
        "d2a7720d45a54257208b1e13e36a8479894cb74155a5efe29462512d42f49da9",
    ),
}


def sha256(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def fetch(name: str, url: str, digest: str, directory: Path) -> None:
    """Keep an existing verified model or atomically install a verified download."""
    if not url.startswith("https://"):
        raise ValueError("model URL must use HTTPS")
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / name
    if target.is_file() and sha256(target) == digest:
        print(f"{name}: verified")
        return
    partial = target.with_suffix(target.suffix + ".part")
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "thedailytea-models"})  # noqa: S310
        with urllib.request.urlopen(request, timeout=120) as response, partial.open("wb") as out:  # noqa: S310
            shutil.copyfileobj(response, out)
        if sha256(partial) != digest:
            raise ValueError(f"{name}: checksum mismatch")
        partial.replace(target)
        print(f"{name}: downloaded and verified")
    finally:
        partial.unlink(missing_ok=True)


def main() -> None:
    directory = ROOT / "backend/app/core/models"
    for name, (url, digest) in MODELS.items():
        fetch(name, url, digest, directory)


if __name__ == "__main__":
    main()
