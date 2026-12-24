#!/usr/bin/env python3
"""Keep sitemap.xml in step with the HTML pages and PDFs in the repository.

Runs from pre-commit, or by hand with `make sitemap`. New files are added,
deleted ones are removed, and files changed in this commit get today's date.
The updated sitemap is staged, so it becomes part of the same commit.
"""

import os
import re
import subprocess
from datetime import datetime
from xml.sax.saxutils import escape, unescape

BASE = "https://xinglong-zhang.github.io/"
SITEMAP = "sitemap.xml"


def git(*args):
    out = subprocess.run(["git", *args], check=True, capture_output=True).stdout
    return os.fsdecode(out)


def url(path):
    if path.endswith(".html"):
        path = re.sub(r"(^|/)index\.html$", r"\1", path)
    return BASE + path


def main():
    files = [f for f in git("ls-files", "-z").split("\0") if f.endswith((".html", ".pdf"))]
    files.sort(key=lambda f: (f.endswith(".pdf"), url(f)))
    changed = set(git("diff", "--cached", "--name-only", "-z").split("\0"))
    now = datetime.now().astimezone().isoformat(timespec="seconds")

    old = ""
    if os.path.exists(SITEMAP):
        with open(SITEMAP, encoding="utf-8") as f:
            old = f.read()
    entries = re.findall(r"<loc>(.*?)</loc>\s*<lastmod>(.*?)</lastmod>", old, re.S)
    dates = {unescape(loc): date for loc, date in entries}

    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    for path in files:
        if path in changed:
            date = now
        else:
            date = dates.get(url(path)) or git("log", "-1", "--format=%cI", "--", path).strip()
        lines += [
            "<url>",
            f"<loc>{escape(url(path))}</loc>",
            f"<lastmod>{date}</lastmod>",
            "</url>",
        ]
    new = "\n".join([*lines, "</urlset>", ""])
    if new == old:
        return
    with open(SITEMAP, "w", encoding="utf-8") as f:
        f.write(new)
    git("add", SITEMAP)
    added = {url(f) for f in files} - dates.keys()
    removed = dates.keys() - {url(f) for f in files}
    print(f"{SITEMAP} updated: {len(files)} URLs, {len(added)} added, {len(removed)} removed")


if __name__ == "__main__":
    main()
