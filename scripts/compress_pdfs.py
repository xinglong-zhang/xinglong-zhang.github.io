#!/usr/bin/env python3
"""Shrink PDFs in place, but only if every page still matches the original.

Runs from pre-commit on newly added or changed PDFs; PDFs that are already
committed are skipped, even with `pre-commit run --all-files`. To run it by hand
after `git add`:
    pre-commit run compress-pdfs

Two methods are tried in turn, and the first that passes the checks is used:
  1. resample: reduce images above 240 dpi to 200 dpi JPEG
  2. palette:  store plots with at most 256 colours at full resolution
If neither passes, or the saving is small, the original is left untouched.
"""

import itertools
import os
import shutil
import subprocess
import sys
import tempfile
import zlib
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pymupdf
from PIL import Image

MIN_SAVING = 0.10  # replace only if at least 10% ...
MIN_SAVING_BYTES = 50 * 1024  # ... and 50 KB smaller
LARGE_FILE = 20 * 1024 * 1024  # suggest hosting elsewhere above this
MAX_DIFF = 6  # largest allowed colour change (0-255) in any 16x16 block
CHUNK = 12  # pages checked per task
MARKER = "PdfCompressedBy"  # stops a file from being compressed twice

pymupdf.TOOLS.mupdf_display_errors(False)
pymupdf.TOOLS.mupdf_display_warnings(False)


def mb(size):
    return f"{size / 2**20:.1f} MB"


def block_diff(a, b):
    """Largest mean difference in any 16x16 block of two RGB arrays."""
    d = np.abs(a.astype(np.int16) - b.astype(np.int16))
    h, w = d.shape[:2]
    d = np.pad(d, ((0, -h % 16), (0, -w % 16), (0, 0)))
    blocks = d.reshape(d.shape[0] // 16, 16, d.shape[1] // 16, 16, 3)
    return float(blocks.mean((1, 3)).max())


def is_marked(doc):
    info = doc.xref_get_key(-1, "Info")
    if info[0] != "xref":
        return False
    return doc.xref_get_key(int(info[1].split()[0]), MARKER)[0] != "null"


def save(doc, path):
    if doc.xref_get_key(-1, "Info")[0] != "xref":
        doc.set_metadata({"producer": "compress_pdfs.py"})
    info = int(doc.xref_get_key(-1, "Info")[1].split()[0])
    doc.xref_set_key(info, MARKER, "(compress_pdfs.py)")
    doc.save(path, garbage=4, deflate=True, use_objstms=1)


def resample(src, dst, pool):
    with pymupdf.open(src) as doc:
        doc.rewrite_images(dpi_threshold=240, dpi_target=200, quality=85)
        save(doc, dst)


def to_palette(task):
    """Return (xref, data, colours) for an RGB image, or None if it won't do."""
    xref, w, h, raw, stored = task
    image = Image.frombytes("RGB", (w, h), raw)
    small = image.quantize(256, kmeans=3, dither=Image.Dither.NONE)
    if block_diff(np.asarray(image), np.asarray(small.convert("RGB"))) > MAX_DIFF:
        return None
    data = zlib.compress(small.tobytes(), 9)
    if len(data) >= stored:
        return None
    return xref, data, bytes(small.getpalette("RGB"))


def rgb_images(doc):
    """Yield a task for each losslessly stored 8-bit RGB image."""
    for xref in range(1, doc.xref_length()):

        def key(name, xref=xref):
            return doc.xref_get_key(xref, name)[1]

        if (
            key("Subtype") != "/Image"
            or key("Filter") != "/FlateDecode"
            or key("ColorSpace") != "/DeviceRGB"
            or key("BitsPerComponent") != "8"
            or key("Decode") != "null"
            or key("Mask") != "null"
        ):
            continue
        w, h = int(key("Width")), int(key("Height"))
        raw = doc.xref_stream(xref)
        if len(raw) == w * h * 3:
            yield xref, w, h, raw, len(doc.xref_stream_raw(xref))


def palette(src, dst, pool):
    with pymupdf.open(src) as doc:
        tasks = rgb_images(doc)
        # A few images at a time, so that large PDFs don't fill the memory.
        while batch := list(itertools.islice(tasks, 24)):
            for result in filter(None, pool.map(to_palette, batch)):
                xref, data, colours = result
                doc.update_stream(xref, data, compress=False)
                doc.xref_set_key(xref, "Filter", "/FlateDecode")
                doc.xref_set_key(xref, "DecodeParms", "null")
                doc.xref_set_key(
                    xref,
                    "ColorSpace",
                    f"[/Indexed/DeviceRGB {len(colours) // 3 - 1}<{colours.hex()}>]",
                )
        save(doc, dst)


# Viewers smooth palette images differently at low zoom, so those pages are
# compared at 300 dpi with a little more tolerance. Each palette image has
# already been compared pixel by pixel above.
METHODS = [("resample", resample, 72, MAX_DIFF), ("palette", palette, 300, 10)]


def render(page, dpi):
    """Return the page as an RGB array, and the number of missing resources."""
    pymupdf.TOOLS.mupdf_warnings(reset=True)
    pix = page.get_pixmap(dpi=dpi, alpha=False, colorspace=pymupdf.csRGB)
    missing = pymupdf.TOOLS.mupdf_warnings(reset=True).count("cannot find")
    pixels = np.frombuffer(pix.samples, np.uint8)
    return pixels.reshape(pix.h, pix.w, 3), missing


def check_pages(task):
    """Return the first problem found in a range of pages, or None."""
    old_path, new_path, start, dpi, limit = task
    with pymupdf.open(old_path) as old, pymupdf.open(new_path) as new:
        if len(old) != len(new):
            return "page count changed"
        if len(old.get_toc()) != len(new.get_toc()):
            return "bookmarks changed"
        for i in range(start, min(start + CHUNK, len(old))):
            a, b, where = old[i], new[i], f"on page {i + 1}"
            if max(abs(x - y) for x, y in zip(a.rect, b.rect)) > 0.5:
                return f"size changed {where}"
            if a.get_text().split() != b.get_text().split():
                return f"text changed {where}"
            if len(a.get_links()) != len(b.get_links()):
                return f"links changed {where}"
            (pa, missing_a), (pb, missing_b) = render(a, dpi), render(b, dpi)
            if missing_b > missing_a:
                return f"content missing {where}"
            if pa.shape != pb.shape or block_diff(pa, pb) > limit:
                return f"appearance changed {where}"
    return None


def process(path, pool, tmp):
    """Compress one file. Return True if it was replaced."""
    old_size = os.path.getsize(path)
    if old_size < 2 * MIN_SAVING_BYTES:
        return False
    with pymupdf.open(path) as doc:
        if doc.needs_pass or doc.is_encrypted or doc.get_sigflags() > 0:
            print(f"{path}: encrypted or signed, left as is")
            return False
        if is_marked(doc):
            return False
        pages = len(doc)

    notes = []
    for name, method, dpi, limit in METHODS:
        candidate = os.path.join(tmp, f"{name}.pdf")
        try:
            method(path, candidate, pool)
            new_size = os.path.getsize(candidate)
            if old_size - new_size < max(MIN_SAVING_BYTES, MIN_SAVING * old_size):
                notes.append(f"{name}: little to gain")
                continue
            tasks = [
                (path, candidate, s, dpi, limit) for s in range(0, pages, CHUNK)
            ]
            problem = next(filter(None, pool.map(check_pages, tasks)), None)
        except Exception as error:  # never block a commit on an odd PDF
            problem = f"failed ({error})"
        if problem:
            notes.append(f"{name}: {problem}")
            continue
        shutil.copyfile(candidate, path)
        print(f"{path}: {mb(old_size)} -> {mb(new_size)} ({name}, {pages} pages checked)")
        return True

    print(f"{path}: left at {mb(old_size)} ({'; '.join(notes)})")
    if old_size > LARGE_FILE:
        print("  Still large: consider GitHub Releases or Zenodo instead.")
    return False


def staged_files():
    """Paths added or changed in the git index, relative to the repo root."""
    out = subprocess.run(
        ["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z"],
        check=True,
        capture_output=True,
    ).stdout
    return set(os.fsdecode(out).split("\0"))


def main(paths):
    staged = staged_files()
    paths = [p for p in paths if p in staged]
    if not paths:
        return 0
    changed = 0
    workers = max(1, min(6, (os.cpu_count() or 2) - 2))
    with ProcessPoolExecutor(workers) as pool, tempfile.TemporaryDirectory() as tmp:
        for path in paths:
            try:
                changed += process(path, pool, tmp)
            except Exception as error:
                print(f"{path}: could not be read, left as is ({error})")
    if changed:
        print(f"\n{changed} PDF(s) made smaller. Run 'git add' on them and commit again.")
    return 1 if changed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
