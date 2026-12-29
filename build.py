#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
World Daily Brief (world.koreainsuranceinfo.com) static site builder.

- Uses only the Python 3.11+ standard library. (Runs as-is in the Cloudflare Pages build image)
- Input:  content/site.json, content/posts.json, content/pages.json, static/**
- Output: dist/**
- Run:    python3 build.py

To publish a new article, add a post object to the content/posts.json array and commit/push.
Cloudflare Pages runs this script and deploys dist/.
"""

from __future__ import annotations

import html
import json
import re
import shutil
import sys
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

import calculator_pages

ROOT = Path(__file__).resolve().parent
CONTENT_DIR = ROOT / "content"
STATIC_DIR = ROOT / "static"
OUT_DIR = ROOT / "dist"
KST = timezone(timedelta(hours=9))

MIN_BODY_WORDS = 1200  # minimum body word count (quality gate)

SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


# ---------------------------------------------------------------------------
# Utilities
# ---------------------------------------------------------------------------

def esc(s: str) -> str:
    return html.escape(str(s), quote=True)


def kst_now() -> datetime:
    return datetime.now(KST)


def date_ko(iso: str) -> str:
    """2026-12-25 -> December 25, 2026"""
    d = datetime.strptime(iso, "%Y-%m-%d")
    return f"{d.strftime('%B')} {d.day}, {d.year}"


def date_dot(iso: str) -> str:
    d = datetime.strptime(iso, "%Y-%m-%d")
    return f"{d.strftime('%b')} {d.day}, {d.year}"


WEEKDAY_EN = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def weekday_ko(dt: datetime) -> str:
    return WEEKDAY_EN[dt.weekday()]


def rfc822(iso: str) -> str:
    d = datetime.strptime(iso, "%Y-%m-%d").replace(tzinfo=KST)
    return d.strftime("%a, %d %b %Y 09:00:00 +0900")


# ---------------------------------------------------------------------------
# Mini markdown renderer
#   Supported: h2(##), h3(###), paragraphs, - / 1. lists, - [ ] checklists,
#         > quote, | table |, --- rule, **bold**, [link](url), `code`
# ---------------------------------------------------------------------------

def inline_md(text: str) -> str:
    """Inline HTML: escape, then apply bold, links and code only."""
    s = esc(text)
    # `code`
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    # [text](url)
    def link_repl(m: re.Match) -> str:
        label, url = m.group(1), m.group(2)
        if url.startswith("http://") or url.startswith("https://"):
            return (f'<a href="{url}" target="_blank" '
                    f'rel="noopener noreferrer">{label}</a>')
        return f'<a href="{url}">{label}</a>'

    s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link_repl, s)
    # **bold**
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    return s


def strip_inline(text: str) -> str:
    s = re.sub(r"\[([^\]]+)\]\([^)\s]+\)", r"\1", text)
    s = s.replace("**", "").replace("`", "")
    return s


TABLE_SEP_RE = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)+\|?\s*$")


def split_table_row(line: str) -> list[str]:
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|"):
        line = line[:-1]
    return [c.strip() for c in line.split("|")]


def render_markdown(md: str) -> tuple[str, list[dict], str]:
    """Render markdown to HTML. Returns (html, headings, plain_text)."""
    lines = md.replace("\r\n", "\n").split("\n")
    out: list[str] = []
    headings: list[dict] = []
    plain_parts: list[str] = []
    h2_count = 0
    i = 0
    n = len(lines)

    def para_buffer_flush(buf: list[str]) -> None:
        if not buf:
            return
        text = " ".join(x.strip() for x in buf).strip()
        if text:
            out.append(f"<p>{inline_md(text)}</p>")
            plain_parts.append(strip_inline(text))
        buf.clear()

    while i < n:
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        # horizontal rule
        if stripped in ("---", "***", "___"):
            out.append('<hr class="rule">')
            i += 1
            continue

        # headings
        if stripped.startswith("### "):
            text = stripped[4:].strip()
            out.append(f"<h3>{inline_md(text)}</h3>")
            plain_parts.append(strip_inline(text))
            i += 1
            continue
        if stripped.startswith("## "):
            text = stripped[3:].strip()
            h2_count += 1
            hid = f"sec-{h2_count}"
            headings.append({"id": hid, "text": strip_inline(text)})
            out.append(f'<h2 id="{hid}">{inline_md(text)}</h2>')
            plain_parts.append(strip_inline(text))
            i += 1
            continue

        # table
        if "|" in stripped and i + 1 < n and TABLE_SEP_RE.match(lines[i + 1]):
            header = split_table_row(stripped)
            i += 2
            rows: list[list[str]] = []
            while i < n and "|" in lines[i] and lines[i].strip():
                rows.append(split_table_row(lines[i]))
                i += 1
            thead = "".join(f"<th>{inline_md(c)}</th>" for c in header)
            body_rows = []
            for r in rows:
                cells = "".join(f"<td>{inline_md(c)}</td>" for c in r)
                plain_parts.append(strip_inline(" ".join(r)))
                body_rows.append(f"<tr>{cells}</tr>")
            plain_parts.append(strip_inline(" ".join(header)))
            out.append(
                '<div class="table-wrap"><table><thead><tr>'
                + thead
                + "</tr></thead><tbody>"
                + "".join(body_rows)
                + "</tbody></table></div>"
            )
            continue

        # checklist / lists
        if re.match(r"^-\s+\[[ xX]\]\s+", stripped):
            items = []
            while i < n and re.match(r"^-\s+\[[ xX]\]\s+", lines[i].strip()):
                t = re.sub(r"^-\s+\[[ xX]\]\s+", "", lines[i].strip())
                plain_parts.append(strip_inline(t))
                items.append(f'<li><span class="box" aria-hidden="true"></span>{inline_md(t)}</li>')
                i += 1
            out.append('<ul class="checklist">' + "".join(items) + "</ul>")
            continue

        if re.match(r"^-\s+", stripped):
            items = []
            while i < n and re.match(r"^-\s+", lines[i].strip()) and not re.match(
                r"^-\s+\[[ xX]\]\s+", lines[i].strip()
            ):
                t = re.sub(r"^-\s+", "", lines[i].strip())
                plain_parts.append(strip_inline(t))
                items.append(f"<li>{inline_md(t)}</li>")
                i += 1
            out.append("<ul>" + "".join(items) + "</ul>")
            continue

        if re.match(r"^\d+\.\s+", stripped):
            items = []
            while i < n and re.match(r"^\d+\.\s+", lines[i].strip()):
                t = re.sub(r"^\d+\.\s+", "", lines[i].strip())
                plain_parts.append(strip_inline(t))
                items.append(f"<li>{inline_md(t)}</li>")
                i += 1
            out.append('<ol class="numlist">' + "".join(items) + "</ol>")
            continue

        # blockquote
        if stripped.startswith("> "):
            buf = []
            while i < n and lines[i].strip().startswith("> "):
                t = lines[i].strip()[2:].strip()
                buf.append(inline_md(t))
                plain_parts.append(strip_inline(t))
                i += 1
            out.append("<blockquote><p>" + " ".join(buf) + "</p></blockquote>")
            continue

        # paragraph
        buf = [line]
        i += 1
        while i < n:
            nxt = lines[i]
            nt = nxt.strip()
            if (not nt or nt.startswith("#") or nt.startswith("> ")
                    or re.match(r"^-\s+", nt) or re.match(r"^\d+\.\s+", nt)
                    or nt in ("---", "***", "___")
                    or ("|" in nt and i + 1 < n and TABLE_SEP_RE.match(lines[i + 1]))):
                break
            buf.append(nxt)
            i += 1
        para_buffer_flush(buf)

    plain = unicodedata.normalize("NFC", "\n".join(plain_parts))
    return "\n".join(out), headings, plain


# ---- In-article ads (Google AdSense) ---------------------------------
# Ad unit: "subsites-in-article-auto" (In-article / fluid) shared by all 5 subdomains.
# The adsbygoogle.js loader is already in <head>; only <ins> + push() go into the body.
IN_ARTICLE_AD_SLOT = "6550255881"


def in_article_ad(client: str) -> str:
    """One responsive in-article ad slot (no second adsbygoogle.js <script async>)."""
    return (
        '\n<div class="ad-inarticle">\n'
        '  <ins class="adsbygoogle" style="display:block; text-align:center;"'
        ' data-ad-layout="in-article" data-ad-format="fluid"'
        f' data-ad-client="{esc(client)}" data-ad-slot="{IN_ARTICLE_AD_SLOT}"></ins>\n'
        '  <script>(adsbygoogle = window.adsbygoogle || []).push({});</script>\n'
        '</div>\n'
    )


def inject_in_article_ads(html_body: str, client: str) -> str:
    """Place in-article ads: (1) right after the intro (after the 2nd paragraph, or just
    before the first <h2> when the intro is a single paragraph), and (2) at the end of the
    body when the article is long enough (>= 2,000 plain chars). Max 2 per page."""
    if not client or not IN_ARTICLE_AD_SLOT:
        return html_body
    ad = in_article_ad(client)
    h2s = [m.start() for m in re.finditer(r"<h2[\s>]", html_body)]
    if not h2s:
        ps = [m.end() for m in re.finditer(r"</p>", html_body)]
        if len(ps) < 2:
            return html_body
        return html_body[: ps[1]] + ad + html_body[ps[1] :]
    intro_ps = [m.end() for m in re.finditer(r"</p>", html_body[: h2s[0]])]
    cut = intro_ps[1] if len(intro_ps) >= 2 else h2s[0]
    filled = html_body[:cut] + ad + html_body[cut:]
    plain_chars = len(re.sub(r"<[^>]+>", "", html_body).replace("\n", ""))
    if plain_chars >= 2000:
        filled = filled.rstrip() + "\n" + ad
    return filled


def body_char_count(plain: str) -> int:
    """Character count excluding line breaks."""
    return len(plain.replace("\n", ""))


def word_count(plain: str) -> int:
    """Word count for English copy."""
    return len(plain.split())


def reading_minutes(words: int) -> int:
    """English: word count ÷ 230 words per minute (rounded, minimum 1 minute) — computed per article."""
    return max(1, round(words / 230))


FAQ_SECTION_RE = re.compile(r"^##\s+.*(?:FAQ|frequently asked|questions people ask).*$", re.I)


def extract_faq(body: str) -> list[dict]:
    """Extract Q/A pairs from a FAQ section.

    - '### Question' + answer paragraph format
    - '**Question?** Answer' paragraph format
    """
    lines = body.replace("\r\n", "\n").split("\n")
    start = None
    for idx, line in enumerate(lines):
        if line.startswith("## ") and FAQ_SECTION_RE.match(line.strip()):
            start = idx + 1
            break
    if start is None:
        return []
    section: list[str] = []
    for line in lines[start:]:
        if line.startswith("## "):
            break
        section.append(line)
    text = "\n".join(section)
    faqs: list[dict] = []
    if re.search(r"^### ", text, re.M):
        blocks = re.split(r"^### ", text, flags=re.M)[1:]
        for block in blocks:
            q, _, rest = block.partition("\n")
            a = " ".join(x.strip() for x in rest.split("\n") if x.strip())
            q, a = strip_inline(q.strip()), strip_inline(a)
            if q and a:
                faqs.append({"q": q, "a": a})
        return faqs
    paras = [x.strip() for x in re.split(r"\n\s*\n", text) if x.strip()]
    for para in paras:
        m = re.match(r"^\*\*(.+?)\*\*\s*(.*)$", para, re.S)
        if not m:
            continue
        q = strip_inline(m.group(1).strip())
        a = strip_inline(" ".join(m.group(2).split()))
        if q and a:
            faqs.append({"q": q, "a": a})
    return faqs


def faq_jsonld(faqs: list[dict]) -> dict | None:
    if not faqs:
        return None
    return {
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": f["q"],
                "acceptedAnswer": {"@type": "Answer", "text": f["a"]},
            }
            for f in faqs
        ],
    }


def pick_related(post: dict, posts_sorted: list[dict], limit: int = 3) -> list[dict]:
    """Use the explicit cluster (related slugs) first, then same-category/shared-tag score."""
    by_slug = {q["slug"]: q for q in posts_sorted}
    picked: list[dict] = []
    for s in post.get("related", []) or []:
        q = by_slug.get(s)
        if q and q["slug"] != post["slug"] and q not in picked:
            picked.append(q)
    if len(picked) < limit:
        orig_tags = set(post.get("tags", []))
        scored = []
        for q in posts_sorted:
            if q["slug"] == post["slug"] or q in picked:
                continue
            score = (3 if q["category"] == post["category"] else 0)
            score += 2 * len(orig_tags & set(q.get("tags", [])))
            scored.append((score, q))
        scored.sort(key=lambda t: -t[0])
        for _, q in scored:
            if len(picked) >= limit:
                break
            picked.append(q)
    return picked[:limit]


# ---------------------------------------------------------------------------
# Template pieces
# ---------------------------------------------------------------------------

FOOTER_LINKS = [
    ("/calculators/", "Free Calculators"),
    ("/calculators/compound-interest/", "Compound Interest Calculator"),
    ("/about/", "About"),
    ("/privacy/", "Privacy Policy"),
    ("/contact/", "Contact"),
    ("/disclaimer/", "Disclaimer"),
    ("/feed.xml", "RSS"),
]


def logo_svg(cls: str = "logo-mark") -> str:
    return (
        f'<svg class="{cls}" viewBox="0 0 64 64" width="40" height="40" aria-hidden="true">'
        '<rect width="64" height="64" rx="14" fill="#163e66"/>'
        '<path d="M13 17h7l5.5 20 5.5-14 5.5 14 5.5-20h7l-8.5 30h-6l-4-10.5L26.5 47h-6z" fill="#f8f5ee"/>'
        '<circle cx="51" cy="14" r="4" fill="#c9962e"/>'
        "</svg>"
    )


def head_block(site: dict, *, title: str, description: str, canonical: str,
               og_type: str, og_image: str, jsonld: list | None = None,
               noindex: bool = False, ads: bool = True) -> str:
    base = site["base_url"].rstrip("/")
    img = og_image if og_image.startswith("http") else f"{base}{og_image}"
    ld = ""
    if jsonld:
        payload = jsonld[0] if len(jsonld) == 1 else {"@context": "https://schema.org", "@graph": jsonld}
        ld = (
            '<script type="application/ld+json">'
            + json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
            + "</script>\n"
        )
    robots = '<meta name="robots" content="noindex, follow">\n' if noindex else ""
    return (
        "<!DOCTYPE html>\n"
        f'<html lang="{esc(site["lang"])}">\n'
        "<head>\n"
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{esc(title)}</title>\n"
        f'<meta name="description" content="{esc(description)}">\n'
        f'<link rel="canonical" href="{esc(canonical)}">\n'
        + robots
        + '<meta property="og:type" content="' + esc(og_type) + '">\n'
        f'<meta property="og:site_name" content="{esc(site["name"])}">\n'
        f'<meta property="og:locale" content="{esc(site["locale"])}">\n'
        f'<meta property="og:title" content="{esc(title)}">\n'
        f'<meta property="og:description" content="{esc(description)}">\n'
        f'<meta property="og:url" content="{esc(canonical)}">\n'
        f'<meta property="og:image" content="{esc(img)}">\n'
        '<meta property="og:image:width" content="1200">\n'
        '<meta property="og:image:height" content="630">\n'
        '<meta name="twitter:card" content="summary_large_image">\n'
        f'<meta name="twitter:title" content="{esc(title)}">\n'
        f'<meta name="twitter:description" content="{esc(description)}">\n'
        f'<meta name="twitter:image" content="{esc(img)}">\n'
        '<meta name="theme-color" content="#163e66">\n'
        f'<meta name="google-adsense-account" content="{esc(site["adsense_client"])}">\n'
        + (f'<meta name="google-site-verification" content="{esc(site["google_site_verification"])}">\n' if site.get("google_site_verification") else "")
        + (f'<meta name="naver-site-verification" content="{esc(site["naver_site_verification"])}">\n' if site.get("naver_site_verification") else "")
        + '<link rel="icon" href="/favicon.svg" type="image/svg+xml">\n'
        '<link rel="icon" href="/assets/images/favicon-32.png" sizes="32x32" type="image/png">\n'
        '<link rel="apple-touch-icon" href="/assets/images/apple-touch-icon.png">\n'
        '<link rel="stylesheet" href="/assets/style.css">\n'
        f'<link rel="alternate" type="application/rss+xml" title="{esc(site["name"])} RSS" href="/feed.xml">\n'
        # Google AdSense — official-host-gated async loader (ads=False on 404/search/category/archive, and never on private hosts)
        + (
            # Host gate: only official *.koreainsuranceinfo.com hosts load adsbygoogle.js.
            # Private hosts (127.0.0.1, localhost, *.pages.dev previews) request nothing -> no invalid pageviews.
            '<script data-ads-guard="official-host-only">(function(){var h=location.hostname.toLowerCase();'
            'if(h==="koreainsuranceinfo.com"||/(^|\\.)koreainsuranceinfo\\.com$/.test(h)){'
            'var s=document.createElement("script");s.async=true;s.crossOrigin="anonymous";'
            f's.src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={esc(site["adsense_client"])}";'
            'document.head.appendChild(s);}})();</script>\n'
            if ads else ""
        )
        # Google Analytics 4 — gtag.js, once per page <head>
        + (
            f'<script async src="https://www.googletagmanager.com/gtag/js?id={esc(site["ga4_measurement_id"])}"></script>\n'
            f'<script>window.dataLayer = window.dataLayer || []; function gtag(){{dataLayer.push(arguments);}} gtag(\'js\', new Date()); gtag(\'config\', \'{esc(site["ga4_measurement_id"])}\');</script>\n'
            if site.get("ga4_measurement_id") else ""
        )
        + ld
        + "</head>\n"
    )


def header_block(site: dict, active: str) -> str:
    now = kst_now()
    today = f"{weekday_ko(now)}, {now.strftime('%B')} {now.day}, {now.year}"
    cats = site["categories"]

    def nav_link(href: str, label: str, key: str) -> str:
        cur = ' aria-current="page"' if key == active else ""
        return f'<a href="{href}"{cur}>{esc(label)}</a>'

    links = [nav_link("/", "Home", "home")]
    for c in cats:
        links.append(nav_link(f'/category/{c["slug"]}/', c["name"], c["slug"]))
    links.append(nav_link("/calculators/", "Calculators", "calculators"))
    links.append(nav_link("/search/", "Search", "search"))

    return (
        '<a class="skip-link" href="#main">Skip to content</a>\n'
        '<header class="site-header" id="site-header">\n'
        '  <div class="topbar">\n'
        f'    <div class="wrap topbar-inner"><span class="today">{esc(today)}</span>'
        f'<span class="topbar-tag">{esc(site["tagline"])}</span></div>\n'
        "  </div>\n"
        '  <div class="wrap header-inner">\n'
        f'    <a class="brand" href="/" aria-label="{esc(site["name"])} — home">{logo_svg()}'
        f'<span class="brand-text"><span class="brand-name">{esc(site["name"])}</span>'
        f'<span class="brand-sub">{esc(site["name_en"])}</span></span></a>\n'
        '    <button class="nav-toggle" type="button" aria-expanded="false" aria-controls="site-nav" aria-label="Open menu">'
        '<span></span><span></span><span></span></button>\n'
        f'    <nav class="nav" id="site-nav" aria-label="Main menu">{"".join(links)}</nav>\n'
        "  </div>\n"
        "</header>\n"
        '<div class="read-progress" id="read-progress" aria-hidden="true"></div>\n'
    )


def footer_block(site: dict) -> str:
    cats = site["categories"]
    cat_links = "".join(f'<li><a href="/category/{c["slug"]}/">{esc(c["name"])}</a></li>' for c in cats)
    policy_links = "".join(f'<li><a href="{href}">{esc(label)}</a></li>' for href, label in FOOTER_LINKS)
    return (
        '<footer class="site-footer">\n'
        '  <div class="wrap footer-grid">\n'
        '    <div class="footer-brand">\n'
        f'      <a class="brand brand-footer" href="/">{logo_svg()}<span class="brand-name">{esc(site["name"])}</span></a>\n'
        f'      <p>{esc(site["description"])}</p>\n'
        f'      <p class="footer-contact"><span>Contact</span> <a href="mailto:{esc(site["email"])}">{esc(site["email"])}</a></p>\n'
        "    </div>\n"
        '    <div class="footer-col">\n'
        "      <h2>Categories</h2>\n"
        f"      <ul>{cat_links}</ul>\n"
        "    </div>\n"
        '    <div class="footer-col">\n'
        "      <h2>Site</h2>\n"
        f"      <ul>{policy_links}</ul>\n"
        "    </div>\n"
        "  </div>\n"
        '  <div class="wrap footer-bottom">\n'
        f'    <p class="copy">© {kst_now().year} {esc(site["name"])} · world.koreainsuranceinfo.com</p>\n'
        '    <p class="disclaimer-mini">This site provides general information only and is not tax, legal, financial or medical advice. '
        'Rates and rules can change, so check the latest guidance from the official source.</p>\n'
        "  </div>\n"
        "</footer>\n"
        '<button class="to-top" id="to-top" type="button" aria-label="Back to top">↑</button>\n'
        '<script src="/assets/main.js" defer></script>\n'
    )


def page_shell(site: dict, *, head_html: str, active: str, main_html: str) -> str:
    return (
        head_html
        + '<body>\n'
        + header_block(site, active)
        + '<main id="main">\n'
        + main_html
        + "</main>\n"
        + footer_block(site)
        + "</body>\n</html>\n"
    )


def cat_by_slug(site: dict) -> dict:
    return {c["slug"]: c for c in site["categories"]}


def post_url(post: dict, site: dict) -> str:
    return f'{site["base_url"].rstrip("/")}/posts/{post["slug"]}/'


def post_card(post: dict, site: dict, *, size: str = "md", show_excerpt: bool = True) -> str:
    cats = cat_by_slug(site)
    c = cats[post["category"]]
    cover = post.get("cover")
    media = ""
    if cover:
        media = (
            f'<a class="card-media" href="/posts/{post["slug"]}/" tabindex="-1" aria-hidden="true">'
            f'<img src="/{esc(cover)}" alt="{esc(post.get("cover_alt", post["title"]))}" '
            f'width="1200" height="630" loading="lazy" decoding="async"></a>'
        )
    excerpt = f'<p class="card-excerpt">{esc(post["excerpt"])}</p>' if show_excerpt else ""
    return (
        f'<article class="card card-{size}">\n'
        f"  {media}\n"
        '  <div class="card-body">\n'
        f'    <a class="pill pill-{esc(c["slug"])}" href="/category/{c["slug"]}/">{esc(c["name"])}</a>\n'
        f'    <h3 class="card-title"><a href="/posts/{post["slug"]}/">{esc(post["title"])}</a></h3>\n'
        f"    {excerpt}\n"
        f'    <div class="meta"><time datetime="{esc(post["date"])}">{esc(date_dot(post["date"]))}</time>'
        f'<span class="dot">·</span><span>{post.get("reading_minutes", 1)} min read</span></div>\n'
        "  </div>\n"
        "</article>"
    )


# ---------------------------------------------------------------------------
# Page builds
# ---------------------------------------------------------------------------

def build() -> int:
    site = json.loads((CONTENT_DIR / "site.json").read_text("utf-8"))
    posts = json.loads((CONTENT_DIR / "posts.json").read_text("utf-8"))
    pages = json.loads((CONTENT_DIR / "pages.json").read_text("utf-8"))
    cats = cat_by_slug(site)
    base = site["base_url"].rstrip("/")
    errors: list[str] = []

    # ---- validation ------------------------------------------------------
    seen = set()
    for idx, p in enumerate(posts):
        where = f"posts[{idx}] {p.get('slug', '?')}"
        for key in ("slug", "title", "category", "date", "description", "excerpt", "body"):
            if not p.get(key):
                errors.append(f"{where}: missing required field — {key}")
        slug = p.get("slug", "")
        if not SLUG_RE.match(slug):
            errors.append(f"{where}: slug must use lowercase letters, numbers and hyphens only — {slug}")
        if slug in seen:
            errors.append(f"{where}: duplicate slug — {slug}")
        seen.add(slug)
        if p.get("category") not in cats:
            errors.append(f"{where}: unknown category — {p.get('category')}")
        if not DATE_RE.match(p.get("date", "")):
            errors.append(f"{where}: date must be YYYY-MM-DD — {p.get('date')}")
        cover = p.get("cover")
        if cover and not (STATIC_DIR / cover).exists():
            errors.append(f"{where}: cover file missing — static/{cover}")
        if p.get("body"):
            _, _, plain = render_markdown(p["body"])
            cc = body_char_count(plain)
            wc = word_count(plain)
            p["_chars"] = cc
            if wc < MIN_BODY_WORDS:
                errors.append(f"{where}: body has {wc} words — needs at least {MIN_BODY_WORDS} words")
    if errors:
        print("[build] VALIDATION FAILED:", file=sys.stderr)
        for e in errors:
            print("  -", e, file=sys.stderr)
        return 1

    # ---- sort and derived values ------------------------------------------
    posts_sorted = sorted(posts, key=lambda p: (p["date"], p.get("order", 0)), reverse=True)
    for p in posts_sorted:
        html_body, headings, plain = render_markdown(p["body"])
        p["_html"] = inject_in_article_ads(html_body, site["adsense_client"])
        p["_headings"] = headings
        p["_chars"] = body_char_count(plain)
        p["_words"] = word_count(plain)
        p["reading_minutes"] = reading_minutes(p["_words"])
        p["_faq"] = extract_faq(p["body"])
        p["_updated"] = p.get("updated") or p["date"]
        p["_author"] = p.get("author") or site["author"]

    # ---- reset dist -------------------------------------------------------
    if OUT_DIR.exists():
        shutil.rmtree(OUT_DIR)
    OUT_DIR.mkdir(parents=True)
    shutil.copytree(STATIC_DIR, OUT_DIR, dirs_exist_ok=True)

    def write(rel: str, text: str) -> None:
        path = OUT_DIR / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    org_ld = {
        "@type": "Organization",
        "name": site["name"],
        "url": base + "/",
        "logo": {"@type": "ImageObject", "url": f"{base}/assets/images/icon-512.png", "width": 512, "height": 512},
        "email": site["email"],
    }
    website_ld = {
        "@type": "WebSite",
        "name": site["name"],
        "url": base + "/",
        "inLanguage": "en-US",
        "description": site["description"],
        "publisher": {"@type": "Organization", "name": site["name"]},
        "potentialAction": {
            "@type": "SearchAction",
            "target": f"{base}/search/?q={{search_term_string}}",
            "query-input": "required name=search_term_string",
        },
    }

    # ---- home --------------------------------------------------------------
    featured = next((p for p in posts_sorted if p.get("featured")), posts_sorted[0])
    others = [p for p in posts_sorted if p["slug"] != featured["slug"]]

    fc = cats[featured["category"]]
    hero = (
        '<section class="hero wrap" aria-labelledby="hero-title">\n'
        f'  <a class="hero-media" href="/posts/{featured["slug"]}/" tabindex="-1" aria-hidden="true">'
        f'<img src="/{esc(featured["cover"])}" alt="{esc(featured.get("cover_alt", featured["title"]))}" '
        'width="1200" height="630" fetchpriority="high" decoding="async"></a>\n'
        '  <div class="hero-body">\n'
        f'    <div class="hero-kicker"><span class="pill pill-{esc(fc["slug"])}">{esc(fc["name"])}</span>'
        '<span class="kicker-label">Top story</span></div>\n'
        f'    <h1 id="hero-title" class="hero-title"><a href="/posts/{featured["slug"]}/">{esc(featured["title"])}</a></h1>\n'
        f'    <p class="hero-excerpt">{esc(featured["excerpt"])}</p>\n'
        f'    <div class="meta"><span>{esc(featured["_author"])}</span><span class="dot">·</span>'
        f'<time datetime="{esc(featured["date"])}">{esc(date_ko(featured["date"]))}</time><span class="dot">·</span>'
        f'<span>{featured["reading_minutes"]} min read</span></div>\n'
        f'    <a class="btn" href="/posts/{featured["slug"]}/">Read the article <span aria-hidden="true">→</span></a>\n'
        "  </div>\n"
        "</section>"
    )

    latest_cards = "".join(post_card(p, site) for p in others[:9])
    cat_tiles = ""
    for c in site["categories"]:
        cposts = [p for p in posts_sorted if p["category"] == c["slug"]]
        if cposts:
            lis = "".join(
                f'<li><a href="/posts/{p["slug"]}/">{esc(p["title"])}</a></li>' for p in cposts[:3]
            )
            cat_list = f'<ul class="cat-tile-list">{lis}</ul>'
        else:
            cat_list = '<p class="cat-tile-latest">New articles are on the way</p>'
        cat_tiles += (
            f'<div class="cat-tile cat-tile-{c["slug"]}">'
            f'<span class="cat-tile-count">{len(cposts)} article{"s" if len(cposts) != 1 else ""}</span>'
            f'<h3><a href="/category/{c["slug"]}/">{esc(c["name"])}</a></h3>'
            f'<p>{esc(c["desc"])}</p>{cat_list}'
            f'<a class="cat-tile-more" href="/category/{c["slug"]}/">See all <span aria-hidden="true">→</span></a></div>\n'
        )

    tag_count: dict[str, int] = {}
    for p in posts_sorted:
        for t in p.get("tags", []):
            tag_count[t] = tag_count.get(t, 0) + 1
    tags_sorted = sorted(tag_count.items(), key=lambda kv: (-kv[1], kv[0]))
    tag_cloud = "".join(
        f'<a class="tag" href="/search/?q={quote(t)}">{esc(t)}</a>' for t, _ in tags_sorted[:14]
    )

    home_main = (
        hero
        + calculator_pages.home_calc_section()
        + '\n<section class="section wrap" aria-labelledby="latest-title">\n'
        '  <div class="section-head"><h2 id="latest-title">Latest articles</h2>'
        '<div class="section-links"><a class="section-more" href="/articles/">All articles <span aria-hidden="true">→</span></a>'
        '<a class="section-more" href="/feed.xml">Subscribe via RSS <span aria-hidden="true">→</span></a></div></div>\n'
        f'  <div class="grid grid-2">{latest_cards}</div>\n'
        "</section>\n"
        '<section class="section wrap" aria-labelledby="cats-title">\n'
        '  <div class="section-head"><h2 id="cats-title">Browse by category</h2></div>\n'
        f'  <div class="cat-tiles">{cat_tiles}</div>\n'
        "</section>\n"
        '<section class="section wrap" aria-labelledby="tags-title">\n'
        '  <div class="section-head"><h2 id="tags-title">Browse by topic</h2></div>\n'
        f'  <div class="tags">{tag_cloud}</div>\n'
        "</section>\n"
        '<section class="section wrap" aria-labelledby="trust-title">\n'
        '  <div class="trust-box">\n'
        '    <div><p class="eyebrow">EDITORIAL STANDARD</p>'
        '<h2 id="trust-title">Every number has a source. Every amount has a date.</h2>\n'
        '<p>World Daily Brief checks the original notice, release or rulebook first and uses news coverage only as a secondary source. '
        'Each article ends with links to the official sources and the date the figures were checked. We do not publish unverified estimates as fact.</p></div>\n'
        '    <div class="trust-links"><a class="btn btn-ghost" href="/about/">Editorial standards</a>'
        '<a class="btn btn-ghost" href="/privacy/">Privacy Policy</a></div>\n'
        "  </div>\n"
        "</section>"
    )
    home_title = f'{site["name"]} | Money, Living & Tech, Explained'
    home_head = head_block(
        site, title=home_title, description=site["description"], canonical=base + "/",
        og_type="website", og_image="/assets/images/og-default.jpg", jsonld=[org_ld, website_ld],
    )
    write("index.html", page_shell(site, head_html=home_head, active="home", main_html=home_main))

    # ---- category pages ---------------------------------------------------
    for c in site["categories"]:
        cposts = [p for p in posts_sorted if p["category"] == c["slug"]]
        cards = "".join(post_card(p, site, size="lg") for p in cposts)
        if not cposts:
            cards = '<p class="empty">No articles in this category yet. New ones are on the way.</p>'
        main = (
            '<section class="page-head wrap">\n'
            f'  <nav class="breadcrumb" aria-label="Breadcrumb"><a href="/">Home</a><span aria-hidden="true">›</span><span>{esc(c["name"])}</span></nav>\n'
            f'  <p class="eyebrow">CATEGORY</p>\n'
            f'  <h1>{esc(c["name"])}</h1>\n'
            f'  <p class="lede">{esc(c["desc"])}</p>\n'
            f'  <p class="count">{len(cposts)} article{"s" if len(cposts) != 1 else ""}</p>\n'
            "</section>\n"
            '<section class="section wrap">\n'
            f'  <div class="grid grid-2">{cards}</div>\n'
            "</section>"
        )
        canonical = f'{base}/category/{c["slug"]}/'
        ld = [
            {
                "@type": "CollectionPage",
                "name": f'{c["name"]} — {site["name"]}',
                "url": canonical,
                "description": c["desc"],
                "inLanguage": "en-US",
                "isPartOf": {"@type": "WebSite", "name": site["name"], "url": base + "/"},
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "Home", "item": base + "/"},
                    {"@type": "ListItem", "position": 2, "name": c["name"], "item": canonical},
                ],
            },
        ]
        head = head_block(
            site, title=f'{c["name"]} | {site["name"]}',
            description=f'{c["name"]} — {c["desc"]}', canonical=canonical,
            og_type="website", og_image="/assets/images/og-default.jpg", jsonld=ld,
            noindex=len(cposts) < 2, ads=False,
        )
        write(f'category/{c["slug"]}/index.html',
              page_shell(site, head_html=head, active=c["slug"], main_html=main))

    # ---- all articles ------------------------------------------------------
    all_cards = "".join(post_card(p, site, size="lg") for p in posts_sorted)
    articles_main = (
        '<section class="page-head wrap">\n'
        '  <nav class="breadcrumb" aria-label="Breadcrumb"><a href="/">Home</a><span aria-hidden="true">›</span><span>All articles</span></nav>\n'
        '  <p class="eyebrow">ALL ARTICLES</p>\n'
        '  <h1>All articles</h1>\n'
        f'  <p class="lede">Every article published on {esc(site["name"])}, newest first.</p>\n'
        f'  <p class="count">{len(posts_sorted)} article{"s" if len(posts_sorted) != 1 else ""}</p>\n'
        "  </section>\n"
        '<section class="section wrap">\n'
        f'  <div class="grid grid-2">{all_cards}</div>\n'
        "  </section>"
    )
    articles_canonical = f"{base}/articles/"
    articles_ld = [
        {
            "@type": "CollectionPage",
            "name": f'All articles — {site["name"]}',
            "url": articles_canonical,
            "description": f'Every article on {site["name"]}',
            "inLanguage": "en-US",
            "isPartOf": {"@type": "WebSite", "name": site["name"], "url": base + "/"},
        },
        {
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Home", "item": base + "/"},
                {"@type": "ListItem", "position": 2, "name": "All articles", "item": articles_canonical},
            ],
        },
    ]
    articles_head = head_block(
        site, title=f'All articles | {site["name"]}',
        description=f'Every article on {site["name"]}, newest first.',
        canonical=articles_canonical, og_type="website",
        og_image="/assets/images/og-default.jpg", jsonld=articles_ld, ads=False,
    )
    write("articles/index.html",
          page_shell(site, head_html=articles_head, active="", main_html=articles_main))

    # ---- post pages --------------------------------------------------------
    for i, p in enumerate(posts_sorted):
        c = cats[p["category"]]
        canonical = post_url(p, site)
        cover = p.get("cover") or "assets/images/og-default.jpg"
        toc = ""
        if len(p["_headings"]) >= 3:
            items = "".join(
                f'<li><a href="#{h["id"]}">{esc(h["text"])}</a></li>' for h in p["_headings"]
            )
            toc = (
                '<nav class="toc" aria-label="Table of contents">\n'
                '  <p class="toc-title">In this article</p>\n'
                f"  <ol>{items}</ol>\n"
                "</nav>\n"
            )
        summary = ""
        if p.get("summary"):
            lis = "".join(f"<li>{inline_md(s)}</li>" for s in p["summary"])
            summary = (
                '<aside class="summary-box" aria-label="Key takeaways">\n'
                '  <p class="summary-title">Key takeaways</p>\n'
                f"  <ul>{lis}</ul>\n"
                "</aside>\n"
            )
        tags = ""
        if p.get("tags"):
            tags = '<div class="tags tags-post">' + "".join(
                f'<a class="tag" href="/search/?q={quote(t)}">#{esc(t)}</a>' for t in p["tags"]
            ) + "</div>"
        sources = ""
        if p.get("sources"):
            sitems = "".join(
                f'<li><a href="{esc(s["url"])}" target="_blank" rel="noopener noreferrer">{esc(s["label"])}</a></li>'
                for s in p["sources"]
            )
            sources = (
                '<section class="sources" aria-labelledby="sources-title">\n'
                '  <h2 id="sources-title">Official sources</h2>\n'
                f"  <ul>{sitems}</ul>\n"
                "</section>\n"
            )
        # related posts — 3 from the cluster
        related = pick_related(p, posts_sorted, 3)
        related_html = ""
        if related:
            related_html = (
                '<section class="section related wrap" aria-labelledby="related-title">\n'
                '  <div class="section-head"><h2 id="related-title">Read next</h2></div>\n'
                f'  <div class="grid grid-3">{"".join(post_card(q, site) for q in related)}</div>\n'
                "</section>\n"
            )
        prev_post = posts_sorted[i - 1] if i > 0 else None
        next_post = posts_sorted[i + 1] if i + 1 < len(posts_sorted) else None
        pn = '<nav class="post-nav" aria-label="Newer and older articles">'
        pn += (
            f'<a class="pn prev" href="/posts/{prev_post["slug"]}/"><span>Newer</span><strong>{esc(prev_post["title"])}</strong></a>'
            if prev_post else '<span class="pn prev is-empty"></span>'
        )
        pn += (
            f'<a class="pn next" href="/posts/{next_post["slug"]}/"><span>Older</span><strong>{esc(next_post["title"])}</strong></a>'
            if next_post else '<span class="pn next is-empty"></span>'
        )
        pn += "</nav>"

        credit = f' · Photo: {esc(p["cover_credit"])}' if p.get("cover_credit") else ""
        main = (
            '<article class="post">\n'
            '  <header class="post-head wrap">\n'
            f'    <nav class="breadcrumb" aria-label="Breadcrumb"><a href="/">Home</a><span aria-hidden="true">›</span>'
            f'<a href="/category/{c["slug"]}/">{esc(c["name"])}</a><span aria-hidden="true">›</span><span class="current">{esc(p["title"])}</span></nav>\n'
            f'    <a class="pill pill-{esc(c["slug"])}" href="/category/{c["slug"]}/">{esc(c["name"])}</a>\n'
            f'    <h1 class="post-title">{esc(p["title"])}</h1>\n'
            f'    <p class="post-desc">{esc(p["description"])}</p>\n'
            f'    <div class="meta meta-post"><span class="author">{esc(p["_author"])}</span><span class="dot">·</span>'
            f'<span>Published <time datetime="{esc(p["date"])}">{esc(date_ko(p["date"]))}</time></span><span class="dot">·</span>'
            f'<span>Updated <time datetime="{esc(p["_updated"])}">{esc(date_ko(p["_updated"]))}</time></span><span class="dot">·</span>'
            f'<span>{p["reading_minutes"]} min read</span><span class="dot">·</span><span>{p["_words"]:,} words</span></div>\n'
            "  </header>\n"
            '  <figure class="post-cover wrap">\n'
            f'    <img src="/{esc(cover)}" alt="{esc(p.get("cover_alt", p["title"]))}" width="1200" height="630" fetchpriority="high" decoding="async">\n'
            f'    <figcaption>{esc(p.get("cover_alt", p["title"]))}{credit}</figcaption>\n'
            "  </figure>\n"
            '  <div class="post-layout wrap">\n'
            '    <div class="post-main">\n'
            f"      {summary}"
            f'      <div class="post-body">\n{p["_html"]}\n      </div>\n'
            f"      {sources}"
            f"      {tags}"
            '      <div class="author-box">\n'
            f'        <div class="author-avatar" aria-hidden="true">{logo_svg()}</div>\n'
            '        <div>\n'
            f'          <p class="author-name">{esc(p["_author"])}</p>\n'
            f'          <p class="author-note">{esc(site["author_note"])}</p>\n'
            f'          <p class="author-meta">Published {esc(date_ko(p["date"]))} · Last updated {esc(date_ko(p["_updated"]))}'
            + ' · General information only — not tax, legal, financial or medical advice.</p>\n'
            "        </div>\n"
            "      </div>\n"
            '      <div class="subscribe-box">\n'
            '        <p class="subscribe-title">Get the next article</p>\n'
            f'        <p>New articles are published every day. Follow along with <a href="/feed.xml">RSS</a>, or email us to request a daily digest: <a href="mailto:{esc(site["email"])}?subject={quote("World Daily Brief subscription")}">subscribe by email</a>.</p>\n'
            '      </div>\n'
            f"      {pn}\n"
            "    </div>\n"
            "    <aside class=\"post-side\">\n"
            f"      {toc}"
            '      <div class="side-box">\n'
            '        <p class="side-title">Verify with official sources</p>\n'
            '        <p>Amounts and deadlines can change. Before you apply, file or pay, check the latest guidance linked under the article.</p>\n'
            '      </div>\n'
            '      <div class="side-box side-ad-note">\n'
            '        <p class="side-title">Advertising notice</p>\n'
            '        <p>This page may show Google AdSense ads. Advertisers have no say in what we publish.</p>\n'
            '      </div>\n'
            "    </aside>\n"
            "  </div>\n"
            f"  {related_html}"
            "</article>"
        )
        ld_article = {
            "@type": "Article",
            "headline": p["title"],
            "description": p["description"],
            "image": [f'{base}/{cover}'],
            "datePublished": f'{p["date"]}T09:00:00+09:00',
            "dateModified": f'{p["_updated"]}T09:00:00+09:00',
            "inLanguage": "en-US",
            "articleSection": c["name"],
            "keywords": ", ".join(p.get("tags", [])),
            "author": {"@type": "Organization", "name": p["_author"], "url": base + "/about/"},
            "publisher": {
                "@type": "Organization",
                "name": site["name"],
                "logo": {"@type": "ImageObject", "url": f"{base}/assets/images/icon-512.png", "width": 512, "height": 512},
            },
            "mainEntityOfPage": {"@type": "WebPage", "@id": canonical},
            "isPartOf": {"@type": "WebSite", "name": site["name"], "url": base + "/"},
        }
        ld_bread = {
            "@type": "BreadcrumbList",
            "itemListElement": [
                {"@type": "ListItem", "position": 1, "name": "Home", "item": base + "/"},
                {"@type": "ListItem", "position": 2, "name": c["name"], "item": f'{base}/category/{c["slug"]}/'},
                {"@type": "ListItem", "position": 3, "name": p["title"], "item": canonical},
            ],
        }
        title = f'{p["title"]} | {site["name"]}'
        post_jsonld = [ld_article, ld_bread]
        faq_obj = faq_jsonld(p.get("_faq") or [])
        if faq_obj:
            post_jsonld.append(faq_obj)
        head = head_block(
            site, title=title, description=p["description"], canonical=canonical,
            og_type="article", og_image=f'/{cover}', jsonld=post_jsonld,
        )
        write(f'posts/{p["slug"]}/index.html',
              page_shell(site, head_html=head, active=c["slug"], main_html=main))

    # ---- static pages (About · Privacy · Contact · Disclaimer) ------------
    for pg in pages:
        html_body, headings, plain = render_markdown(pg["body"])
        canonical = f'{base}/{pg["slug"]}/'
        main = (
            '<article class="page">\n'
            '  <header class="page-head wrap">\n'
            f'    <nav class="breadcrumb" aria-label="Breadcrumb"><a href="/">Home</a><span aria-hidden="true">›</span><span>{esc(pg["title"])}</span></nav>\n'
            f'    <p class="eyebrow">{esc(pg.get("eyebrow", "ABOUT"))}</p>\n'
            f'    <h1>{esc(pg["title"])}</h1>\n'
            f'    <p class="lede">{esc(pg["description"])}</p>\n'
            f'    <p class="count">Effective {esc(date_ko(pg.get("updated", site.get("founded", "2026-12-25"))))}</p>\n'
            "  </header>\n"
            '  <div class="page-body wrap">\n'
            f'    <div class="prose">{html_body}</div>\n'
            "  </div>\n"
            "</article>"
        )
        ld_page = {
            "@type": "WebPage",
            "name": pg["title"],
            "url": canonical,
            "description": pg["description"],
            "inLanguage": "en-US",
            "isPartOf": {"@type": "WebSite", "name": site["name"], "url": base + "/"},
        }
        head = head_block(
            site, title=f'{pg["title"]} | {site["name"]}', description=pg["description"],
            canonical=canonical, og_type="website", og_image="/assets/images/og-default.jpg",
            jsonld=[ld_page],
        )
        write(f'{pg["slug"]}/index.html',
              page_shell(site, head_html=head, active=pg["slug"], main_html=main))

    # ---- free calculators (hub + compound interest calculator) -------------
    calc_pages_out, calc_sitemap = calculator_pages.calculator_pages(
        site, base, head_block, page_shell, in_article_ad, esc,
    )
    for rel, html_text in calc_pages_out:
        write(rel, html_text)

    # ---- search page -------------------------------------------------------
    search_main = (
        '<section class="page-head wrap">\n'
        '  <nav class="breadcrumb" aria-label="Breadcrumb"><a href="/">Home</a><span aria-hidden="true">›</span><span>Search</span></nav>\n'
        '  <p class="eyebrow">SEARCH</p>\n'
        '  <h1>Find an article</h1>\n'
        '  <p class="lede">Search titles, summaries and tags.</p>\n'
        "</section>\n"
        '<section class="section wrap">\n'
        '  <form class="search-form" id="search-form" role="search" action="/search/" method="get">\n'
        '    <label class="sr-only" for="search-input">Search terms</label>\n'
        '    <input id="search-input" name="q" type="search" placeholder="e.g. tax brackets, electric bill, AI tools" autocomplete="off">\n'
        '    <button class="btn" type="submit">Search</button>\n'
        "  </form>\n"
        '  <p class="search-status" id="search-status" aria-live="polite"></p>\n'
        '  <div class="grid grid-2" id="search-results"></div>\n'
        "</section>"
    )
    head = head_block(
        site, title=f'Search | {site["name"]}', description="Search articles on World Daily Brief",
        canonical=f"{base}/search/", og_type="website", og_image="/assets/images/og-default.jpg",
        noindex=True, ads=False,
    )
    write("search/index.html", page_shell(site, head_html=head, active="search", main_html=search_main))

    # ---- search index ------------------------------------------------------
    index = [
        {
            "title": p["title"], "url": f'/posts/{p["slug"]}/', "category": cats[p["category"]]["name"],
            "catSlug": p["category"], "date": p["date"], "description": p["description"],
            "excerpt": p["excerpt"], "tags": p.get("tags", []), "cover": p.get("cover", ""),
            "readingMinutes": p["reading_minutes"],
        }
        for p in posts_sorted
    ]
    write("search-index.json", json.dumps(index, ensure_ascii=False))

    # ---- 404 ---------------------------------------------------------------
    main_404 = (
        '<section class="notfound wrap">\n'
        '  <p class="eyebrow">ERROR 404</p>\n'
        '  <h1>Page not found</h1>\n'
        '  <p class="lede">The address may have changed or the article may have been removed. Go back home or search for it below.</p>\n'
        '  <div class="trust-links"><a class="btn" href="/">Back to home</a><a class="btn btn-ghost" href="/search/">Search articles</a></div>\n'
        "</section>"
    )
    head = head_block(
        site, title=f'Page not found | {site["name"]}',
        description="The page you requested could not be found.", canonical=f"{base}/404.html",
        og_type="website", og_image="/assets/images/og-default.jpg", noindex=True, ads=False,
    )
    write("404.html", page_shell(site, head_html=head, active="", main_html=main_404))

    # ---- robots.txt · sitemap.xml · feed.xml --------------------------------
    write(
        "robots.txt",
        f"User-agent: *\nAllow: /\n\nSitemap: {base}/sitemap.xml\n",
    )

    latest_date = max((p["_updated"] for p in posts_sorted), default=site.get("founded", "2026-12-25"))
    urls: list[tuple[str, str, str, str]] = [  # (loc, lastmod, changefreq, priority)
        (base + "/", latest_date, "daily", "1.0"),
    ]
    for c in site["categories"]:
        cposts = [p for p in posts_sorted if p["category"] == c["slug"]]
        if len(cposts) < 2:
            continue  # fewer than 5 posts (noindex) — keep out of the sitemap
        urls.append((f'{base}/category/{c["slug"]}/', max(p["_updated"] for p in cposts), "weekly", "0.7"))
    urls.append((f"{base}/articles/", latest_date, "daily", "0.6"))
    for p in posts_sorted:
        urls.append((post_url(p, site), p["_updated"], "monthly", "0.8"))
    for pg in pages:
        urls.append((f'{base}/{pg["slug"]}/', pg.get("updated", latest_date), "yearly", "0.4"))
    urls.extend(calc_sitemap)
    sm = ['<?xml version="1.0" encoding="UTF-8"?>',
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for loc, lm, cf, pr in urls:
        sm.append(
            f"  <url><loc>{esc(loc)}</loc><lastmod>{esc(lm)}</lastmod>"
            f"<changefreq>{cf}</changefreq><priority>{pr}</priority></url>"
        )
    sm.append("</urlset>\n")
    write("sitemap.xml", "\n".join(sm))

    rss = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">',
        "<channel>",
        f"  <title>{esc(site['name'])} — {esc(site['tagline'])}</title>",
        f"  <link>{esc(base)}/</link>",
        f"  <description>{esc(site['description'])}</description>",
        "  <language>en</language>",
        f'  <atom:link href="{esc(base)}/feed.xml" rel="self" type="application/rss+xml"/>',
    ]
    for p in posts_sorted[:30]:
        rss.append("  <item>")
        rss.append(f"    <title>{esc(p['title'])}</title>")
        rss.append(f"    <link>{esc(post_url(p, site))}</link>")
        rss.append(f'    <guid isPermaLink="true">{esc(post_url(p, site))}</guid>')
        rss.append(f"    <pubDate>{rfc822(p['date'])}</pubDate>")
        rss.append(f"    <category>{esc(cats[p['category']]['name'])}</category>")
        rss.append(f"    <description>{esc(p['excerpt'])}</description>")
        rss.append("  </item>")
    rss.append("</channel>")
    rss.append("</rss>\n")
    write("feed.xml", "\n".join(rss))

    # ---- summary ------------------------------------------------------------
    files = sorted(str(f.relative_to(OUT_DIR)) for f in OUT_DIR.rglob("*") if f.is_file())
    print(f"[build] OK — {len(files)} files, {len(posts_sorted)} posts, {len(pages)} pages")
    for p in posts_sorted:
        print(f"  - /posts/{p['slug']}/  ({p['date']}, {p['_words']} words, {p['reading_minutes']} min)")
    return 0


if __name__ == "__main__":
    sys.exit(build())
