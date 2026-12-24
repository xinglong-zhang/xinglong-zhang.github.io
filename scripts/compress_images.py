#!/usr/bin/env python3
"""Shrink JPEG and PNG images in place, keeping their name and format.

Runs from pre-commit on newly added or changed images; images that are already
committed are skipped, even with `pre-commit run --all-files`. To run it by hand
after `git add`:
    pre-commit run compress-images

Images are scaled down to at least twice the size the site shows them at, and
saved again without camera metadata such as GPS location. The original is left
untouched if the result doesn't match it or the saving is small.
"""

import io
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from compress_common import block_diff, human_size, staged_files
from PIL import Image, ImageOps

# Longest side in pixels, by folder. The first match is used.
MAX_SIDE = [
    ("images/logo/", 800),
    ("images/people/", 1000),
    ("images/social/", 1600),
    ("images/visits/", 1600),
    ("pubs/covers/", 1600),
    ("", 2200),
]
JPEG_QUALITY = 85
MIN_SAVING = 0.10  # replace only if at least 10% ...
MIN_SAVING_BYTES = 20 * 1024  # ... and 20 KB smaller
MIN_PSNR = 34  # overall likeness in dB; above about 35 is hard to see
MAX_SHIFT = 8  # largest allowed colour shift (0-255) in any 16x16 block
MAX_PALETTE_DIFF = 2  # stricter, so that photos don't show colour bands
GPS_TAG = 0x8825


def on_white(image):
    """RGB pixels of an image as seen on a white page."""
    rgba = image.convert("RGBA")
    white = Image.new("RGBA", rgba.size, "white")
    return np.asarray(Image.alpha_composite(white, rgba).convert("RGB"))


def matches(a, b):
    """Whether two RGB arrays look alike, ignoring fine JPEG noise."""
    d = b.astype(np.float32) - a.astype(np.float32)
    psnr = 10 * np.log10(255**2 / max(float((d**2).mean()), 1e-9))
    h, w = d.shape[:2]
    d = np.pad(d, ((0, -h % 16), (0, -w % 16), (0, 0)))
    blocks = d.reshape(d.shape[0] // 16, 16, d.shape[1] // 16, 16, 3)
    return psnr >= MIN_PSNR and np.abs(blocks.mean((1, 3))).max() <= MAX_SHIFT


def encode(image, **options):
    buffer = io.BytesIO()
    image.save(buffer, **options)
    return buffer.getvalue()


def encode_png(image, icc):
    options = {"format": "PNG", "optimize": True, "icc_profile": icc}
    if image.mode == "RGBA" and image.getextrema()[3][0] == 255:
        image = image.convert("RGB")  # the transparency is never used
    best = encode(image, **options)
    if image.mode in ("RGB", "RGBA"):
        method = (
            Image.Quantize.FASTOCTREE
            if image.mode == "RGBA"
            else Image.Quantize.MEDIANCUT
        )
        small = image.quantize(256, method=method, dither=Image.Dither.NONE)
        if block_diff(on_white(image), on_white(small)) <= MAX_PALETTE_DIFF:
            best = min(best, encode(small, **options), key=len)
    return best


def process(path):
    """Compress one image. Return (replaced, message)."""
    old_size = os.path.getsize(path)
    try:
        with Image.open(path) as original:
            kind = original.format
            if kind not in ("JPEG", "PNG") or getattr(original, "n_frames", 1) > 1:
                return False, f"{path}: not a plain JPEG or PNG, left as is"
            if original.mode not in ("L", "LA", "P", "RGB", "RGBA"):
                return False, f"{path}: {original.mode} colours, left as is"
            icc = original.info.get("icc_profile")
            has_gps = bool(original.getexif().get_ifd(GPS_TAG))
            image = ImageOps.exif_transpose(original)
            old_dims = image.size
            limit = next(n for folder, n in MAX_SIDE if path.startswith(folder))
            if max(image.size) > limit:
                if image.mode == "P":
                    image = image.convert("RGBA")
                image.thumbnail((limit, limit), Image.Resampling.LANCZOS)
            if kind == "JPEG":
                data = encode(
                    image,
                    format="JPEG",
                    quality=JPEG_QUALITY,
                    subsampling=0,  # full colour detail keeps thin lines clean
                    optimize=True,
                    progressive=True,
                    icc_profile=icc,
                    exif=b"",
                )
            else:
                data = encode_png(image, icc)

        saving = old_size - len(data)
        worthwhile = saving >= max(MIN_SAVING_BYTES, MIN_SAVING * old_size)
        if not worthwhile and not has_gps:
            return False, None
        with Image.open(io.BytesIO(data)) as result:
            if result.size != image.size:
                return False, f"{path}: size check failed, left as is"
            if not matches(on_white(image), on_white(result)):
                return False, f"{path}: appearance would change, left as is"
    except Exception as error:  # never block a commit on an odd image
        return False, f"{path}: could not be processed, left as is ({error})"

    with open(path, "wb") as f:
        f.write(data)
    message = f"{path}: {human_size(old_size)} -> {human_size(len(data))}"
    if image.size != old_dims:
        message += ", {}x{} -> {}x{}".format(*old_dims, *image.size)
    if has_gps:
        message += ", GPS location removed"
    return True, message


def main(paths):
    if "--all" in paths:  # also process images that are already committed
        paths = [p for p in paths if p != "--all"]
    else:
        staged = staged_files()
        paths = [p for p in paths if p in staged]
    if not paths:
        return 0
    workers = max(1, min(6, (os.cpu_count() or 2) - 2, len(paths)))
    with ProcessPoolExecutor(workers) as pool:
        results = list(pool.map(process, paths))
    for _, message in results:
        if message:
            print(message)
    changed = sum(replaced for replaced, _ in results)
    if changed:
        print(f"\n{changed} image(s) changed. Run 'git add' on them and commit again.")
    return 1 if changed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
