"""Shared assertions and Git fixtures for sitemap tests."""
import os
import subprocess

from sitemap_lastmod_from_content import compute, lastmod_error, sitemap_entries, utc_today


def assert_sitemap_lastmod(root, url):
    entries = sitemap_entries((root / "sitemap.xml").read_text(encoding="utf-8"))
    assert url in entries, f"missing sitemap URL: {url}"
    today = utc_today()
    change = compute(root, [url], today=today)[url]
    error = lastmod_error(entries[url], change.date, today)
    assert error is None, f"{url}: {error}"


def fixture_git(root, *args, when):
    return subprocess.check_output([
        "git", "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgSign=false", *args,
    ], cwd=root, env={
        **os.environ, "GIT_AUTHOR_NAME": "Fixture", "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
        "GIT_COMMITTER_NAME": "Fixture", "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
        "GIT_AUTHOR_DATE": when, "GIT_COMMITTER_DATE": when,
    }, text=True).strip()


def fixture_commit(root, paths, when, subject):
    # Create commits only in the disposable history used by the tests.
    try:
        parent = ["-p", fixture_git(root, "rev-parse", "--verify", "--quiet", "HEAD", when=when)]
    except subprocess.CalledProcessError:
        parent = []
    fixture_git(root, "add", "--", *paths, when=when)
    tree = fixture_git(root, "write-tree", when=when)
    commit = fixture_git(root, "commit-tree", tree, *parent, "-m", subject, when=when)
    fixture_git(root, "update-ref", "HEAD", commit, when=when)
    return commit
