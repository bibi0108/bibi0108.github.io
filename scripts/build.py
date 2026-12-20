#!/usr/bin/env python3
"""Build the deployed HTML for bibi0108.github.io from content, data and templates.

Standard library only (Python 3.9+). No third-party packages, no install step.

    python3 scripts/build.py              # write index.html, poems/index.html,
                                          # blocks/index.html, posts/<slug>/index.html,
                                          # the old .html redirects, sitemap.xml
    python3 scripts/build.py --check      # build to a temp dir and fail if the
                                          # committed files differ
    python3 scripts/build.py --out DIR    # write somewhere else

Addresses carry no ``.html``: the home page is ``/``, the poem drawer ``/poems/``,
the question blocks ``/blocks/`` and each post ``/posts/<slug>/``. The old
``.html`` addresses still exist as small redirect pages, so links shared before
the switch (Naver, Threads, old comments) keep working.

The sitemap is generated too: the home page (dated by the newest post), the
poem-drawer page (dated by ``poems.json``'s ``lastmod``), the question-block page
(dated by ``blocks.json``'s ``lastmod``/``date`` when it has one, otherwise by the
newest post its blocks link to), and every post.

Sources
    content/posts/*.json   one file per post: metadata, body blocks, reference ids
    content/index.json     home page copy
    content/poems.json     poem-drawer page copy and the poems themselves
    content/blocks.json    question-block page copy and blocks
    data/references.json   the shared reference database, keyed by id
    templates/             page shells and partials

Templates use ``{{name}}`` for a value and ``{{> partial}}`` to include
``templates/partials/<partial>.html``. Nothing else is interpreted, so braces in
body HTML or math are left untouched.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import struct
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

SITE = "호기심 공구함"
SERIES = "호기심꽂이"
AUTHOR = "김은모"
BASE_URL = "https://bibi0108.github.io"

# Home-page tag tabs, in the order they are shown. The class gives each tag the
# same pastel accent the question-block filters use.
POST_TAGS = [
    ("뇌과학", "f-brain"),
    ("생물학", "f-bio"),
    ("공학", "f-eng"),
    ("언어", "f-lang"),
    ("심리", "f-psych"),
    ("신앙", "f-faith"),
]
TAG_CLASS = dict(POST_TAGS)
# Badge printed on a card that belongs to the 번외 (side-story) series.
EXTRA_BADGE = "번외"
# 시 서랍의 시는 명조로 읽는다. 사이트의 고딕 본문과 결을 달리하려고
# jsDelivr(fontsource)에서 Nanum Myeongjo만 이 페이지에 실어 온다.
POEM_FONTS = "\n".join(
    '<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/@fontsource/nanum-myeongjo@5/%s.css">'
    % weight
    for weight in (400, 700, 800)
) + "\n"
KATEX_CSS = (
    '<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16.9/dist/katex.min.css">'
)
KATEX_SCRIPTS = (
    '<script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.9/dist/katex.min.js"></script>\n'
    '<script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.9/dist/contrib/auto-render.min.js"\n'
    '  onload="renderMathInElement(document.body,{delimiters:[{left:\'$$\',right:\'$$\',display:true},'
    "{left:'\\\\(',right:'\\\\)',display:false}],throwOnError:false});\"></script>\n"
)
PRETENDARD = (
    "https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/"
    "variable/pretendardvariable-dynamic-subset.min.css"
)


def esc(value: str) -> str:
    """Escape text for HTML content or attributes (quotes included)."""
    return html.escape(value, quote=True).replace("\u00a0", "&nbsp;")


def esc_text(value: str) -> str:
    """Escape a citation string, leaving quotes as typographic characters."""
    return html.escape(value, quote=False).replace("\u00a0", "&nbsp;")


def date_label(iso: str) -> str:
    year, month, day = iso.split("-")
    return "%s. %d. %d." % (year, int(month), int(day))


def episode_label(post: dict) -> str:
    """How a post is numbered: '12화' normally, or its own ``label`` ('번외 1')."""
    return post.get("label") or "%d화" % post["id"]


def post_url(slug: str) -> str:
    """Where a post lives: the clean ``/posts/<slug>/``.

    Written from the site root, so it reads the same from any depth.
    """
    return "/posts/%s/" % slug


def post_slug(href: str) -> str | None:
    """The slug a post link points at, in either the clean or the old form."""
    match = re.match(r"(?:/)?posts/([^/]+?)(?:/|\.html)?$", (href or "").strip())
    return match.group(1) if match else None


def block_href(href: str) -> str:
    """A question block's link to its post, as the clean address."""
    slug = post_slug(href)
    return post_url(slug) if slug else href


def asset_path(src: str) -> str:
    """A body picture as a site-root path.

    Post bodies write pictures relative to ``posts/`` (``../assets/img/…``). A
    post page now sits two levels down at ``/posts/<slug>/``, so the leading
    step is dropped and the path is read from the root instead of gaining
    another one.
    """
    if src.startswith("../"):
        return "/" + src[3:]
    return src


def asset_file(src: str) -> str:
    """Where a picture sits in the repository (``assets/img/x.png``)."""
    return asset_path(src).lstrip("/")


def style_version(root: Path = ROOT) -> str:
    """Short content hash of style.css, attached to its link as ``?v=…``.

    GitHub Pages serves style.css with a ten-minute cache (``max-age=600``),
    and an in-app browser keeps the old copy until it expires. Changing the
    link whenever the file changes makes the next deploy load the new styles
    straight away.
    """
    return hashlib.sha256((root / "style.css").read_bytes()).hexdigest()[:8]


def read_json(path: Path):
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def _jpeg_aspect(handle) -> float | None:
    """Width / height from a JPEG's first frame header."""
    handle.seek(2)
    while True:
        marker = handle.read(2)
        if len(marker) < 2 or marker[0] != 0xFF:
            return None
        code = marker[1]
        while code == 0xFF:
            byte = handle.read(1)
            if not byte:
                return None
            code = byte[0]
        if code in (0xD8, 0xD9) or 0xD0 <= code <= 0xD7:
            continue
        raw = handle.read(2)
        if len(raw) < 2:
            return None
        length = struct.unpack(">H", raw)[0]
        if 0xC0 <= code <= 0xCF and code not in (0xC4, 0xC8, 0xCC):
            frame = handle.read(5)
            if len(frame) < 5:
                return None
            height, width = struct.unpack(">HH", frame[1:5])
            return width / height if height else None
        handle.seek(length - 2, 1)


def image_aspect(rel_path: str) -> float | None:
    """Width / height of a local image, read from its header (PNG, GIF, JPEG).

    Used to decide how a home-page thumbnail fills its frame: wide pictures are
    cropped to the card, square illustrations are shown whole. Anything that
    cannot be read keeps the safe whole-picture treatment.
    """
    path = ROOT / rel_path
    try:
        with path.open("rb") as handle:
            head = handle.read(26)
            if head[:8] == b"\x89PNG\r\n\x1a\n" and len(head) >= 24:
                width, height = struct.unpack(">II", head[16:24])
            elif head[:6] in (b"GIF87a", b"GIF89a"):
                width, height = struct.unpack("<HH", head[6:10])
            elif head[:2] == b"\xff\xd8":
                return _jpeg_aspect(handle)
            else:
                return None
    except OSError:
        return None
    return width / height if height else None


def thumb_fit(rel_path: str) -> str:
    """Card-thumb modifier: crop wide or tall pictures, keep the rest whole."""
    aspect = image_aspect(rel_path)
    if aspect is not None and (aspect >= 1.5 or aspect < 0.95):
        return " fit-cover"
    return ""


class Renderer:
    def __init__(self, root: Path):
        self.dir = root / "templates"
        self._cache: dict[str, str] = {}

    def read(self, name: str) -> str:
        if name not in self._cache:
            self._cache[name] = (self.dir / name).read_text(encoding="utf-8")
        return self._cache[name]

    def render(self, name: str, ctx: dict) -> str:
        text = self.read(name)
        text = re.sub(
            r"\{\{>\s*([\w./-]+)\s*\}\}",
            lambda m: self.render("partials/%s.html" % m.group(1), ctx).rstrip("\n"),
            text,
        )
        # {{#name}} ... {{/name}} — 값이 비어 있으면 통째로 사라진다(카드의 질문 줄처럼
        # 있을 때만 그리는 자리).
        text = re.sub(
            r"\{\{#\s*([\w.]+)\s*\}\}(.*?)\{\{/\s*\1\s*\}\}",
            lambda m: m.group(2) if str(ctx.get(m.group(1), "")).strip() else "",
            text,
            flags=re.S,
        )
        return re.sub(r"\{\{\s*([\w.]+)\s*\}\}", lambda m: str(ctx.get(m.group(1), "")), text)


class Site:
    def __init__(self, root: Path = ROOT):
        self.root = root
        self.stylesheet = "/style.css?v=%s" % style_version(root)
        self.renderer = Renderer(root)
        self.refs = read_json(root / "data" / "references.json")["references"]
        self.posts = sorted(
            (read_json(p) for p in sorted((root / "content" / "posts").glob("*.json"))),
            key=lambda post: post["id"],
        )
        self.index = read_json(root / "content" / "index.json")
        self.poems = read_json(root / "content" / "poems.json")
        self.blocks = read_json(root / "content" / "blocks.json")

    # ---------------------------------------------------------------- helpers
    def page_head(
        self, *, title, description, og_title, og_description, og_type, og_image, url, css,
        math=False, extra_css="",
    ):
        return {
            "page_title": title,
            "description": description,
            "og_type": og_type,
            "og_title": og_title,
            "og_description": og_description,
            "og_image": og_image,
            "url": url,
            "site": SITE,
            "css": css,
            "katex_css": KATEX_CSS + "\n" if math else "",
            "extra_css": extra_css,
        }

    @staticmethod
    def nav_links(*links) -> str:
        out = []
        for href, label, current, external in links:
            attr = ' class="is-current" aria-current="page"' if current else ""
            if external:
                attr += ' target="_blank" rel="noopener"'
            out.append('      <a href="%s"%s>%s</a>' % (esc(href), attr, label))
        return "\n".join(out) + "\n"

    def reference_html(self, ref_id: str) -> str:
        ref = self.refs[ref_id]
        text = esc_text(ref["text"])
        for i, url in enumerate(ref.get("links") or []):
            anchor = '<a href="%s" target="_blank" rel="noopener">%s</a>' % (esc(url), esc(url))
            text = text.replace("{%d}" % i, anchor)
        return text

    def references_block(self, post: dict) -> list[str]:
        refs = post["references"]
        if not refs or not refs["ids"]:
            return []
        lines = [
            '        <details class="refs-toggle" id="references">',
            "          <summary>%s</summary>" % esc(refs["summary"]),
            '          <ul class="refs">',
        ]
        lines += [
            '          <li id="ref-%s">%s</li>' % (esc(rid), self.reference_html(rid))
            for rid in refs["ids"]
        ]
        lines.append("          </ul>")
        if refs.get("note"):
            lines.append('          <p class="refs-note">%s</p>' % esc(refs["note"]))
        lines.append("        </details>")
        return lines

    def body_lines(self, post: dict) -> list[str]:
        lines: list[str] = []
        for block in post["content"]:
            kind = block["type"]
            if kind == "heading":
                level = block.get("level") or "h2"
                klass = ' class="%s"' % esc(block["class"]) if block.get("class") else ""
                lines.append("        <%s%s>%s</%s>" % (level, klass, esc(block["text"]), level))
            elif kind == "paragraph":
                lines.append("        <p>%s</p>" % block["html"])
            elif kind == "figure":
                img = '<img src="%s" alt="%s" loading="%s">' % (
                    asset_path(block["src"]),
                    block["alt"],
                    block.get("loading") or "lazy",
                )
                if block.get("caption"):
                    lines += [
                        "        <figure>",
                        "          " + img,
                        "          <figcaption>%s</figcaption>" % block["caption"],
                        "        </figure>",
                    ]
                else:
                    lines.append("        <figure>" + img + "</figure>")
            else:
                raise SystemExit("unknown block type %r in %s" % (kind, post["slug"]))
        lines += self.references_block(post)
        return lines

    def post_nav(self, post: dict) -> str:
        by_id = {p["id"]: p for p in self.posts}
        by_slug = {p["slug"]: p for p in self.posts}
        out = []
        # explicit links win; otherwise step to the neighbouring episode
        links = post.get("nav") or {}
        prev = by_slug.get(links["prev"]) if links.get("prev") else (
            None if "prev" in links else by_id.get(post["id"] - 1)
        )
        nxt = by_slug.get(links["next"]) if links.get("next") else (
            None if "next" in links else by_id.get(post["id"] + 1)
        )
        if prev:
            out.append(
                '        <a class="prev" href="%s">← %s · %s</a>'
                % (post_url(prev["slug"]), episode_label(prev), esc(prev["nav_title"]))
            )
        if nxt:
            out.append(
                '        <a class="next" href="%s">%s · %s →</a>'
                % (post_url(nxt["slug"]), episode_label(nxt), esc(nxt["nav_title"]))
            )
        return "\n".join(out) + "\n"

    # ------------------------------------------------------------------ pages
    def post_page(self, post: dict) -> str:
        title = esc(post["title"]) + " — " + SITE
        description = "%s %s" % (title, episode_label(post))
        naver = (
            '<span>·</span><a href="%s" target="_blank" rel="noopener">네이버 블로그 원문 보기 ↗</a>'
            % esc(post["naver_url"])
            if post.get("naver_url")
            else ""
        )
        ctx = self.page_head(
            title=title,
            description=description,
            og_title=title,
            og_description=description,
            og_type="article",
            og_image=("%s/%s" % (BASE_URL, post["og_image"])) if post.get("og_image") else "",
            url="%s%s" % (BASE_URL, post_url(post["slug"])),
            css=self.stylesheet,
            math=post.get("math", False),
        )
        ctx.update(
            {
                "brand_href": "/",
                "nav_links": self.nav_links(
                    ("/blocks/", "질문 블록", False, False),
                    ("/poems/", "시 서랍", False, False),
                    ("https://blog.naver.com/bibi0108", "네이버 블로그 ↗", False, True),
                ),
                "footer_extra": "",
                "ep_label": "%s · %s" % (episode_label(post), post.get("series", SERIES)),
                "date_label": date_label(post["date"]),
                "title": esc(post["title"]),
                "question": esc(post.get("question") or ""),
                # 번외 글은 연구 질문이 없어 Q. 블록을 달지 않는다.
                "question_block": (
                    '        <p class="post-question"><span class="q-label">Q.</span> %s</p>'
                    % esc(post["question"])
                    if post.get("question")
                    else ""
                ),
                "naver_meta": naver,
                "content": "\n".join(self.body_lines(post)) + "\n",
                "nav": self.post_nav(post),
                "scripts": KATEX_SCRIPTS if post.get("math", False) else "",
            }
        )
        return self.renderer.render("post.html", ctx)

    def card_html(self, post: dict) -> str:
        home = post["home"]
        style = home.get("style")
        extra = bool(post.get("extra"))
        # 삽화 없이 올린 글은 썸네일 칸을 비우고 글자만으로 카드를 만든다.
        image = home.get("image") or ""
        tags = post.get("tags") or []
        pills = "".join(
            '<span class="card-tag %s">%s</span>' % (TAG_CLASS[tag], esc(tag)) for tag in tags
        )
        # 번외 글은 아래에 붙는 카드 한 줄을 따로 적어 둔다. 비어 있으면 그 줄
        # 자체를 만들지 않아 제목만 깔끔하게 남는다.
        question = (post.get("card_question") or post.get("question") or "").strip()
        card = {
            "href": post_url(post["slug"]),
            "slug": post["slug"],
            "image": image,
            "alt": home["alt"],
            "thumb_fit": thumb_fit(image) if image else "",
            "thumb": "1" if image else "",
            "style": ' style="%s"' % esc(style) if style else "",
            "card_class": (" card-extra" if extra else "") + ("" if image else " no-thumb"),
            "badge": (
                '\n              <span class="badge-extra">%s</span>' % EXTRA_BADGE if extra else ""
            ),
            "q_mark": "" if extra else '<span class="q-mark">Q.</span> ',
            # 번외 글은 아래에 붙는 카드 한 줄을 따로 적어 둔다. 비어 있으면 템플릿의
            # {{#question_block}} 구역이 통째로 사라져 제목만 깔끔하게 남는다.
            "question_block": esc(question) if question else "",
            "episode": episode_label(post),
            "date_label": date_label(post["date"]),
            "title": esc_text(post["title"]),
            "data_tags": esc(" ".join(tags)),
            "tag_pills": ('\n                <span class="card-tags">%s</span>' % pills) if pills else "",
        }
        return self.renderer.render("partials/card.html", card).rstrip("\n")

    def tag_filters(self, posts: list[dict]) -> str:
        counts = {tag: 0 for tag, _ in POST_TAGS}
        for post in posts:
            for tag in post.get("tags") or []:
                counts[tag] = counts.get(tag, 0) + 1
        out = []
        shown = [("all", "")] + [(tag, cls) for tag, cls in POST_TAGS if counts[tag]]
        for tag, cls in shown:
            ctx = {
                "class": (" " + cls) if cls else "",
                "filter": esc(tag),
                "pressed": "true" if tag == "all" else "false",
                "dot": "" if tag == "all" else '<span class="dot" aria-hidden="true"></span>',
                "label": "전체" if tag == "all" else esc(tag),
                "count": len(posts) if tag == "all" else counts[tag],
            }
            out.append(self.renderer.render("partials/filter_button.html", ctx).rstrip("\n"))
        return "\n".join(out) + "\n"

    def index_page(self) -> str:
        data = self.index
        home_posts = sorted(
            (p for p in self.posts if p.get("home")),
            key=lambda post: (post["home"].get("order", 10 ** 6), post["date"]),
        )
        ctx = self.page_head(
            title="%s — %s의 %s" % (SITE, AUTHOR, SERIES),
            description=esc(data["description"]),
            og_title="%s — %s의 %s" % (SITE, AUTHOR, SERIES),
            og_description=esc(data["og_description"]),
            og_type="website",
            og_image="%s/%s" % (BASE_URL, data["og_image"]),
            url="%s/" % BASE_URL,
            css=self.stylesheet,
        )
        strip = "\n".join("        <p>%s</p>" % para for para in data["strip_paragraphs"])
        ctx.update(
            {
                "brand_href": "/",
                "nav_links": self.nav_links(
                    ("/", "본편", True, False),
                    ("/poems/", "시 서랍", False, False),
                    ("/blocks/", "질문 블록", False, False),
                    ("https://blog.naver.com/bibi0108", "네이버 블로그 ↗", False, True),
                ),
                "footer_extra": "",
                "eyebrow": esc(data["eyebrow"]),
                "heading": esc(data["heading"]),
                "subtitle": esc(data["subtitle"]),
                "post_count": len(home_posts),
                "tag_filters": self.tag_filters(home_posts),
                "cards": "\n\n".join(self.card_html(p) for p in home_posts),
                "strip_label": esc(data["strip_label"]),
                "strip": strip,
            }
        )
        return self.renderer.render("index.html", ctx)

    def block_counts(self) -> dict[str, int]:
        """Count the blocks per filter so no number is kept by hand."""
        counts = {f["filter"]: 0 for f in self.blocks["filters"]}
        for item in self.blocks["items"]:
            counts[item["category"]] = counts.get(item["category"], 0) + 1
        counts["all"] = len(self.blocks["items"])
        return counts

    @staticmethod
    def fill_total(text: str, total: int) -> str:
        """Replace the ``{total}`` placeholder with the current block count."""
        return text.replace("{total}", str(total))

    def block_source(self, item: dict) -> tuple[str, str, str]:
        """Where a block's manual button goes: the source, or the post's reference list.

        ``ref_id`` points into ``data/references.json``. The first link is the
        original paper or code; a source without a link (a book, a Korean
        journal entry recorded without a URL) falls back to the exact entry in
        the post's ``#references`` list. ``ref_url`` is an explicit override for
        a block whose post keeps no reference list at all.
        """
        href = block_href(item.get("ref_url") or "")
        title = item.get("ref_title") or ""
        year = item.get("ref_year") or ""
        rid = item.get("ref_id")
        if rid:
            ref = self.refs[rid]
            title = re.sub(r"\s*\{\d+\}", "", ref.get("text", "")).strip().rstrip(",").strip()
            year = ref.get("year") or year
            links = ref.get("links") or ([ref["url"]] if ref.get("url") else [])
            if links:
                href = links[0]
            elif not href:
                href = "%s#ref-%s" % (block_href(item["href"]), rid)
        if not href:
            href = block_href(item["href"]) + "#references"
        if not title:
            title = "이 글로" if item.get("ref_url") else "이 글의 참고한 자료"
        return href, title, str(year) if year else ""

    def filter_buttons(self, counts: dict[str, int]) -> str:
        out = []
        for f in self.blocks["filters"]:
            ctx = {
                "class": " " + f["class"] if f.get("class") else "",
                "filter": f["filter"],
                "pressed": "true" if f["filter"] == "all" else "false",
                "dot": "" if f["filter"] == "all" else '<span class="dot" aria-hidden="true"></span>',
                "label": esc(f["label"]),
                "count": counts[f["filter"]],
            }
            out.append(self.renderer.render("partials/filter_button.html", ctx).rstrip("\n"))
        return "\n".join(out) + "\n"

    def block_cards(self) -> str:
        labels = {f["filter"]: f["label"] for f in self.blocks["filters"]}
        out = []
        for item in self.blocks["items"]:
            ref_href, ref_title, ref_year = self.block_source(item)
            ctx = {
                "weight": item["weight"],
                "category": item["category"],
                "category_label": labels[item["category"]],
                "href": esc(block_href(item["href"])),
                "episode": esc(item["episode"]),
                "state": esc(item["state"]),
                "title": item["title_html"],
                "body": item["body_html"],
                "ref_href": esc(ref_href),
                "ref_title": esc(ref_title),
                "ref_year": '<span class="manual-year">%s</span>' % esc(ref_year) if ref_year else "",
            }
            out.append(self.renderer.render("partials/block_card.html", ctx).rstrip("\n"))
        return "\n\n".join(out)

    def blocks_page(self) -> str:
        data = self.blocks
        total = len(data["items"])
        counts = self.block_counts()
        ctx = self.page_head(
            title="질문 블록 — " + SITE,
            description=esc(self.fill_total(data["description"], total)),
            og_title="질문 블록 — " + SITE,
            og_description=esc(self.fill_total(data["og_description"], total)),
            og_type="website",
            og_image="%s/%s" % (BASE_URL, data["og_image"]),
            url="%s/blocks/" % BASE_URL,
            css=self.stylesheet,
        )
        ctx.update(
            {
                "brand_href": "/",
                "nav_links": self.nav_links(
                    ("/", "본편", False, False),
                    ("/poems/", "시 서랍", False, False),
                    ("/blocks/", "질문 블록", True, False),
                    ("https://blog.naver.com/bibi0108", "네이버 블로그 ↗", False, True),
                ),
                "footer_extra": "    <span>© 2026 김은모 (bibi0108)</span>\n",
                "eyebrow": esc(data["eyebrow"]),
                "heading": esc(data["heading"]),
                "subtitle": esc(self.fill_total(data["subtitle"], total)),
                "hero_note": esc(data["hero_note"]),
                "filters": self.filter_buttons(counts),
                "total": total,
                "blocks": self.block_cards(),
                "note": esc(data["note"]),
            }
        )
        return self.renderer.render("blocks.html", ctx)

    # ----------------------------------------------------------------- poems
    @staticmethod
    def note_style(item: dict) -> str:
        """A title's own place in the drawer: grid slot, nudge, tilt, drift and delay."""
        parts = [
            "--tilt:%sdeg" % item.get("tilt", 0),
            "--shift:%dpx" % item.get("shift", 0),
            "--x:%dpx" % item.get("x", 0),
            "--drift:%ss" % item.get("drift", 8),
            "--fx:%spx" % item.get("float_x", 15),
            "--fy:%spx" % item.get("float_y", -17),
            "--spin:%sdeg" % item.get("spin", 1.4),
            "--delay:%ss" % item.get("delay", 0),
        ]
        if item.get("col") is not None:
            parts.append("--col:%d" % item["col"])
            parts.append("--span:%d" % item.get("span", 4))
        elif item.get("span") is not None:
            parts.append("--span:%d" % item["span"])
        if item.get("row") is not None:
            parts.append("--row:%d" % item["row"])
        if item.get("justify"):
            parts.append("--justify:%s" % item["justify"])
        if item.get("size") is not None:
            parts.append("--size:%srem" % item["size"])
        return ' style="%s"' % "; ".join(parts)

    def note_html(self, poem: dict) -> str:
        ctx = {
            "style": self.note_style(poem),
            "slug": esc(poem["slug"]),
            "title": esc_text(poem["title"]),
        }
        return self.renderer.render("partials/poem_note.html", ctx).rstrip("\n")

    def poem_sheet_html(self, poem: dict) -> str:
        """One unfolded poem: its title and its lines as they were."""
        stanzas = []
        number = 0
        for stanza in poem["stanzas"]:
            lines = []
            for line in stanza:
                lines.append(
                    '            <span class="poem-line" style="--i:%d">%s</span>' % (number, esc_text(line))
                )
                number += 1
            stanzas.append('          <p class="stanza">\n%s\n          </p>' % "\n".join(lines))
        ctx = {
            "slug": esc(poem["slug"]),
            "title_attr": esc(poem["title"]),
            "title": esc_text(poem["title"]),
            "align": " is-right" if poem.get("align") == "right" else "",
            "body": "\n".join(stanzas),
        }
        return self.renderer.render("partials/poem_sheet.html", ctx).rstrip("\n")

    def poems_page(self) -> str:
        data = self.poems
        notes = [self.note_html(poem) for poem in data["poems"]]
        ctx = self.page_head(
            title="%s — %s" % (data["heading"], SITE),
            description=esc(data["description"]),
            og_title="%s — %s" % (data["heading"], SITE),
            og_description=esc(data["og_description"]),
            og_type="website",
            og_image="%s/%s" % (BASE_URL, data["og_image"]),
            url="%s/poems/" % BASE_URL,
            css=self.stylesheet,
            extra_css=POEM_FONTS,
        )
        ctx.update(
            {
                "brand_href": "/",
                "nav_links": self.nav_links(
                    ("/", "본편", False, False),
                    ("/poems/", "시 서랍", True, False),
                    ("/blocks/", "질문 블록", False, False),
                    ("https://blog.naver.com/bibi0108", "네이버 블로그 ↗", False, True),
                ),
                "footer_extra": "",
                "eyebrow": esc(data["eyebrow"]),
                "heading": esc(data["heading"]),
                "notes": "\n".join(notes),
                "sheets": "\n".join(self.poem_sheet_html(poem) for poem in data["poems"]),
            }
        )
        return self.renderer.render("poems.html", ctx)

    # ---------------------------------------------------------------- sitemap
    @staticmethod
    def post_lastmod(post: dict) -> str:
        return post.get("lastmod") or post["date"]

    def blocks_lastmod(self, latest: str) -> str:
        """When the question-block page last changed.

        ``content/blocks.json`` may carry its own ``lastmod`` (or ``date``);
        without one, the page is dated by the newest post its blocks link to,
        since that is what changes when a post is added.
        """
        explicit = self.blocks.get("lastmod") or self.blocks.get("date")
        if explicit:
            return explicit
        by_slug = {post["slug"]: post for post in self.posts}
        linked = [
            by_slug[slug]
            for slug in (post_slug(item["href"]) for item in self.blocks["items"])
            if slug in by_slug
        ]
        if not linked:
            return latest
        return max(self.post_lastmod(post) for post in linked)

    def sitemap(self) -> str:
        latest = max(self.post_lastmod(post) for post in self.posts) if self.posts else ""
        entries = [
            (BASE_URL + "/", latest),
            (BASE_URL + "/poems/", self.poems.get("lastmod") or latest),
            (BASE_URL + "/blocks/", self.blocks_lastmod(latest)),
        ] + [
            ("%s%s" % (BASE_URL, post_url(post["slug"])), self.post_lastmod(post))
            for post in self.posts
        ]
        lines = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
        ]
        lines += [
            "  <url><loc>%s</loc><lastmod>%s</lastmod></url>" % (esc(loc), esc(lastmod))
            for loc, lastmod in entries
        ]
        lines.append("</urlset>")
        return "\n".join(lines) + "\n"

    # ------------------------------------------------------------------ build
    @staticmethod
    def redirect(to_path: str, title: str) -> str:
        """A light page on an old ``.html`` address that sends the reader on.

        The meta refresh covers browsers with JavaScript off, the script
        replaces rather than adds a history entry, and the canonical link and
        ``noindex`` keep search engines on the clean address.
        """
        return "\n".join(
            [
                "<!DOCTYPE html>",
                '<html lang="ko">',
                "<head>",
                '<meta charset="utf-8">',
                '<meta name="viewport" content="width=device-width, initial-scale=1">',
                "<title>%s</title>" % esc(title),
                '<link rel="canonical" href="%s">' % esc(BASE_URL + to_path),
                '<meta name="robots" content="noindex">',
                '<meta http-equiv="refresh" content="0; url=%s">' % esc(to_path),
                "<script>location.replace(%s);</script>" % json.dumps(to_path),
                "</head>",
                "<body>",
                '<p><a href="%s">%s</a></p>' % (esc(to_path), esc(title)),
                "</body>",
                "</html>",
            ]
        ) + "\n"

    def outputs(self) -> dict[str, str]:
        files = {
            "index.html": self.index_page(),
            "poems/index.html": self.poems_page(),
            "blocks/index.html": self.blocks_page(),
            # Old addresses, kept as redirects so shared links do not rot.
            "poems.html": self.redirect("/poems/", "시 서랍 — %s" % SITE),
            "blocks.html": self.redirect("/blocks/", "질문 블록 — %s" % SITE),
        }
        for post in self.posts:
            files["posts/%s/index.html" % post["slug"]] = self.post_page(post)
            files["posts/%s.html" % post["slug"]] = self.redirect(
                post_url(post["slug"]), "%s — %s" % (post["title"], SITE)
            )
        files["sitemap.xml"] = self.sitemap()
        return files

    def validate(self) -> list[str]:
        problems = []
        ids = [p["id"] for p in self.posts]
        if ids != sorted(set(ids)):
            problems.append("post ids are not unique/contiguous: %s" % ids)
        slugs = [p["slug"] for p in self.posts]
        if len(set(slugs)) != len(slugs):
            problems.append("duplicate post slugs")
        known = set(self.refs)
        for post in self.posts:
            for rid in (post.get("references") or {}).get("ids", []):
                if rid not in known:
                    problems.append("%s cites unknown reference id %r" % (post["slug"], rid))
            for block in post["content"]:
                if block["type"] == "figure":
                    path = self.root / asset_file(block["src"])
                    if not path.exists():
                        problems.append("%s: missing image %s" % (post["slug"], block["src"]))
            if post.get("home") and post["home"].get("image"):
                path = self.root / post["home"]["image"]
                if not path.exists():
                    problems.append("%s: missing home image %s" % (post["slug"], post["home"]["image"]))
        orders = [(p["home"].get("order"), p["slug"]) for p in self.posts if p.get("home")]
        if len({order for order, _ in orders}) != len(orders):
            problems.append("two posts share the same home.order: %s" % sorted(orders))
        home_posts = sorted(
            (p for p in self.posts if p.get("home")),
            key=lambda post: (post["home"].get("order", 10 ** 6), post["date"]),
        )
        home_ids = [post["id"] for post in home_posts]
        if home_ids != list(range(len(home_ids), 0, -1)):
            problems.append("home.order is not newest-first (11 -> 1): %s" % home_ids)
        known_tags = [tag for tag, _ in POST_TAGS]
        for post in self.posts:
            tags = post.get("tags")
            if not isinstance(tags, list) or not tags:
                problems.append("%s: missing tags" % post["slug"])
                continue
            if len(set(tags)) != len(tags):
                problems.append("%s: duplicate tags %s" % (post["slug"], tags))
            for tag in tags:
                if tag not in known_tags:
                    problems.append("%s: unknown tag %r" % (post["slug"], tag))
        by_href = {"posts/%s.html" % post["slug"]: post for post in self.posts}
        by_slug = {post["slug"]: post for post in self.posts}
        filters = {f["filter"] for f in self.blocks["filters"]}
        for item in self.blocks["items"]:
            title = item.get("title_html", "?")
            if item["category"] not in filters or item["category"] == "all":
                problems.append("block %r has unknown category %r" % (title, item["category"]))
            post = by_slug.get(post_slug(item["href"])) or by_href.get(item["href"])
            if post is None:
                problems.append("block %r links to unknown post %r" % (title, item["href"]))
            rid = item.get("ref_id")
            if rid:
                if rid not in known:
                    problems.append("block %r cites unknown reference id %r" % (title, rid))
                elif post and rid not in (post.get("references") or {}).get("ids", []):
                    problems.append(
                        "block %r cites %r, which %s does not list" % (title, rid, post["slug"])
                    )
        problems += self.poem_problems()
        return problems

    def poem_problems(self) -> list[str]:
        """Every poem needs a title, at least one stanza and a valid spot in the drawer."""
        problems = []
        poems = self.poems.get("poems") or []
        if not poems:
            problems.append("poems.json holds no poems")
        slugs = [poem.get("slug") for poem in poems]
        if len(set(slugs)) != len(slugs):
            problems.append("duplicate poem slugs: %s" % slugs)
        for poem in poems:
            name = poem.get("slug") or poem.get("title") or "?"
            if not poem.get("title"):
                problems.append("poem %r: missing title" % name)
            if poem.get("align") not in ("left", "right"):
                problems.append("poem %r: align must be left or right" % name)
            stanzas = poem.get("stanzas") or []
            if not stanzas:
                problems.append("poem %r: no stanzas" % name)
            lines = [line for stanza in stanzas for line in stanza]
            if not lines or any(not line.strip() for line in lines):
                problems.append("poem %r: empty or blank line" % name)
            if poem.get("excerpt") and lines and poem["excerpt"] not in lines:
                problems.append(
                    "poem %r: the quoted line %r is not one of its lines"
                    % (name, poem["excerpt"])
                )
            justify = poem.get("justify")
            if justify is not None and justify not in ("start", "center", "end"):
                problems.append("poem %r: justify must be start, center or end" % name)
            for key in (
                "col", "span", "row", "x", "size", "tilt", "shift", "drift", "delay",
                "float_x", "float_y", "spin",
            ):
                if key in poem and (isinstance(poem[key], bool) or not isinstance(poem[key], (int, float))):
                    problems.append("poem %r: %s must be a number" % (name, key))
            col = poem.get("col")
            span = poem.get("span", 4)
            if col is not None and not (1 <= col <= 12 and 1 <= span and col + span - 1 <= 12):
                problems.append(
                    "poem %r: grid slot col=%s span=%s falls outside the 12 columns"
                    % (name, col, span)
                )
        image = self.poems.get("og_image")
        if image and not (self.root / image).exists():
            problems.append("poems.json: missing og_image %s" % image)
        return problems


def write_all(files: dict[str, str], out: Path) -> None:
    for name, content in files.items():
        target = out / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", help="write the generated site here instead of the repository root")
    parser.add_argument("--check", action="store_true", help="verify the committed HTML matches the sources")
    args = parser.parse_args(argv)

    site = Site()
    problems = site.validate()
    if problems:
        print("data problems:")
        for problem in problems:
            print("  -", problem)
        return 2

    files = site.outputs()

    if args.check:
        bad = []
        with tempfile.TemporaryDirectory() as tmp:
            write_all(files, Path(tmp))
            for name, content in files.items():
                built = (Path(tmp) / name).read_text(encoding="utf-8")
                committed = (ROOT / name).read_text(encoding="utf-8") if (ROOT / name).exists() else None
                if committed != built:
                    bad.append(name)
        if bad:
            print("stale: these files are not what the sources produce:")
            for name in bad:
                print("  -", name)
            return 1
        print("ok: %d pages match the sources" % len(files))
        return 0

    out = Path(args.out) if args.out else ROOT
    write_all(files, out)
    print("wrote %d pages to %s" % (len(files), out))
    for name in files:
        print("  -", name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
