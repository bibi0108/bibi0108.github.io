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
    data/featured.json     the four posts on the cover, in popular-post order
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

SITE = "호기심꽂이"
SERIES = "호기심꽂이"
AUTHOR = "김은모"
BASE_URL = "https://bibi0108.github.io"
THEME_KEY = "curiosity-blog-theme"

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
# Badge printed on a card that belongs to the appendix series.
EXTRA_BADGE = "부록"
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
    """How a post is numbered as a book chapter: '12장', or '부록 1'."""
    label = post.get("label")
    if label:
        if label.startswith("번외"):
            return "부록" + label[2:]
        if label.endswith("화"):
            return label[:-1] + "장"
        return label
    return "%d장" % post["id"]


def is_extra(post: dict) -> bool:
    """True for a side-story post (label '번외 1', '번외 2')."""
    return str(post.get("label") or "").startswith("번외")


def chapter_number(post: dict) -> int | None:
    """The number printed on the chapter stamp ('014'), None for an appendix."""
    if is_extra(post):
        return None
    label = post.get("label") or ""
    match = re.match(r"\d+", label)
    return int(match.group(0)) if match else post["id"]


def chapter_code(post: dict) -> str:
    number = chapter_number(post)
    return "%03d" % number if number is not None else ""


def block_episode(label: str) -> str:
    """A question block's episode label in chapter form ('12화' -> '12장')."""
    label = (label or "").strip()
    if label.endswith("화"):
        return label[:-1] + "장"
    if label.startswith("번외"):
        return "부록" + label[2:]
    return label


def mok(text: str) -> str:
    """Text for the Mokingi display face, which lacks these glyphs.

    The handwriting face has no · — – → ← ✦ 《 》 … or 🧠; swap them for plain
    look-alikes so nothing renders as a tofu box.
    """
    return (
        (text or "")
        .replace("·", "-")
        .replace("—", "-")
        .replace("–", "-")
        .replace("→", ">")
        .replace("←", "<")
        .replace("✦", "*")
        .replace("《", "'")
        .replace("》", "'")
        .replace("…", "...")
    )


def date_dot(iso: str) -> str:
    """Chapter list meta: the date with a middle dot ('2026. 12. 24.')."""
    return date_label(iso)


def post_url(slug: str) -> str:
    """Where a post lives: the clean ``/posts/<slug>/``.

    Written from the site root, so it reads the same from any depth.
    """
    return "/posts/%s/" % slug


def sky_svg(seed: int = 20261229) -> str:
    """A quiet night sky for the dark theme: tiny stars plus a few pink sparks."""
    import random

    rng = random.Random(seed)
    parts = []
    for _ in range(120):
        x = round(rng.uniform(4, 1436), 1)
        y = round(rng.uniform(8, 892), 1)
        r = rng.choice([0.55, 0.65, 0.75, 0.85, 0.95, 1.1, 1.3])
        pink = rng.random() < 0.12
        fill = "#FF5CA8" if pink else "#F1EADB"
        op = round(rng.uniform(0.18, 0.7) * (0.7 if pink else 1), 2)
        parts.append('<circle cx="%.1f" cy="%.1f" r="%s" fill="%s" opacity="%s"/>' % (x, y, r, fill, op))
    for i in range(9):
        x = round(rng.uniform(40, 1400))
        y = round(rng.uniform(40, 860))
        s = round(rng.uniform(4.5, 7.2), 1)
        op = round(rng.uniform(0.5, 0.85), 2)
        parts.append(
            '<path d="M%d %.1f Q%d %d %d %d Q%d %d %d %.1f Q%d %d %d %d Q%d %d %d %.1f Z" fill="#FF5CA8" opacity="%s"/>'
            % (x, y - s, x, y, x + s, y, x, y, x, y + s, x, y, x - s, y, x, y, x, y - s, op)
        )
    svg = (
        '<div class="sky" aria-hidden="true"><svg xmlns="http://www.w3.org/2000/svg" '
        'viewBox="0 0 1440 900" preserveAspectRatio="xMidYMid slice">' + "".join(parts) + "</svg></div>\n"
    )
    return svg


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
        self.books = read_json(root / "content" / "books.json")
        self.sky = sky_svg()
        self.featured_path = root / "data" / "featured.json"
        self.featured_items, self.featured_posts = self.load_featured()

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
            attr = ' class="active" aria-current="page"' if current else ""
            if external:
                attr += ' target="_blank" rel="noopener"'
            out.append('      <a href="%s"%s>%s</a>' % (esc(href), attr, label))
        return "\n".join(out) + "\n"

    def main_nav(self, current: str) -> str:
        """The five top tabs: 글 · 부록 · 시 · 질문 · 책장."""
        # deploy.yml stages only posts/, poems/, blocks/ and assets/ from the root,
        # so the newer 부록 and 책장 pages live inside posts/ to be published.
        return self.nav_links(
            ("/posts/", "글", current in ("home", "contents"), False),
            ("/posts/extras/", "부록", current == "extras", False),
            ("/poems/", "시", current == "poems", False),
            ("/blocks/", "질문", current == "blocks", False),
            ("/posts/books/", "책장", current == "books", False),
        )

    @staticmethod
    def qbook_html(question: str) -> str:
        """The open-book Q. frame used on the home hero and at the top of a post."""
        if not (question or "").strip():
            return ""
        return (
            '      <div class="qbook">\n'
            '        <span class="qb-spine" aria-hidden="true"></span>\n'
            '        <span class="qb-ribbon" aria-hidden="true"></span>\n'
            '        <div class="qb-left">\n'
            '          <span class="q-mark mokingi" aria-hidden="true">Q.</span>\n'
            '        </div>\n'
            '        <div class="qb-right">\n'
            '          <p class="q-text">%s</p>\n'
            '        </div>\n'
            '      </div>\n' % esc(question)
        )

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
                '        <a class="next-link prev-link" href="%s"><span class="next-arrow" aria-hidden="true">←</span><span class="next-label">이전 장</span><span class="next-title">%s · %s</span></a>'
                % (post_url(prev["slug"]), esc(episode_label(prev)), esc(prev["nav_title"]))
            )
        if nxt:
            out.append(
                '        <a class="next-link go-next" href="%s"><span class="next-label">다음 장</span><span class="next-title">%s · %s</span><span class="next-arrow" aria-hidden="true">→</span></a>'
                % (post_url(nxt["slug"]), esc(episode_label(nxt)), esc(nxt["nav_title"]))
            )
        return "\n".join(out) + "\n"

    # ------------------------------------------------------------------ pages
    def post_page(self, post: dict) -> str:
        title = esc(post["title"]) + " — " + SITE
        chapter = episode_label(post)
        description = "%s %s" % (title, chapter)
        code = chapter_code(post)
        eyebrow = "ESSAY" if code else "APPENDIX"
        naver = (
            '        <a class="all-link naver-link" href="%s" target="_blank" rel="noopener">네이버 원문 ↗</a>\n'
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
                "nav_links": self.main_nav("extras" if is_extra(post) else "contents"),
                "sky": self.sky,
                "eyebrow_night": esc(eyebrow),
                "eyebrow_day": esc(eyebrow),
                "title_display": esc(mok(post["title"])),
                # 부록 글은 연구 질문이 없어 Q. 책 프레임을 달지 않는다.
                "qbook": self.qbook_html(post.get("question") or ""),
                "date_label": date_label(post["date"]),
                # 부록 글만 번호(부록 1)를 메타에 남긴다. 본편은 제목 위 ESSAY와
                # 앞뒤 장 이동이 이미 장 번호를 말해 준다.
                "chapter_label": esc(chapter) if is_extra(post) else "",
                "content": "\n".join(self.body_lines(post)) + "\n",
                "nav": self.post_nav(post),
                "index_href": "/posts/",
                "naver_link": naver,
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

    def side_poem_items(self) -> str:
        rows = []
        for i, poem in enumerate(self.poems["poems"], 1):
            rows.append(
                '            <li><span class="idx">%02d</span><a href="/poems/#%s">%s</a></li>'
                % (i, esc(poem["slug"]), esc_text(poem["title"]))
            )
        return "\n".join(rows)

    def side_question_items(self) -> str:
        """Three questions for the home sidebar, from the newest posts' blocks."""
        wanted = [
            "한국어는 왜 LLM에게 더 어려울까?",
            "성장통은 정말 키가 크는 통증일까?",
            "자연을 걸으면 머리가 회복될까?",
        ]
        items = self.blocks["items"]
        picked = []
        for title in wanted:
            for item in items:
                if item["title_html"].strip() == title:
                    picked.append(item)
                    break
        for item in items:
            if len(picked) >= 3:
                break
            if item not in picked:
                picked.append(item)
        rows = []
        for item in picked[:3]:
            rows.append(
                '            <li><span class="q-sm">Q.</span><a href="%s">%s</a></li>'
                % (esc(block_href(item["href"])), esc_text(item["title_html"]))
            )
        return "\n".join(rows)

    def load_featured(self) -> tuple[list[dict], list[dict]]:
        """The four posts on the cover, in the order data/featured.json lists.

        That file holds only the order and where it came from (Naver's public
        popular-post list); a post's title, artwork and colours stay with the
        post. Without the file, the newest posts by home.order stand in.
        """
        by_slug = {post["slug"]: post for post in self.posts}
        items: list[dict] = []
        if self.featured_path.exists():
            items = read_json(self.featured_path).get("items") or []
        if not items:
            home_posts = sorted(
                (p for p in self.posts if p.get("home")),
                key=lambda post: (post["home"].get("order", 10 ** 6), post["date"]),
            )
            items = [{"rank": i, "slug": p["slug"]} for i, p in enumerate(home_posts[:4], 1)]
        posts = [by_slug[item["slug"]] for item in items if item.get("slug") in by_slug]
        return items, posts

    @staticmethod
    def cover_label(post: dict) -> str:
        """'CH. 12' for a chapter, 'EX. 01' for an appendix."""
        number = chapter_number(post)
        if number is not None:
            return "CH. %02d" % number
        match = re.search(r"\d+", post.get("label") or "")
        return "EX. %02d" % int(match.group(0)) if match else (post.get("label") or "EX.")

    @staticmethod
    def cover_of(post: dict) -> dict:
        """How a post's picture sits in the rolled left side of its cover card.

        A post may set home.cover {image, bg, fit, pos}. Without it the home
        image is shown whole when square and cropped when wide or tall.
        """
        home = post.get("home") or {}
        cover = home.get("cover") or {}
        image = cover.get("image") or home.get("image") or post.get("og_image") or ""
        if not image:
            return {"image": "", "bg": "#F1EADB", "fit": "cover", "pos": "50% 50%"}
        fit = cover.get("fit") or ("cover" if thumb_fit(image) else "contain")
        return {
            "image": image if image.startswith(("/", "http")) else "/" + image,
            "bg": cover.get("bg") or "#FFFFFF",
            "fit": fit,
            "pos": cover.get("pos") or "50% 50%",
        }

    def cover_cards(self) -> str:
        cards = []
        for rank, post in enumerate(self.featured_posts[:4], 1):
            cover = self.cover_of(post)
            title = post.get("nav_title") or post["title"]
            ctx = {
                "href": post_url(post["slug"]),
                "rank": rank,
                "label": esc(title),
                "no": esc(self.cover_label(post)),
                "title": esc(mok(title)),
                "image": esc(cover["image"]),
                "bg": esc(cover["bg"]),
                "fit": esc(cover["fit"]),
                "pos": esc(cover["pos"]),
            }
            cards.append(self.renderer.render("partials/cover_card.html", ctx).rstrip("\n"))
        return "\n".join(cards)

    def latest_post(self) -> dict:
        """The most recently dated post, for the row under the cover."""
        return max(self.posts, key=lambda post: (post["date"], post["id"]))

    def index_page(self) -> str:
        data = self.index
        latest = self.latest_post()
        ctx = self.page_head(
            title=SITE,
            description=esc(data["description"]),
            og_title=SITE,
            og_description=esc(data["og_description"]),
            og_type="website",
            og_image="%s/%s" % (BASE_URL, data["og_image"]),
            url="%s/" % BASE_URL,
            css=self.stylesheet,
        )
        ctx.update(
            {
                "brand_href": "/",
                "nav_links": self.main_nav("home"),
                "sky": self.sky,
                "featured_cards": self.cover_cards(),
                "latest_href": post_url(latest["slug"]),
                "latest_title": esc(mok(latest.get("nav_title") or latest["title"])),
                "side_poems": self.side_poem_items(),
                "side_questions": self.side_question_items(),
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
                "episode": esc(block_episode(item["episode"])),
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
                "nav_links": self.main_nav("blocks"),
                "sky": self.sky,
                "heading": esc(data["heading"]),
                "filters": self.filter_buttons(counts),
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
            "title": esc_text(mok(poem["title"])),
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
            "title": esc_text(mok(poem["title"])),
            "align": {"right": " is-right", "center": " is-center"}.get(poem.get("align"), ""),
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
        )
        ctx.update(
            {
                "brand_href": "/",
                "nav_links": self.main_nav("poems"),
                "sky": self.sky,
                "heading": esc(data["heading"]),
                "notes": "\n".join(notes),
                "sheets": "\n".join(self.poem_sheet_html(poem) for poem in data["poems"]),
            }
        )
        return self.renderer.render("poems.html", ctx)

    # ------------------------------------------------------------ books/list
    def books_page(self) -> str:
        data = self.books
        sections = []
        for cat in data["categories"]:
            books = [b for b in data["books"] if b.get("cat") == cat]
            if not books:
                continue
            rows = []
            for book in books:
                rows.append(
                    '        <div class="book"><span class="bt"><span class="btitle">%s</span><span class="bauthor">%s</span></span></div>'
                    % (esc_text(book["title"]), esc_text(book["author"]))
                )
            sections.append(
                '      <section class="book-sec">\n'
                '        <h2 class="book-sec-head mokingi">%s</h2>\n'
                '        <div class="book-grid">\n%s\n        </div>\n'
                '      </section>' % (esc(mok(cat)), "\n".join(rows))
            )
        ctx = self.page_head(
            title="%s — %s" % (data["heading"], SITE),
            description=esc(data["description"]),
            og_title="%s — %s" % (data["heading"], SITE),
            og_description=esc(data["og_description"]),
            og_type="website",
            og_image="%s/%s" % (BASE_URL, data["og_image"]),
            url="%s/posts/books/" % BASE_URL,
            css=self.stylesheet,
        )
        ctx.update(
            {
                "brand_href": "/",
                "nav_links": self.main_nav("books"),
                "sky": self.sky,
                "heading": esc(data["heading"]),
                "sections": "\n".join(sections),
            }
        )
        return self.renderer.render("books.html", ctx)

    def _list_row(self, post: dict) -> str:
        return (
            '      <a class="row" href="%s"><span class="idx">%s</span><span class="rtitle mokingi">%s</span><span class="rmeta">%s</span></a>'
            % (
                post_url(post["slug"]),
                esc(episode_label(post)),
                esc(mok(post["title"])),
                date_label(post["date"]),
            )
        )

    def list_page(self, *, heading: str, posts: list[dict], current: str) -> str:
        ctx = self.page_head(
            title="%s — %s" % (heading, SITE),
            description="%s — %s" % (heading, SITE),
            og_title="%s — %s" % (heading, SITE),
            og_description="%s — %s" % (heading, SITE),
            og_type="website",
            og_image="%s/%s" % (BASE_URL, self.index["og_image"]),
            url="%s%s" % (BASE_URL, "/posts/" if current == "contents" else "/posts/extras/"),
            css=self.stylesheet,
        )
        ctx.update(
            {
                "brand_href": "/",
                "nav_links": self.main_nav(current),
                "sky": self.sky,
                "heading": esc(heading),
                "rows": "\n".join(self._list_row(post) for post in posts),
            }
        )
        return self.renderer.render("list.html", ctx)

    def contents_page(self) -> str:
        home_posts = sorted(
            (p for p in self.posts if p.get("home") and not is_extra(p)),
            key=lambda post: (post["home"].get("order", 10 ** 6), post["date"]),
        )
        return self.list_page(heading="목차", posts=home_posts, current="contents")

    def extras_page(self) -> str:
        extras = sorted((p for p in self.posts if is_extra(p)), key=lambda p: p["id"])
        return self.list_page(heading="부록", posts=extras, current="extras")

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
        extras = [post for post in self.posts if is_extra(post)]
        extras_latest = max((self.post_lastmod(p) for p in extras), default=latest)
        entries = [
            (BASE_URL + "/", latest),
            (BASE_URL + "/posts/", latest),
            (BASE_URL + "/posts/extras/", extras_latest),
            (BASE_URL + "/poems/", self.poems.get("lastmod") or latest),
            (BASE_URL + "/blocks/", self.blocks_lastmod(latest)),
            (BASE_URL + "/posts/books/", self.books.get("lastmod") or latest),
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
            "posts/index.html": self.contents_page(),
            "posts/extras/index.html": self.extras_page(),
            "poems/index.html": self.poems_page(),
            "blocks/index.html": self.blocks_page(),
            "posts/books/index.html": self.books_page(),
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
        if not self.featured_path.exists():
            problems.append("data/featured.json is missing")
        else:
            slugs = [item.get("slug") for item in self.featured_items]
            if len(slugs) != 4:
                problems.append("data/featured.json must list 4 posts (has %d)" % len(slugs))
            if len(set(slugs)) != len(slugs):
                problems.append("data/featured.json repeats a slug: %s" % slugs)
            for item in self.featured_items:
                slug = item.get("slug")
                post = by_slug.get(slug)
                if post is None:
                    problems.append("data/featured.json: unknown post slug %r" % slug)
                    continue
                cover = (post.get("home") or {}).get("cover") or {}
                cover_image = cover.get("image")
                if cover_image and not (self.root / cover_image).exists():
                    problems.append("%s: missing cover image %s" % (slug, cover_image))
                log = str(item.get("naver_log_no") or "")
                link = re.search(r"blog\.naver\.com/[^/]+/(\d+)", post.get("naver_url") or "")
                if log and link and log != link.group(1):
                    problems.append(
                        "data/featured.json: %s lists log %s but the post links %s"
                        % (slug, log, link.group(1))
                    )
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
            if poem.get("align") not in ("left", "right", "center"):
                problems.append("poem %r: align must be left, right or center" % name)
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
