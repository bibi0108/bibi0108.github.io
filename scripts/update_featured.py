#!/usr/bin/env python3
"""Refresh ``data/featured.json`` from Naver's public popular-post list.

The home cover shows the four most popular posts on the Naver blog. Naver's
mobile web page publishes that ranking without a login:

    GET https://m.blog.naver.com/api/blogs/bibi0108/popular-post-list

(The ``Referer: https://m.blog.naver.com/bibi0108`` header is required; the
endpoint is an unofficial mobile-web API, so its shape may change.)

The script reads that list, keeps only posts that exist in ``content/posts``
(matched first by the log number in the post's ``naver_url``, then by the post
title) and writes the top four to ``data/featured.json``. The view count is
kept in the JSON as a record, but the page shows only the order.

    python3 scripts/update_featured.py              # fetch and update if the order changed
    python3 scripts/update_featured.py --dry-run    # print the new file, write nothing
    python3 scripts/update_featured.py --input saved.json   # parse a saved API response

Safety: when the request fails, the response is empty or fewer than four posts
match, the existing ``data/featured.json`` is left untouched and the script
exits non-zero. A successful fetch whose order and slugs match the current
file changes nothing (exit 0), so a scheduled run only commits real changes.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

BLOG = "bibi0108"
API = "https://m.blog.naver.com/api/blogs/%s/popular-post-list" % BLOG
KST = timezone(timedelta(hours=9))
ROOT = Path(__file__).resolve().parent.parent
POSTS_DIR = ROOT / "content" / "posts"
FEATURED_PATH = ROOT / "data" / "featured.json"
COUNT = 4

MOBILE_UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"
)


def fetch_popular() -> dict:
    """One GET to Naver's popular-post list. Raises on any network error."""
    request = urllib.request.Request(
        API,
        headers={
            "User-Agent": MOBILE_UA,
            "Referer": "https://m.blog.naver.com/%s" % BLOG,
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        body = response.read()
    return json.loads(body.decode("utf-8"))


def norm_title(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def log_number(naver_url: str | None) -> str | None:
    match = re.search(r"blog\.naver\.com/[^/]+/(\d+)", naver_url or "")
    return match.group(1) if match else None


def post_index() -> dict:
    """Lookup table: ('log', number) and ('title', text) -> post."""
    index: dict = {}
    for path in sorted(POSTS_DIR.glob("*.json")):
        post = json.loads(path.read_text(encoding="utf-8"))
        log = log_number(post.get("naver_url"))
        if log:
            index.setdefault(("log", log), post)
        for title in (post.get("title"), post.get("nav_title")):
            if title:
                index.setdefault(("title", norm_title(title)), post)
    return index


def build_items(response: dict, index: dict) -> list[dict]:
    """Top four posts from the API list that also exist in content/posts."""
    listing = ((response or {}).get("result") or {}).get("popularPostList") or []
    items: list[dict] = []
    seen: set[str] = set()
    for entry in listing:
        log = str(entry.get("logNo") or "")
        title = norm_title(entry.get("titleWithInspectMessage") or "")
        post = index.get(("log", log)) or index.get(("title", title))
        if not post or post["slug"] in seen:
            continue
        seen.add(post["slug"])
        items.append(
            {
                "rank": len(items) + 1,
                "slug": post["slug"],
                "naver_log_no": log,
                "naver_title": entry.get("titleWithInspectMessage") or post.get("title") or "",
                "view_count": entry.get("viewCount"),
            }
        )
        if len(items) == COUNT:
            break
    return items


def order_key(items: list[dict]) -> list[tuple[str, str]]:
    """What the cover shows: the slug order and the log numbers behind it."""
    return [(str(item.get("slug") or ""), str(item.get("naver_log_no") or "")) for item in items]


def read_existing() -> dict:
    if not FEATURED_PATH.exists():
        return {}
    try:
        return json.loads(FEATURED_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def write_atomic(data: dict) -> None:
    FEATURED_PATH.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    handle, tmp_name = tempfile.mkstemp(
        prefix=".featured-", suffix=".json.tmp", dir=str(FEATURED_PATH.parent)
    )
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as tmp:
            tmp.write(text)
        os.chmod(tmp_name, 0o644)
        os.replace(tmp_name, FEATURED_PATH)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="print the result without writing")
    parser.add_argument("--input", help="parse a saved API response instead of fetching")
    args = parser.parse_args(argv)

    try:
        if args.input:
            response = json.loads(Path(args.input).read_text(encoding="utf-8"))
        else:
            response = fetch_popular()
    except (OSError, ValueError, urllib.error.URLError) as exc:
        print("featured: could not read the popular-post list: %s" % exc, file=sys.stderr)
        print("featured: kept data/featured.json as it is", file=sys.stderr)
        return 1

    items = build_items(response, post_index())
    if len(items) < COUNT:
        print(
            "featured: only %d of %d featured posts matched content/posts; kept data/featured.json"
            % (len(items), COUNT),
            file=sys.stderr,
        )
        return 1

    existing = read_existing()
    new_data = {
        "source": "naver-popular",
        "source_url": API,
        "updated_at": datetime.now(KST).isoformat(timespec="seconds"),
        "items": items,
    }

    if order_key(existing.get("items") or []) == order_key(items):
        print("featured: order unchanged (%s)" % ", ".join(item["slug"] for item in items))
        return 0

    if args.dry_run:
        print(json.dumps(new_data, ensure_ascii=False, indent=2))
        print("featured: dry run, data/featured.json not written", file=sys.stderr)
        return 0

    write_atomic(new_data)
    print("featured: updated data/featured.json (%s)" % ", ".join(item["slug"] for item in items))
    return 0


if __name__ == "__main__":
    sys.exit(main())
