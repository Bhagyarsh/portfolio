#!/usr/bin/env python3
"""Build the site into dist/.

- copies the static files
- renders posts/<slug>/index.md to /blog/<slug>/ (other files in that folder are copied along)
- writes /blog/ (index), /blog/feed.xml and adds the blog URLs to sitemap.xml
- fails if any local link or image in the output points at nothing

Page styles, header and footer are read from index.html, so the blog always matches the site.

Run:  uv run --with markdown python build.py      (or: pip install markdown && python build.py)

Post front matter (first lines of index.md):
    ---
    title: ...
    date: 2026-12-21
    description: one or two sentences, used for search results and link previews
    draft: true            (optional; draft posts are skipped)
    ---
"""

import email.utils
import hashlib
import html
import json
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
SITE = "https://bhagyarsh.com"
STATIC = ["index.html", "favicon.svg", "Bhagyarsh_Dhumal_Resume.pdf", "og-image.png", "robots.txt", "sitemap.xml"]

BLOG_CSS = """
    /* blog */
    .post-wrap { max-width: 760px; margin: 0 auto; padding: 0 32px; }
    .post-head { padding: 48px 0 8px; }
    .post-head h1 { font-size: 36px; line-height: 1.2; margin-bottom: 14px; }
    .byline { font-family: var(--mono); font-size: 13px; color: var(--muted); margin-bottom: 32px; }
    .post { padding-bottom: 72px; }
    .post h2 { font-size: 24px; font-weight: 600; line-height: 1.3; color: var(--strong); margin: 44px 0 14px; }
    .post h3 { font-size: 18px; margin: 28px 0 10px; }
    .post p, .post ul, .post ol { margin-bottom: 18px; }
    .post ul, .post ol { padding-left: 24px; }
    .post li { margin-bottom: 8px; }
    .post code { font-family: var(--mono); font-size: 14px; background: var(--panel); border: 1px solid var(--line); padding: 1px 5px; border-radius: 3px; }
    .post pre { background: var(--panel); border: 1px solid var(--line); border-radius: 6px; padding: 16px 18px; overflow-x: auto; margin: 0 0 26px; }
    .post pre code { background: none; border: 0; padding: 0; font-size: 13px; line-height: 1.65; }
    .post table { width: 100%; border-collapse: collapse; margin: 0 0 26px; font-size: 15px; }
    .post th, .post td { text-align: left; padding: 8px 12px 8px 0; border-bottom: 1px solid var(--line); vertical-align: top; }
    .post th { color: var(--muted); font-weight: 500; white-space: nowrap; }
    figure.fig { margin: 30px 0 34px; }
    figure.fig .plate { background: var(--panel); border: 1px solid var(--line); border-radius: 6px; padding: 18px; }
    figure.fig img { display: block; max-width: 100%; height: auto; margin: 0 auto; }
    figure.fig figcaption { font-size: 14px; line-height: 1.55; color: var(--muted); margin-top: 10px; }
    .note { border-left: 2px solid var(--accent); padding: 2px 0 2px 16px; margin: 0 0 26px; }
    .post .list { list-style: none; padding-left: 0; }
    .list li { padding: 22px 0; border-top: 1px solid var(--line); margin: 0; }
    .list li:last-child { border-bottom: 1px solid var(--line); }
    .list a { font-size: 21px; font-weight: 600; text-decoration: none; }
    .list a:hover { color: var(--accent); }
    .list .meta { margin: 4px 0 8px; }
    .list p { margin: 0; }
    @media (max-width: 720px) {
      .post-wrap { padding: 0 20px; }
      .post-head h1 { font-size: 29px; }
      .post h2 { font-size: 21px; }
      figure.fig .plate { padding: 10px; overflow-x: auto; }
      figure.fig img.wide { max-width: none; width: 600px; }  /* charts stay readable; swipe sideways */
    }
"""


def fail(message):
    print("build failed:", message, file=sys.stderr)
    sys.exit(1)


def parse_post(folder):
    text = (folder / "index.md").read_text(encoding="utf-8")
    match = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
    if not match:
        fail(f"{folder.name}/index.md has no front matter")
    meta = {}
    for line in match.group(1).splitlines():
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip()
    for key in ("title", "date", "description"):
        if not meta.get(key):
            fail(f"{folder.name}/index.md is missing '{key}'")
    meta["slug"] = folder.name
    meta["body"] = match.group(2)
    meta["when"] = datetime.strptime(meta["date"], "%Y-%m-%d").replace(tzinfo=timezone.utc)
    return meta


def site_parts():
    source = (ROOT / "index.html").read_text(encoding="utf-8")
    css = re.search(r"<style>(.*?)</style>", source, re.S).group(1)
    header = re.search(r"<header>.*?</header>", source, re.S).group(0)
    footer = re.search(r"<footer>.*?</footer>", source, re.S).group(0)
    fonts = re.search(r'(<link rel="preconnect" href="https://fonts.googleapis.com".*?rel="stylesheet" />)', source, re.S)
    if not fonts:
        fail("could not find the font links in index.html")

    def to_root(markup):  # '#projects' on the home page becomes '/#projects' here
        return markup.replace('href="#', 'href="/#')

    return css, to_root(header), to_root(footer), fonts.group(1)


def page(parts, title, description, canonical, body, extra_head=""):
    css, header, footer, fonts = parts
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{html.escape(title)}</title>
  <meta name="description" content="{html.escape(description, quote=True)}" />
  <meta name="author" content="Bhagyarsh Dhumal" />
  <link rel="canonical" href="{canonical}" />
  <link rel="icon" type="image/svg+xml" href="/favicon.svg" />
  <link rel="alternate" type="application/rss+xml" title="Bhagyarsh Dhumal" href="/blog/feed.xml" />
  <meta name="theme-color" content="#0E0E0D" />
  <meta property="og:type" content="article" />
  <meta property="og:title" content="{html.escape(title, quote=True)}" />
  <meta property="og:description" content="{html.escape(description, quote=True)}" />
  <meta property="og:url" content="{canonical}" />
  <meta property="og:image" content="{SITE}/og-image.png" />
  <meta name="twitter:card" content="summary_large_image" />
  {fonts}
  <style>{css}{BLOG_CSS}</style>
{extra_head}</head>
<body>

<a href="#main" class="skip-link">Skip to content</a>

{header}

<main id="main">
{body}
</main>

{footer}

</body>
</html>
"""


def render_markdown(text):
    return markdown.markdown(text, extensions=["tables", "fenced_code"], output_format="html")


def build():
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    for name in STATIC:
        if not (ROOT / name).is_file():
            fail(f"missing {name}")
        shutil.copy2(ROOT / name, DIST / name)

    posts = []
    posts_dir = ROOT / "posts"
    if posts_dir.is_dir():
        for folder in sorted(p for p in posts_dir.iterdir() if (p / "index.md").is_file()):
            post = parse_post(folder)
            if post.get("draft", "").lower() == "true":
                print("skipping draft:", folder.name)
                continue
            posts.append(post)
    posts.sort(key=lambda p: p["when"], reverse=True)

    # the home page lists the newest posts where it has the <!-- posts --> marker
    home = (DIST / "index.html").read_text(encoding="utf-8")
    if "<!-- posts -->" not in home:
        fail("index.html has no <!-- posts --> marker")
    listing = "\n".join(
        f"""        <div class="project">
          <h3><a href="/blog/{p['slug']}/">{html.escape(p['title'])}</a></h3>
          <p>{html.escape(p['description'])}</p>
          <div class="meta">{p['when'].strftime('%-d %B %Y')}</div>
        </div>"""
        for p in posts[:3]
    )
    (DIST / "index.html").write_text(home.replace("<!-- posts -->", listing), encoding="utf-8")
    parts = site_parts()

    for post in posts:
        out = DIST / "blog" / post["slug"]
        out.mkdir(parents=True)
        content = render_markdown(post["body"])
        for asset in (ROOT / "posts" / post["slug"]).iterdir():
            if asset.name != "index.md":
                shutil.copy2(asset, out / asset.name)
                # a short hash of the file in its address, so a changed image is never served from a browser's cache
                version = hashlib.sha256(asset.read_bytes()).hexdigest()[:8]
                content = content.replace(f'src="{asset.name}"', f'src="{asset.name}?v={version}"')
        url = f"{SITE}/blog/{post['slug']}/"
        post["url"] = url
        ld = (
            '  <script type="application/ld+json">\n'
            + json.dumps(
                {
                    "@context": "https://schema.org",
                    "@type": "BlogPosting",
                    "headline": post["title"],
                    "description": post["description"],
                    "datePublished": post["date"],
                    "author": {"@type": "Person", "name": "Bhagyarsh Dhumal", "url": SITE},
                    "mainEntityOfPage": url,
                },
                indent=2,
            )
            + "\n  </script>\n"
        )
        pretty = post["when"].strftime("%-d %B %Y")
        body = f"""<div class="post-wrap">
  <div class="post-head">
    <h1>{html.escape(post['title'])}</h1>
    <div class="byline">Bhagyarsh Dhumal · {pretty} · <a href="/blog/">All posts</a></div>
  </div>
  <article class="post">
{content}
  </article>
</div>"""
        (out / "index.html").write_text(
            page(parts, f"{post['title']} — Bhagyarsh Dhumal", post["description"], url, body, ld),
            encoding="utf-8",
        )

    # blog index
    items = "\n".join(
        f"""      <li>
        <a href="/blog/{p['slug']}/">{html.escape(p['title'])}</a>
        <div class="meta">{p['when'].strftime('%-d %B %Y')}</div>
        <p>{html.escape(p['description'])}</p>
      </li>"""
        for p in posts
    )
    empty = "" if posts else "<p>Nothing here yet.</p>"
    index_body = f"""<div class="post-wrap">
  <div class="post-head"><h1>Writing</h1>
    <div class="byline"><a href="/blog/feed.xml">RSS feed</a></div>
  </div>
  <div class="post">
    <ul class="list">
{items}
    </ul>
{empty}
  </div>
</div>"""
    (DIST / "blog").mkdir(exist_ok=True)
    (DIST / "blog" / "index.html").write_text(
        page(parts, "Writing — Bhagyarsh Dhumal", "Notes on LLM, RAG and backend engineering, and side projects.", f"{SITE}/blog/", index_body),
        encoding="utf-8",
    )

    # feed
    entries = "\n".join(
        f"""    <item>
      <title>{html.escape(p['title'])}</title>
      <link>{p['url']}</link>
      <guid>{p['url']}</guid>
      <pubDate>{email.utils.format_datetime(p['when'])}</pubDate>
      <description>{html.escape(p['description'])}</description>
    </item>"""
        for p in posts
    )
    (DIST / "blog" / "feed.xml").write_text(
        f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>Bhagyarsh Dhumal</title>
    <link>{SITE}/blog/</link>
    <description>Notes on LLM, RAG and backend engineering, and side projects.</description>
{entries}
  </channel>
</rss>
""",
        encoding="utf-8",
    )

    # sitemap
    sitemap = (DIST / "sitemap.xml").read_text(encoding="utf-8")
    urls = [f"  <url>\n    <loc>{SITE}/blog/</loc>\n  </url>"] if posts else []
    urls += [f"  <url>\n    <loc>{p['url']}</loc>\n    <lastmod>{p['date']}</lastmod>\n  </url>" for p in posts]
    (DIST / "sitemap.xml").write_text(sitemap.replace("</urlset>", "\n".join(urls) + "\n</urlset>"), encoding="utf-8")

    check_links()
    print(f"built {len(posts)} post(s) into {DIST.relative_to(ROOT)}/")


def check_links():
    bad = []
    for file in DIST.rglob("*.html"):
        text = file.read_text(encoding="utf-8")
        ids = set(re.findall(r'\bid="([^"]+)"', text))
        for ref in re.findall(r'\b(?:href|src)="([^"]+)"', text):
            if re.match(r"^(https?:|mailto:|//|data:)", ref):
                continue
            path, _, frag = ref.partition("#")
            path = path.partition("?")[0]
            if not path:
                if frag and frag not in ids:
                    bad.append(f"{file.relative_to(DIST)}: #{frag}")
                continue
            target = (DIST / path.lstrip("/")) if path.startswith("/") else (file.parent / path)
            if target.is_dir() or path.endswith("/"):
                target = target / "index.html"
            if not target.is_file():
                bad.append(f"{file.relative_to(DIST)}: {ref}")
            elif frag and target.suffix == ".html":
                dest_ids = set(re.findall(r'\bid="([^"]+)"', target.read_text(encoding="utf-8")))
                if frag not in dest_ids:
                    bad.append(f"{file.relative_to(DIST)}: {ref} (no such section)")
        for img in re.findall(r"<img\b[^>]*>", text):
            if " alt=" not in img:
                bad.append(f"{file.relative_to(DIST)}: image without alt text")
    if bad:
        fail("broken links:\n  " + "\n  ".join(sorted(set(bad))))


if __name__ == "__main__":
    build()
