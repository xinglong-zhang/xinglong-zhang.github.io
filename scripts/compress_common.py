"""Helpers shared by compress_pdfs.py and compress_images.py."""

import os
import subprocess

import numpy as np


def human_size(size):
    return f"{size / 2**20:.1f} MB" if size >= 2**20 else f"{size / 1024:.0f} KB"


def block_diff(a, b):
    """Largest mean difference in any 16x16 block of two RGB arrays."""
    d = np.abs(a.astype(np.int16) - b.astype(np.int16))
    h, w = d.shape[:2]
    d = np.pad(d, ((0, -h % 16), (0, -w % 16), (0, 0)))
    blocks = d.reshape(d.shape[0] // 16, 16, d.shape[1] // 16, 16, 3)
    return float(blocks.mean((1, 3)).max())


def staged_files():
    """Paths added or changed in the git index, relative to the repo root.

    Files that were only renamed are left out.
    """
    out = subprocess.run(
        ["git", "diff", "--cached", "--name-only", "-M100%", "--diff-filter=ACM", "-z"],
        check=True,
        capture_output=True,
    ).stdout
    return set(os.fsdecode(out).split("\0"))
