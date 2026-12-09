#!/usr/bin/env python3
"""Update or check sitemap dates using the pages' Git content history."""
import sys

from sitemap_lastmod_from_content import main


if __name__ == "__main__":
    args = sys.argv[1:]
    if "--check" not in args:
        args = ["--write", *args]
    raise SystemExit(main(args))
