#!/usr/bin/env python3
"""Check sitemap dates by default. Use --write to update them from page text."""

from sitemap_lastmod_from_content import main


if __name__ == "__main__":
    raise SystemExit(main(default_check=True))
