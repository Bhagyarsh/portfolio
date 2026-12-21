#!/usr/bin/env python3
"""Build the site into dist/.

- copies the static files
- renders posts/<slug>/index.md to /blog/<slug>/ (other files in that folder are copied along)
- writes /blog/ (index), /blog/feed.xml and adds the blog URLs to sitemap.xml
- fails if any local link or image in the output points at nothing

Page styles, header and footer are read from index.html, so the blog always matches the site.

Run:  uv run --with markdown --with pygments python build.py      (or: pip install markdown pygments)

Post front matter (first lines of index.md):
    ---
    title: ...
    date: 2026-12-21
    description: one or two sentences, used for search results and link previews
    tags: chess, machine learning     (optional; each tag gets a page under /blog/tags/)
    updated: 2027-01-05               (optional; shown next to the date)
    draft: true                       (optional; draft posts are skipped)
    ---

A post gets, without doing anything: reading time, a contents list, links on headings, highlighted code with
a copy button, images that open full size, share links, previous/next links and its full text in the feed.
If the post folder has an og.png (1200x630), link previews use it.
"""

import email.utils
import hashlib
import html
import json
import re
import shutil
import sys
import urllib.parse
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
    .byline a { color: var(--muted); }
    .byline a:hover { color: var(--accent); }
    .tags a { margin-right: 10px; }
    .toc { border: 1px solid var(--line); border-radius: 6px; padding: 12px 16px; margin: 0 0 30px; font-size: 15px; }
    .toc summary { cursor: pointer; color: var(--muted); font-family: var(--mono); font-size: 13px; }
    .toc ol { margin: 10px 0 2px; padding-left: 22px; }
    .toc li { margin-bottom: 4px; }
    .toc a { text-decoration: none; }
    .toc a:hover { color: var(--accent); }
    .post h2 .anchor, .post h3 .anchor { margin-left: 8px; color: var(--line); text-decoration: none; font-weight: 400; }
    .post h2:hover .anchor, .post h3:hover .anchor, .post .anchor:focus { color: var(--accent); }
    .post h2, .post h3 { scroll-margin-top: 20px; }
    .hl { position: relative; }
    .hl .copy, .share button { font-family: var(--mono); font-size: 12px; color: var(--muted); background: var(--bg); border: 1px solid var(--line); border-radius: 4px; padding: 3px 9px; cursor: pointer; }
    .hl .copy { position: absolute; top: 8px; right: 8px; }
    .hl .copy:hover, .share button:hover { color: var(--accent); border-color: var(--accent); }
    .hl .k, .hl .kn, .hl .ow, .hl .kc { color: #6FD3B5; }
    .hl .nf, .hl .nc { color: var(--strong); font-weight: 600; }
    .hl .s, .hl .s1, .hl .s2, .hl .sd, .hl .sa, .hl .si { color: #D9C58A; }
    .hl .c, .hl .c1 { color: var(--muted); font-style: italic; }
    .hl .mi, .hl .mf { color: #E0A070; }
    .hl .nb { color: #9CC4E4; }
    figure.fig a { display: block; cursor: zoom-in; }
    .post-end { border-top: 1px solid var(--line); margin-top: 48px; padding-top: 26px; }
    .share { display: flex; flex-wrap: wrap; gap: 14px; align-items: center; font-family: var(--mono); font-size: 13px; color: var(--muted); margin-bottom: 30px; }
    .share a { color: var(--text); }
    .about { background: var(--panel); border: 1px solid var(--line); border-radius: 6px; padding: 18px 20px; margin-bottom: 30px; }
    .about p { margin: 0 0 8px; }
    .about p:last-child { margin: 0; }
    .nearby { display: flex; justify-content: space-between; gap: 24px; font-size: 15px; }
    .nearby div { max-width: 48%; }
    .nearby span { display: block; font-family: var(--mono); font-size: 12px; color: var(--muted); margin-bottom: 2px; }
    #progress { position: fixed; top: 0; left: 0; height: 2px; width: 0; background: var(--accent); z-index: 10; }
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
    meta["pretty"] = meta["when"].strftime("%-d %B %Y")
    meta["tags"] = [t.strip() for t in meta.get("tags", "").split(",") if t.strip()]
    words = len(re.sub(r"<[^>]+>|```.*?```", " ", meta["body"], flags=re.S).split())
    meta["words"] = words
    meta["minutes"] = max(1, round(words / 220))
    if meta.get("updated"):
        datetime.strptime(meta["updated"], "%Y-%m-%d")  # fails the build on a bad date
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


def page(parts, title, description, canonical, body, extra_head="", image=None, kind="website", script=""):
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
  <meta property="og:type" content="{kind}" />
  <meta property="og:title" content="{html.escape(title, quote=True)}" />
  <meta property="og:description" content="{html.escape(description, quote=True)}" />
  <meta property="og:url" content="{canonical}" />
  <meta property="og:image" content="{image or SITE + '/og-image.png'}" />
  <meta property="og:image:width" content="1200" />
  <meta property="og:image:height" content="630" />
  <meta property="og:site_name" content="Bhagyarsh Dhumal" />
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
{script}
</body>
</html>
"""


def render_markdown(text):
    """Returns the HTML and the list of h2 headings as (id, title)."""
    md = markdown.Markdown(
        extensions=["tables", "fenced_code", "codehilite", "toc"],
        extension_configs={
            "codehilite": {"css_class": "hl", "guess_lang": False},
            "toc": {"permalink": "#", "permalink_class": "anchor", "permalink_title": "Link to this section"},
        },
        output_format="html",
    )
    content = md.convert(text)
    return content, [(t["id"], t["name"]) for t in md.toc_tokens if t["level"] == 2]


def slugify(tag):
    return re.sub(r"[^a-z0-9]+", "-", tag.lower()).strip("-")


def tag_links(post):
    return "".join(f'<a href="/blog/tags/{slugify(t)}/">#{html.escape(t)}</a>' for t in post["tags"])


def post_item(p):
    return f"""      <li>
        <a href="/blog/{p['slug']}/">{html.escape(p['title'])}</a>
        <div class="meta">{p['pretty']} · {p['minutes']} min read <span class="tags">{tag_links(p)}</span></div>
        <p>{html.escape(p['description'])}</p>
      </li>"""


POST_SCRIPT = """<div id="progress"></div>
<script>
  // reading progress, copy buttons on code, copy-link button
  var bar = document.getElementById('progress');
  function progress() {
    var h = document.documentElement, max = h.scrollHeight - h.clientHeight;
    bar.style.width = (max > 0 ? h.scrollTop / max * 100 : 0) + '%';
  }
  addEventListener('scroll', progress, { passive: true }); progress();
  function copier(button, getText, label) {
    button.addEventListener('click', function () {
      navigator.clipboard.writeText(getText()).then(function () {
        button.textContent = 'Copied';
        setTimeout(function () { button.textContent = label; }, 1500);
      });
    });
  }
  document.querySelectorAll('.hl').forEach(function (block) {
    var button = document.createElement('button');
    button.className = 'copy'; button.type = 'button'; button.textContent = 'Copy';
    copier(button, function () { return block.querySelector('pre').innerText; }, 'Copy');
    block.appendChild(button);
  });
  var link = document.getElementById('copy-link');
  if (link) copier(link, function () { return location.href.split('#')[0]; }, 'Copy link');
</script>"""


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
          <div class="meta">{p['pretty']} · {p['minutes']} min read</div>
        </div>"""
        for p in posts[:3]
    )
    (DIST / "index.html").write_text(home.replace("<!-- posts -->", listing), encoding="utf-8")
    parts = site_parts()

    for post in posts:
        post["url"] = f"{SITE}/blog/{post['slug']}/"

    for number, post in enumerate(posts):
        out = DIST / "blog" / post["slug"]
        out.mkdir(parents=True)
        content, headings = render_markdown(post["body"])
        for asset in (ROOT / "posts" / post["slug"]).iterdir():
            if asset.name != "index.md":
                shutil.copy2(asset, out / asset.name)
                # a short hash of the file in its address, so a changed image is never served from a browser's cache
                version = hashlib.sha256(asset.read_bytes()).hexdigest()[:8]
                content = content.replace(f'src="{asset.name}"', f'src="{asset.name}?v={version}"')
        # the feed carries the whole post, with full addresses
        post["feed_html"] = re.sub(r'(src|href)="(?!https?:|#|/|mailto:)', rf'\1="{post["url"]}', content)
        # a figure opens full size in a new tab
        content = re.sub(r'(<img\b[^>]*\bsrc="([^"]+)"[^>]*>)', r'<a href="\2" target="_blank" rel="noopener">\1</a>', content)

        url = post["url"]
        image = f"{url}og.png" if (out / "og.png").is_file() else f"{SITE}/og-image.png"
        updated = post.get("updated")
        ld = (
            '  <script type="application/ld+json">\n'
            + json.dumps(
                {
                    "@context": "https://schema.org",
                    "@type": "BlogPosting",
                    "headline": post["title"],
                    "description": post["description"],
                    "datePublished": post["date"],
                    "dateModified": updated or post["date"],
                    "image": image,
                    "wordCount": post["words"],
                    "keywords": ", ".join(post["tags"]),
                    "author": {"@type": "Person", "name": "Bhagyarsh Dhumal", "url": SITE},
                    "mainEntityOfPage": url,
                },
                indent=2,
            )
            + "\n  </script>\n"
            + f'  <meta property="article:published_time" content="{post["date"]}" />\n'
        )
        toc = ""
        if len(headings) >= 3:
            rows = "\n".join(f'        <li><a href="#{i}">{html.escape(html.unescape(name))}</a></li>' for i, name in headings)
            toc = f"""    <details class="toc" open>
      <summary>On this page</summary>
      <ol>
{rows}
      </ol>
    </details>
"""
        changed = ""
        if updated:
            changed = " · updated " + datetime.strptime(updated, "%Y-%m-%d").strftime("%-d %B %Y")
        quoted = urllib.parse.quote
        share_text = quoted(post["title"])
        newer = posts[number - 1] if number > 0 else None
        older = posts[number + 1] if number + 1 < len(posts) else None
        nearby = ""
        if newer or older:
            left = f'<div><span>Older</span><a href="/blog/{older["slug"]}/">{html.escape(older["title"])}</a></div>' if older else "<div></div>"
            right = f'<div><span>Newer</span><a href="/blog/{newer["slug"]}/">{html.escape(newer["title"])}</a></div>' if newer else "<div></div>"
            nearby = f'    <div class="nearby">{left}{right}</div>\n'
        body = f"""<div class="post-wrap">
  <div class="post-head">
    <h1>{html.escape(post['title'])}</h1>
    <div class="byline">Bhagyarsh Dhumal · <time datetime="{post['date']}">{post['pretty']}</time>{changed} · {post['minutes']} min read<br><span class="tags">{tag_links(post)}</span></div>
  </div>
  <article class="post">
{toc}{content}
  <div class="post-end">
    <div class="share">Share: <a href="https://www.linkedin.com/sharing/share-offsite/?url={quoted(url, safe='')}" target="_blank" rel="noopener noreferrer">LinkedIn</a>
      <a href="https://x.com/intent/post?text={share_text}&amp;url={quoted(url, safe='')}" target="_blank" rel="noopener noreferrer">X</a>
      <a href="https://news.ycombinator.com/submitlink?u={quoted(url, safe='')}&amp;t={share_text}" target="_blank" rel="noopener noreferrer">Hacker News</a>
      <button type="button" id="copy-link">Copy link</button></div>
    <div class="about">
      <p><strong>Bhagyarsh Dhumal</strong> is a senior software engineer working on LLM, RAG and backend systems.</p>
      <p>Found a mistake, or want to work together? <a href="/#contact">Email me</a> or <a href="/#book">book a call</a>. New posts are in the <a href="/blog/feed.xml">RSS feed</a>.</p>
    </div>
{nearby}    <p><a href="/blog/">All posts</a> · <a href="#main">Back to top</a></p>
  </div>
  </article>
</div>"""
        (out / "index.html").write_text(
            page(parts, f"{post['title']} — Bhagyarsh Dhumal", post["description"], url, body, ld,
                 image=image, kind="article", script=POST_SCRIPT),
            encoding="utf-8",
        )

    # tag pages
    tags = {}
    for post in posts:
        for tag in post["tags"]:
            tags.setdefault(tag, []).append(post)
    for tag, tagged in tags.items():
        folder = DIST / "blog" / "tags" / slugify(tag)
        folder.mkdir(parents=True)
        rows = "\n".join(post_item(p) for p in tagged)
        tag_body = f"""<div class="post-wrap">
  <div class="post-head"><h1>#{html.escape(tag)}</h1>
    <div class="byline"><a href="/blog/">All posts</a></div>
  </div>
  <div class="post">
    <ul class="list">
{rows}
    </ul>
  </div>
</div>"""
        (folder / "index.html").write_text(
            page(parts, f"Posts tagged {tag} — Bhagyarsh Dhumal", f"Posts tagged {tag}.", f"{SITE}/blog/tags/{slugify(tag)}/", tag_body),
            encoding="utf-8",
        )

    # a real "not found" page, so a wrong address no longer shows the home page
    missing = """<div class="post-wrap">
  <div class="post-head"><h1>Page not found</h1></div>
  <div class="post"><p>There is nothing at this address. Try the <a href="/">home page</a> or the <a href="/blog/">blog</a>.</p></div>
</div>"""
    (DIST / "404.html").write_text(
        page(parts, "Page not found — Bhagyarsh Dhumal", "Page not found.", f"{SITE}/", missing).replace(
            '<meta name="author"', '<meta name="robots" content="noindex" />\n  <meta name="author"'),
        encoding="utf-8",
    )

    # blog index
    items = "\n".join(post_item(p) for p in posts)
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
      <content:encoded><![CDATA[{p['feed_html']}]]></content:encoded>
    </item>"""
        for p in posts
    )
    (DIST / "blog" / "feed.xml").write_text(
        f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:content="http://purl.org/rss/1.0/modules/content/" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>Bhagyarsh Dhumal</title>
    <link>{SITE}/blog/</link>
    <description>Notes on LLM, RAG and backend engineering, and side projects.</description>
    <language>en</language>
    <atom:link href="{SITE}/blog/feed.xml" rel="self" type="application/rss+xml" />
{entries}
  </channel>
</rss>
""",
        encoding="utf-8",
    )

    # sitemap
    sitemap = (DIST / "sitemap.xml").read_text(encoding="utf-8")
    urls = [f"  <url>\n    <loc>{SITE}/blog/</loc>\n  </url>"] if posts else []
    urls += [f"  <url>\n    <loc>{p['url']}</loc>\n    <lastmod>{p.get('updated') or p['date']}</lastmod>\n  </url>" for p in posts]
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
