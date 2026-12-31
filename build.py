#!/usr/bin/env python3
"""Build the site into dist/.

- copies the static files
- renders posts/<slug>/index.md to /blog/<slug>/ (other files in that folder are copied along)
- writes /blog/ (index), /blog/feed.xml and adds the blog URLs to sitemap.xml
- fails if any local link or image in the output points at nothing

Page styles, header and footer are read from index.html, so the blog always matches the site.

Run:  uv run --with markdown --with pygments --with pymdown-extensions python build.py
      (or: pip install markdown pygments pymdown-extensions && python build.py)

Post front matter (first lines of index.md):
    ---
    title: ...
    date: 2026-12-21
    description: one or two sentences, used for search results and link previews
    tags: chess, machine learning     (optional; each tag gets a page under /blog/tags/)
    updated: 2027-01-05               (optional; shown next to the date)
    series: Chess puzzles             (optional; posts with the same series are linked as parts, oldest first)
    part: 2                           (optional; sets the place in a series; unnumbered posts follow, by date)
    math: true                        (optional; turns on formulas: $x^2$ inline, $$...$$ on its own line)
    draft: true                       (optional; draft posts are skipped)
    ---

A post gets, without doing anything: reading time, a contents list, links on headings, highlighted code with
a copy button, images that open full size, share links, previous/next links and its full text in the feed.
If the post folder has an og.png (1200x630), link previews use it; an og.light.png next to it is the list thumbnail in the light theme.

In the text:  !!! note "Title"  followed by indented lines makes a callout (also: tip, warning);
              [^1] in a sentence and  [^1]: text  at the end make a footnote.
Images: next to chart.svg (drawn for the dark theme) put chart.light.svg and the page shows the right one.
"""

import email.utils
import hashlib
import html
import json
import re
import shutil
import subprocess
import sys
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parent
DIST = ROOT / "dist"
SITE = "https://bhagyarsh.com"
# Comments use giscus (GitHub Discussions on the site's repository). They only work once the giscus app is
# installed on the repository: https://github.com/apps/giscus . Set this to True after that.
COMMENTS_READY = True
GISCUS = {"repo": "Bhagyarsh/portfolio", "repo-id": "R_kgDOWbH5Sw", "category": "Announcements",
          "category-id": "DIC_kwDOWbH5S84DN-Vb"}
KATEX = "https://cdn.jsdelivr.net/npm/katex@0.16.11/dist"
# KaTeX draws the formulas. It is large, so it is fetched only when the reader gets near the first formula.
KATEX_SCRIPT = """<script>
  whenNear(document.querySelectorAll('.arithmatex'), function () {
    function add(tag, file, hash, next) {
      var el = document.createElement(tag), url = 'KATEX_URL/' + file;
      if (tag === 'link') { el.rel = 'stylesheet'; el.href = url; } else el.src = url;
      el.integrity = hash; el.crossOrigin = 'anonymous'; el.onload = next;
      document.head.appendChild(el);
    }
    add('link', 'katex.min.css', 'sha384-nB0miv6/jRmo5UMMR1wu3Gz6NLsoTkbqJghGIsx//Rlm+ZU03BU6SQNC66uf4l5+', function () {
      add('script', 'katex.min.js', 'sha384-7zkQWkzuo3B5mTepMUcHkMB5jZaolc2xDwL6VFqjFALcbeS9Ggm/Yr2r3Dy4lfFg', function () {
        add('script', 'contrib/auto-render.min.js', 'sha384-43gviWU0YVjaDtb/GhzOouOXtZMP/7XUzwPTstBeZFe/+rCMvRwr4yROQP43s0Xk', function () {
          renderMathInElement(document.body, { delimiters: [{ left: '\\\\[', right: '\\\\]', display: true }, { left: '\\\\(', right: '\\\\)', display: false }] });
        });
      });
    });
  });
</script>""".replace("KATEX_URL", KATEX)
STATIC = ["index.html", "favicon.svg", "og-image.png", "robots.txt", "sitemap.xml", "_headers", "_redirects", "BingSiteAuth.xml"]
STATIC_DIRS = ["fonts"]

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
    .post > p, .post > ul:not(.list), .post > ol, .post > .footnote, .post > .admonition > p, .post > details > p { max-width: 35em; text-wrap: pretty; }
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
    figure.fig figcaption { font-size: 14px; line-height: 1.55; color: var(--muted); margin-top: 10px; max-width: 38em; text-wrap: pretty; }
    .note { border-left: 2px solid var(--accent); padding: 2px 0 2px 16px; margin: 0 0 26px; }
    .post .list { list-style: none; padding-left: 0; }
    .list li { padding: 22px 0; border-top: 1px solid var(--line); margin: 0; display: flex; gap: 22px; align-items: flex-start; }
    .list li[hidden] { display: none; }
    .thumb { flex: 0 0 210px; }
    .thumb img { display: block; width: 100%; height: auto; border: 1px solid var(--line); border-radius: 6px; }
    .list li:last-child { border-bottom: 1px solid var(--line); }
    .list a.title { font-size: 21px; font-weight: 600; text-decoration: none; }
    .list a.title:hover { color: var(--accent); }
    .list .meta { margin: 4px 0 8px; }
    .list p { margin: 0; }
    .byline a { color: var(--muted); }
    .byline a:hover { color: var(--accent); }
    .tags a { display: inline-block; padding: 3px 0; margin-right: 10px; white-space: nowrap; }
    .toc { border: 1px solid var(--line); border-radius: 6px; padding: 12px 16px; margin: 0 0 30px; font-size: 15px; }
    .toc summary { cursor: pointer; color: var(--muted); font-family: var(--mono); font-size: 13px; }
    .toc ol { margin: 10px 0 2px; padding-left: 22px; }
    .toc li { margin-bottom: 4px; }
    .toc a { text-decoration: none; }
    .toc a:hover { color: var(--accent); }
    .post h2 .anchor, .post h3 .anchor { margin-left: 8px; color: var(--muted); text-decoration: none; font-weight: 400; }
    .post h2:hover .anchor, .post h3:hover .anchor, .post .anchor:focus { color: var(--accent); }
    .post h2, .post h3 { scroll-margin-top: 20px; }
    .post .anchor { display: inline-block; min-width: 28px; text-align: center; }
    .case figure.answer, .case:has(.reveal[open]) figure.ask { display: none; }
    .case:has(.reveal[open]) figure.answer { display: block; }
    .skips { font-size: 15px; color: var(--muted); }
    .reveal summary { cursor: pointer; font-family: var(--mono); font-size: 13px; color: var(--muted); padding: 8px 0; }
    /* Code is drawn as an editor window: one title bar, then numbered lines.
       === "Python" blocks in a post become the tabs in that bar (up to 8). Tabs nested inside one
       of them are listed as files in a sidebar. */
    .hl, .post > .tabbed-set { --code: #141413; --chrome: #0B0B0A; position: relative; background: var(--code); border: 1px solid var(--line); border-radius: 8px; margin: 0 0 26px; }
    :root[data-theme="light"] .hl, :root[data-theme="light"] .post > .tabbed-set { --code: #FFFFFF; --chrome: #F4F4F4; }
    .hl { overflow: hidden; }
    .hl .filename, .tabbed-labels { height: 40px; background: var(--chrome); box-shadow: inset 0 -1px var(--line); font-family: var(--mono); font-size: 12.5px; color: var(--muted); white-space: nowrap; }
    .hl .filename { display: flex; align-items: center; padding: 0 72px 0 14px; overflow: hidden; }
    .hl .filename::before, .post > .tabbed-set::before { content: ''; width: 10px; height: 10px; border-radius: 50%; background: #FF5F57; box-shadow: 16px 0 0 #FEBC2E, 32px 0 0 #28C840; }
    .hl .filename::before { flex: none; margin-right: 50px; }
    .post > .tabbed-set::before { position: absolute; top: 15px; left: 14px; z-index: 1; }
    .tabbed-set > input { position: absolute; opacity: 0; pointer-events: none; }
    .tabbed-labels { display: flex; overflow-x: auto; scrollbar-width: none; padding-left: 68px; margin-right: 68px; border-radius: 7px 0 0 0; }
    .tabbed-set > .tabbed-labels::after { content: ''; flex: 1; }
    .tabbed-labels > label { display: flex; align-items: center; flex: none; padding: 0 14px; cursor: pointer; border-right: 1px solid var(--line); }
    .tabbed-labels > label:first-child { border-left: 1px solid var(--line); }
    .tabbed-labels > label:hover { color: var(--strong); }
    .post > .tabbed-set::after { content: ''; position: absolute; top: 0; right: 0; width: 68px; height: 40px; background: var(--chrome); box-shadow: inset 0 -1px var(--line); border-radius: 0 7px 0 0; }
    .tabbed-block { display: none; }
    /* inside tabs: the tab names the file, and Copy sits in the tab bar */
    .post > .tabbed-set .hl { position: static; overflow: visible; border: 0; margin: 0; background: none; }
    .post > .tabbed-set .hl .filename { display: none; }
    .post > .tabbed-set .hl .copy { z-index: 1; }
    .post .hl pre { background: none; border: 0; border-radius: 0; margin: 0; padding: 12px 18px 14px 0; tab-size: 4; }
    .post .hl pre code { font-family: ui-monospace, 'JetBrains Mono', 'SF Mono', Menlo, Consolas, 'DejaVu Sans Mono', monospace; font-size: 12.5px; line-height: 1.7; }
    .hl .linenos::before { content: attr(data-linenos); display: inline-block; width: 32px; margin-right: 14px; text-align: right; white-space: pre; color: var(--muted); user-select: none; }
    .tabbed-set > input:nth-child(1):checked ~ .tabbed-content > .tabbed-block:nth-child(1) { display: block; }
    .tabbed-set > input:nth-child(1):checked ~ .tabbed-labels > label:nth-child(1) { color: var(--strong); background: var(--tab-on, var(--code)); box-shadow: var(--tab-line, inset 0 2px var(--accent)); }
    .tabbed-set > input:nth-child(1):focus-visible ~ .tabbed-labels > label:nth-child(1) { outline: 2px solid var(--accent); outline-offset: -4px; }
    .tabbed-set > input:nth-child(2):checked ~ .tabbed-content > .tabbed-block:nth-child(2) { display: block; }
    .tabbed-set > input:nth-child(2):checked ~ .tabbed-labels > label:nth-child(2) { color: var(--strong); background: var(--tab-on, var(--code)); box-shadow: var(--tab-line, inset 0 2px var(--accent)); }
    .tabbed-set > input:nth-child(2):focus-visible ~ .tabbed-labels > label:nth-child(2) { outline: 2px solid var(--accent); outline-offset: -4px; }
    .tabbed-set > input:nth-child(3):checked ~ .tabbed-content > .tabbed-block:nth-child(3) { display: block; }
    .tabbed-set > input:nth-child(3):checked ~ .tabbed-labels > label:nth-child(3) { color: var(--strong); background: var(--tab-on, var(--code)); box-shadow: var(--tab-line, inset 0 2px var(--accent)); }
    .tabbed-set > input:nth-child(3):focus-visible ~ .tabbed-labels > label:nth-child(3) { outline: 2px solid var(--accent); outline-offset: -4px; }
    .tabbed-set > input:nth-child(4):checked ~ .tabbed-content > .tabbed-block:nth-child(4) { display: block; }
    .tabbed-set > input:nth-child(4):checked ~ .tabbed-labels > label:nth-child(4) { color: var(--strong); background: var(--tab-on, var(--code)); box-shadow: var(--tab-line, inset 0 2px var(--accent)); }
    .tabbed-set > input:nth-child(4):focus-visible ~ .tabbed-labels > label:nth-child(4) { outline: 2px solid var(--accent); outline-offset: -4px; }
    .tabbed-set > input:nth-child(5):checked ~ .tabbed-content > .tabbed-block:nth-child(5) { display: block; }
    .tabbed-set > input:nth-child(5):checked ~ .tabbed-labels > label:nth-child(5) { color: var(--strong); background: var(--tab-on, var(--code)); box-shadow: var(--tab-line, inset 0 2px var(--accent)); }
    .tabbed-set > input:nth-child(5):focus-visible ~ .tabbed-labels > label:nth-child(5) { outline: 2px solid var(--accent); outline-offset: -4px; }
    .tabbed-set > input:nth-child(6):checked ~ .tabbed-content > .tabbed-block:nth-child(6) { display: block; }
    .tabbed-set > input:nth-child(6):checked ~ .tabbed-labels > label:nth-child(6) { color: var(--strong); background: var(--tab-on, var(--code)); box-shadow: var(--tab-line, inset 0 2px var(--accent)); }
    .tabbed-set > input:nth-child(6):focus-visible ~ .tabbed-labels > label:nth-child(6) { outline: 2px solid var(--accent); outline-offset: -4px; }
    .tabbed-set > input:nth-child(7):checked ~ .tabbed-content > .tabbed-block:nth-child(7) { display: block; }
    .tabbed-set > input:nth-child(7):checked ~ .tabbed-labels > label:nth-child(7) { color: var(--strong); background: var(--tab-on, var(--code)); box-shadow: var(--tab-line, inset 0 2px var(--accent)); }
    .tabbed-set > input:nth-child(7):focus-visible ~ .tabbed-labels > label:nth-child(7) { outline: 2px solid var(--accent); outline-offset: -4px; }
    .tabbed-set > input:nth-child(8):checked ~ .tabbed-content > .tabbed-block:nth-child(8) { display: block; }
    .tabbed-set > input:nth-child(8):checked ~ .tabbed-labels > label:nth-child(8) { color: var(--strong); background: var(--tab-on, var(--code)); box-shadow: var(--tab-line, inset 0 2px var(--accent)); }
    .tabbed-set > input:nth-child(8):focus-visible ~ .tabbed-labels > label:nth-child(8) { outline: 2px solid var(--accent); outline-offset: -4px; }
    @media (max-width: 560px) {
      .post > .tabbed-set::before { display: none; }
      .tabbed-labels { padding-left: 0; }
      .tabbed-labels > label:first-child { border-left: 0; }
      .tabbed-labels > label { padding: 0 11px; }
      .post .hl pre { white-space: pre-wrap; overflow-wrap: anywhere; padding-left: 14px; padding-right: 14px; tab-size: 2; }
      .hl .linenos { display: none; }
      .post > .tabbed-set .hl code > span[id^="__span"] { padding-left: 0; text-indent: 0; }
    }
    /* the file sidebar */
    .post > .tabbed-set .tabbed-set { display: grid; grid-template-columns: minmax(184px, max-content) minmax(0, 1fr); --tab-on: color-mix(in srgb, var(--accent) 14%, transparent); --tab-line: none; }
    .post > .tabbed-set .tabbed-set > .tabbed-labels { grid-area: 1 / 1; flex-direction: column; height: auto; margin: 0; padding: 8px 0; border-radius: 0 0 0 7px; box-shadow: inset -1px 0 var(--line); }
    .post > .tabbed-set .tabbed-set > .tabbed-labels > label { height: 32px; border: 0; }
    .post > .tabbed-set .tabbed-set > .tabbed-content { grid-area: 1 / 2; min-width: 0; }
    .post > .tabbed-set .hl pre { white-space: pre-wrap; overflow-wrap: anywhere; }
    .post > .tabbed-set .hl code > span[id^="__span"] { display: block; padding-left: 46px; text-indent: -46px; }
    .hl .linenos { text-indent: 0; }
    @media (max-width: 560px) {
      .post > .tabbed-set .tabbed-set { display: block; }
      .post > .tabbed-set .tabbed-set > .tabbed-labels { flex-direction: row; padding: 4px; box-shadow: inset 0 -1px var(--line); border-radius: 0; }
    }
    .hl .copy, .share button { font-family: var(--mono); font-size: 12px; color: var(--muted); background: var(--bg); border: 1px solid var(--line); border-radius: 4px; padding: 3px 9px; cursor: pointer; }
    .hl .copy { position: absolute; top: 8px; right: 8px; }
    .hl .copy::after { content: ''; position: absolute; inset: -10px -4px; }  /* 44px to touch */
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
    .share a { display: inline-block; min-width: 24px; padding: 2px 0; text-align: center; color: var(--text); }
    .about { background: var(--panel); border: 1px solid var(--line); border-radius: 6px; padding: 18px 20px; margin-bottom: 30px; }
    .about p { margin: 0 0 8px; }
    .about p:last-child { margin: 0; }
    .nearby { display: flex; justify-content: space-between; gap: 24px; font-size: 15px; }
    .nearby div { max-width: 48%; }
    .nearby span { display: block; font-family: var(--mono); font-size: 12px; color: var(--muted); margin-bottom: 2px; }
    #progress { position: fixed; top: 0; left: 0; height: 2px; width: 0; background: var(--accent); z-index: 10; }
    figure.fig a:has(.only-dark), figure.fig a:has(.only-light) { display: contents; }
    /* the link around the image for the other theme is hidden too, so it is not an empty stop for keyboards and screen readers */
    :root[data-theme="light"] a:not(.thumb):has(.only-dark), :root:not([data-theme="light"]) a:not(.thumb):has(.only-light) { display: none; }
    :root[data-theme="light"] .plate:has(img.keep-dark) { background: #141413; border-color: #262624; }  /* no light version of the image */
    :root[data-theme="light"] .hl .k, :root[data-theme="light"] .hl .kn, :root[data-theme="light"] .hl .ow, :root[data-theme="light"] .hl .kc { color: #00795A; }
    :root[data-theme="light"] .hl .s, :root[data-theme="light"] .hl .s1, :root[data-theme="light"] .hl .s2, :root[data-theme="light"] .hl .sd, :root[data-theme="light"] .hl .sa, :root[data-theme="light"] .hl .si { color: #8A5A00; }
    :root[data-theme="light"] .hl .mi, :root[data-theme="light"] .hl .mf { color: #A8480F; }
    :root[data-theme="light"] .hl .nb { color: #1F5F99; }
    .admonition { border-left: 3px solid var(--accent); background: var(--panel); border-radius: 0 6px 6px 0; padding: 14px 18px; margin: 0 0 26px; }
    .admonition.warning { border-left-color: #D9A441; }
    .admonition-title { font-family: var(--mono); font-size: 12.5px; text-transform: uppercase; letter-spacing: 0.06em; color: var(--muted); margin-bottom: 6px !important; }
    .admonition p:last-child { margin-bottom: 0; }
    .footnote { font-size: 15px; color: var(--muted); margin-top: 40px; }
    .footnote hr { border: 0; border-top: 1px solid var(--line); margin-bottom: 16px; }
    .footnote-ref { text-decoration: none; padding: 0 2px; }
    .katex-display { overflow-x: auto; overflow-y: hidden; padding: 4px 0; }
    .case { display: flex; gap: 24px; align-items: flex-start; margin: 0 0 30px; }
    .case figure.fig { flex: 0 0 280px; margin: 0; }
    .case figure.fig .plate { padding: 10px; }
    .case-text h3 { margin-top: 0; }
    .case-text .nums { font-family: var(--mono); font-size: 13px; color: var(--muted); margin-bottom: 10px; }
    details.tech { border: 1px solid var(--line); border-radius: 6px; padding: 12px 16px; margin: 0 0 26px; }
    details.tech summary { cursor: pointer; font-weight: 600; color: var(--strong); }
    details.tech[open] summary { margin-bottom: 14px; }
    details.tech p:last-child { margin-bottom: 0; }
    .series { border: 1px solid var(--line); border-radius: 6px; padding: 12px 16px; margin: 0 0 20px; font-size: 15px; }
    .series p { margin: 0 0 6px; color: var(--muted); font-family: var(--mono); font-size: 13px; }
    .series ol { margin: 0; padding-left: 22px; }
    .series li { margin-bottom: 3px; }
    .more h2 { font-size: 17px; margin: 0 0 10px; }
    .more ul { list-style: none; padding: 0; margin: 0 0 30px; }
    .more li { margin-bottom: 6px; }
    .more .meta { margin-left: 8px; }
    #mentions li { overflow-wrap: anywhere; }
    #comments { margin: 0 0 30px; }
    #comments:not(.failed):not(:has(.giscus-frame:not(.giscus-frame--loading)))::before { content: 'Loading comments…'; display: block; text-align: center; font-family: var(--mono); font-size: 13px; color: var(--muted); }
    .search { width: 100%; font: inherit; font-size: 16px; color: var(--strong); background: var(--panel); border: 1px solid var(--line); border-radius: 6px; padding: 10px 14px; margin-bottom: 22px; }
    .search:focus { outline: 2px solid var(--accent); outline-offset: 1px; }
    .search::placeholder { color: var(--muted); }
    @media (max-width: 720px) {
      .post-wrap { padding: 0 20px; }
      .list li { flex-direction: column; gap: 12px; }
      .case { flex-direction: column; gap: 12px; }
      .case figure.fig { flex: none; width: 100%; max-width: 320px; }
      .post table { display: block; overflow-x: auto; }
      .thumb { display: none; }
      .tags a { padding: 9px 0; }
      .post-head h1 { font-size: 29px; }
      .post h2 { font-size: 21px; }
      figure.fig .plate { padding: 10px; overflow-x: auto; }
      figure.fig img.wide { max-width: none; width: 600px; }  /* charts stay readable; swipe sideways */
    }
    @media (max-width: 660px) {
      figure.fig:has(img.wide) figcaption::before { content: 'Swipe the chart sideways to see all of it →'; display: block; font-family: var(--mono); font-size: 12px; margin-bottom: 6px; }
    }
    @media (max-width: 600px) {
      figure.fig picture img.wide { width: auto; max-width: 100%; }  /* the phone version fits */
      figure.fig:has(picture) figcaption::before { content: none !important; }
      .post table { font-size: 13px; }
      .post th, .post td { padding-inline: 0 8px; }
      .post th { white-space: normal; }
    }
    @media print {
      #progress, .toc, .share, #comments, #mentions, .hl .copy { display: none; }
      .hl, .post > .tabbed-set { --code: #fff; --chrome: #fff; }
      .post > .tabbed-set::before, .post > .tabbed-set::after, .post .tabbed-labels { display: none; }
      .post .tabbed-set, .post .tabbed-block { display: block !important; margin-inline: 0; }
      .post > .tabbed-set .hl .filename { display: flex; }
      .post .hl pre { white-space: pre-wrap; }
      figure.fig { break-inside: avoid; }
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
    # the picture in lists: thumb.webp (640 wide) if there is one, else og.png; the .light twin is for the light theme
    meta["thumb"] = ""
    kind = "thumb{}.webp" if (folder / "thumb.webp").is_file() else "og{}.png"
    if (folder / kind.format("")).is_file():
        both = (folder / kind.format(".light")).is_file()
        images = ""
        for suffix, css in (("", ' class="only-dark"' if both else ""), (".light", ' class="only-light"'))[:2 if both else 1]:
            name = kind.format(suffix)
            version = hashlib.sha256((folder / name).read_bytes()).hexdigest()[:8]
            images += f'<img{css} src="/blog/{folder.name}/{name}?v={version}" width="640" height="336" alt="" loading="lazy">'
        meta["thumb"] = f'<a class="thumb" href="/blog/{folder.name}/" tabindex="-1" aria-hidden="true">{images}</a>'
    if meta.get("updated"):
        datetime.strptime(meta["updated"], "%Y-%m-%d")  # fails the build on a bad date
    return meta


def site_parts():
    source = (ROOT / "index.html").read_text(encoding="utf-8")
    css = re.search(r"<style>(.*?)</style>", source, re.S).group(1)
    header = re.search(r"<header>.*?</header>", source, re.S).group(0)
    footer = re.search(r"<footer>.*?</footer>", source, re.S).group(0)
    fonts = re.search(r"<!-- fonts -->(.*?)<!-- /fonts -->", source, re.S)
    if not fonts:
        fail("could not find the font links in index.html")

    def to_root(markup):  # '#projects' on the home page becomes '/#projects' here
        return markup.replace('href="#', 'href="/#')

    theme_head = re.search(r"<!-- theme:head -->(.*?)<!-- /theme:head -->", source, re.S)
    theme_body = re.search(r"<!-- theme:body -->(.*?)<!-- /theme:body -->", source, re.S)
    if not (theme_head and theme_body):
        fail("could not find the theme scripts in index.html")
    header = header.replace('href="#writing"', 'href="/blog/"')  # elsewhere, Writing is the blog itself
    return css, to_root(header), to_root(footer), fonts.group(1).strip(), theme_head.group(1).strip(), theme_body.group(1).strip()


def search_title(post):
    """The <title>: seo_title if set, with the name only when it fits in about 60 characters."""
    title = post.get("seo_title") or post["title"]
    named = f"{title} — Bhagyarsh Dhumal"
    return named if len(named) <= 60 else title


def page(parts, title, description, canonical, body, extra_head="", image=None, kind="website", script=""):
    css, header, footer, fonts, theme_head, theme_body = parts
    if canonical.startswith(SITE + "/blog"):
        header = header.replace('href="/blog/"', 'href="/blog/" aria-current="true"')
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
  {theme_head}
  <link rel="me" href="https://github.com/Bhagyarsh" />
  <link rel="webmention" href="https://webmention.io/bhagyarsh.com/webmention" />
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
{theme_body}
</body>
</html>
"""


def render_markdown(text, math=False):
    """Returns the HTML and the list of h2 headings as (id, title)."""
    md = markdown.Markdown(
        extensions=["tables", "pymdownx.superfences", "pymdownx.highlight", "pymdownx.tabbed", "toc", "admonition", "footnotes", "md_in_html"]
        + (["pymdownx.arithmatex"] if math else []),
        extension_configs={
            "pymdownx.arithmatex": {"generic": True},
            "pymdownx.highlight": {"css_class": "hl", "guess_lang": False, "linenums": True,
                                   "linenums_style": "pymdownx-inline", "auto_title": True,
                                   "line_spans": "__span"},
            "pymdownx.tabbed": {"alternate_style": True},
            "toc": {"permalink": "#", "permalink_class": "anchor", "permalink_title": "Link to this section"},
        },
        output_format="html",
    )
    content = md.convert(text)
    # say what a group of tabs chooses between, for screen readers
    content = re.sub(r'<div class="(tabbed-set[^"]*)"([^>]*)>(\s*(?:<input[^>]*>\s*)+<div class="tabbed-labels">(.*?)</div>)',
                     lambda m: f'<div class="{m[1]}"{m[2]} role="group" aria-label="Choose: '
                     + ", ".join(re.findall(r">([^<>]+)</label>", m[4])) + f'">{m[3]}', content, flags=re.S)
    return content, [(t["id"], t["name"]) for t in md.toc_tokens if t["level"] == 2]


def slugify(tag):
    return re.sub(r"[^a-z0-9]+", "-", tag.lower()).strip("-")


def tag_links(post):
    return "".join(f'<a href="/blog/tags/{slugify(t)}/">#{html.escape(t)}</a>' for t in post["tags"])


def series_order(posts):
    """The same posts, with each series together in part order where its newest post would be."""
    out = []
    for post in posts:
        if post in out:
            continue
        if not post.get("series"):
            out.append(post)
            continue
        parts_of = sorted((p for p in posts if p.get("series") == post["series"]), key=lambda p: (int(p.get("part", 99)), p["when"]))
        if len(parts_of) > 1:
            for n, p in enumerate(parts_of, 1):
                p.setdefault("part_label", f"Part {n} of {len(parts_of)} · ")  # set once, from the full list
        out += parts_of
    return out


def post_item(p):
    return f"""      <li data-slug="{p['slug']}">
        {p['thumb']}
        <div>
          <a class="title" href="/blog/{p['slug']}/">{html.escape(p['title'])}</a>
          <div class="meta">{p.get('part_label', '')}{p['pretty']} · {p['minutes']} min read<span data-readers="{p['slug']}" hidden></span> <span class="tags">{tag_links(p)}</span></div>
          <p>{html.escape(p['description'])}</p>
        </div>
      </li>"""


POST_SCRIPT = """<div id="progress"></div>
<script>
  // runs load() once, when any of the elements is within about a screen and a half of being seen
  function whenNear(elements, load) {
    if (!elements.length) return;
    if (!window.IntersectionObserver) { load(); return; }
    var watcher = new IntersectionObserver(function (seen) {
      if (seen.some(function (s) { return s.isIntersecting; })) { watcher.disconnect(); load(); }
    }, { rootMargin: '1200px 0px' });
    elements.forEach(function (el) { watcher.observe(el); });
  }

  // reading progress, copy buttons on code, copy-link button
  var bar = document.getElementById('progress');
  function progress() {
    var h = document.documentElement, max = h.scrollHeight - h.clientHeight;
    bar.style.width = (max > 0 ? h.scrollTop / max * 100 : 0) + '%';
  }
  addEventListener('scroll', progress, { passive: true }); progress();
  var toc = document.querySelector('.toc');
  if (toc && matchMedia('(max-width: 720px)').matches) toc.open = false;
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
    copier(button, function () { return block.querySelector('pre').textContent; }, 'Copy');
    block.appendChild(button);
  });
  var link = document.getElementById('copy-link');
  if (link) copier(link, function () { return location.href.split('#')[0]; }, 'Copy link');

  // choosing a language in one code block chooses it in all of them, and is remembered
  var sets = [].slice.call(document.querySelectorAll('.post > .tabbed-set'));
  function choose(name, from) {
    sets.forEach(function (set) {
      if (set === from) return;
      set.querySelectorAll(':scope > .tabbed-labels > label').forEach(function (label) {
        if (label.textContent === name) document.getElementById(label.htmlFor).checked = true;
      });
    });
  }
  sets.forEach(function (set) {
    set.querySelectorAll(':scope > input').forEach(function (input) {
      input.addEventListener('change', function () {
        var name = set.querySelector('label[for="' + input.id + '"]').textContent, top = set.getBoundingClientRect().top;
        choose(name, set);
        window.scrollBy(0, set.getBoundingClientRect().top - top);  // blocks above may have changed height
        try { localStorage.setItem('lang', name); } catch (e) {}
      });
    });
  });
  try { var saved = localStorage.getItem('lang'); if (saved) choose(saved); } catch (e) {}

  // anything that scrolls sideways can be focused and scrolled with the keyboard
  document.querySelectorAll('.post .plate, .post table').forEach(function (el) {
    if (el.scrollWidth > el.clientWidth + 2) { el.tabIndex = 0; el.setAttribute('aria-label', 'Scrolls sideways'); }
  });

  // comments (giscus), in the page's current theme
  var comments = document.getElementById('comments');
  if (comments) whenNear([comments], function () {
    var g = document.createElement('script');
    g.src = 'https://giscus.app/client.js'; g.async = true; g.crossOrigin = 'anonymous';
    var settings = { repo: comments.dataset.repo, 'repo-id': comments.dataset.repoId, category: comments.dataset.category,
      'category-id': comments.dataset.categoryId, mapping: 'pathname', strict: '1', 'reactions-enabled': '1',
      'emit-metadata': '0', 'input-position': 'top', lang: 'en', loading: 'lazy',
      theme: document.documentElement.getAttribute('data-theme') === 'light' ? 'light' : 'dark' };
    for (var key in settings) g.setAttribute('data-' + key, settings[key]);
    comments.appendChild(g);
    setTimeout(function () {
      if (comments.querySelector('.giscus-frame:not(.giscus-frame--loading)')) return;
      var note = document.createElement('p'), a = document.createElement('a');
      a.href = 'https://github.com/' + comments.dataset.repo + '/discussions'; a.textContent = 'See them on GitHub';
      note.append("Comments didn't load. ", a, '.');
      comments.replaceChildren(note);
      comments.classList.add('failed');
    }, 15000);
  });

  // webmentions: other sites that linked to this post; nothing is shown when there are none
  var box = document.getElementById('mentions');
  if (box && window.fetch) {
    fetch('https://webmention.io/api/mentions.jf2?per-page=50&target=' + encodeURIComponent(box.dataset.url))
      .then(function (r) { return r.ok ? r.json() : { children: [] }; })
      .then(function (data) {
        var items = (data.children || []).filter(function (m) { return /^https?:/.test(m.url || ''); });
        if (!items.length) return;
        var words = { 'like-of': 'liked this', 'repost-of': 'reposted this', 'in-reply-to': 'replied', 'mention-of': 'mentioned this', 'bookmark-of': 'bookmarked this' };
        var list = box.querySelector('ul');
        items.forEach(function (m) {
          var li = document.createElement('li'), a = document.createElement('a');
          a.href = m.url; a.rel = 'noopener noreferrer nofollow ugc'; a.target = '_blank';
          a.textContent = (m.author && m.author.name) || new URL(m.url).hostname;
          li.appendChild(a);
          li.appendChild(document.createTextNode(' ' + (words[m['wm-property']] || 'mentioned this')));
          list.appendChild(li);
        });
        box.hidden = false;
      }).catch(function () {});
  }
</script>"""

SEARCH_SCRIPT = """<script>
  // search on the blog index: filters the list as you type; the text of the posts is fetched on first use
  var input = document.getElementById('search'), none = document.getElementById('no-match'), index = null;
  function run() {
    var terms = input.value.toLowerCase().split(/\\s+/).filter(Boolean), shown = 0;
    document.querySelectorAll('.list li').forEach(function (li) {
      var text = (index && index[li.dataset.slug]) || li.textContent.toLowerCase();
      var ok = terms.every(function (t) { return text.indexOf(t) >= 0; });
      li.hidden = !ok; if (ok) shown++;
    });
    none.hidden = shown > 0;
    count.textContent = terms.length ? shown + (shown === 1 ? ' post' : ' posts') : '';
    history.replaceState(null, '', terms.length ? '?q=' + encodeURIComponent(input.value) : location.pathname);
  }
  var count = document.getElementById('match-count');
  document.getElementById('clear-search').addEventListener('click', function () { input.value = ''; run(); input.focus(); });
  function load() {
    if (index) return;
    fetch('/blog/search.json').then(function (r) { return r.json(); }).then(function (d) { index = d; run(); }).catch(function () {});
  }
  input.addEventListener('focus', load, { once: true });
  input.addEventListener('input', run);
  var asked = new URLSearchParams(location.search).get('q');
  if (asked) { input.value = asked; run(); load(); }
</script>"""


def themed_images(content, folder):
    """An image with a .light twin is written twice and the page shows the one for the current theme."""
    def swap(match):
        tag, name = match.group(0), match.group(1)
        light = re.sub(r"\.(\w+)$", r".light.\1", name)

        def with_class(markup, extra):
            if 'class="' in markup:
                return markup.replace('class="', f'class="{extra} ', 1)
            return markup.replace("<img", f'<img class="{extra}"', 1)

        if (folder / light).is_file():
            return with_class(tag, "only-dark") + with_class(tag.replace(f'src="{name}"', f'src="{light}"'), "only-light")
        return with_class(tag, "keep-dark")

    return re.sub(r'<img\b[^>]*\bsrc="([^"/:]+)"[^>]*>', swap, content)



def narrow_images(content, folder):
    """A chart with a .narrow twin (x.narrow.svg, x.narrow.light.svg) shows that one on phones."""
    def swap(match):
        tag, name = match.group(0), match.group(1)
        twin = folder / re.sub(r"(\.light)?\.svg$", r".narrow\1.svg", name)
        if twin.name == name or not twin.is_file():
            return tag
        version = hashlib.sha256(twin.read_bytes()).hexdigest()[:8]
        return f'<picture><source media="(max-width: 600px)" srcset="{twin.name}?v={version}">{tag}</picture>'

    return re.sub(r'<img\b[^>]*\bsrc="([^"/:?]+\.svg)[^"]*"[^>]*>', swap, content)


def add_components():
    """Put each file in components/ at the end of every built page."""
    components = "".join(f.read_text(encoding="utf-8") for f in sorted((ROOT / "components").glob("*.html")))
    for path in DIST.rglob("*.html"):
        before, tag, after = path.read_text(encoding="utf-8").rpartition("</body>")
        if tag:
            path.write_text(before + components + tag + after, encoding="utf-8")


def last_changed(path):
    """Date of the last commit that touched path, or None if the git history can't tell."""
    def git(*args):
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()

    try:
        # a shallow clone would report the newest commit for every file
        if git("rev-parse", "--is-shallow-repository") == "true":
            return None
        return git("log", "-1", "--format=%cs", "--", path) or None
    except (OSError, subprocess.CalledProcessError):
        return None


def build():
    if DIST.exists():
        shutil.rmtree(DIST)
    DIST.mkdir()
    for name in STATIC:
        if not (ROOT / name).is_file():
            fail(f"missing {name}")
        shutil.copy2(ROOT / name, DIST / name)

    for name in STATIC_DIRS:
        shutil.copytree(ROOT / name, DIST / name)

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
    listed = series_order(posts)

    # the home page lists the newest posts where it has the <!-- posts --> marker
    home = (DIST / "index.html").read_text(encoding="utf-8")
    if "<!-- posts -->" not in home:
        fail("index.html has no <!-- posts --> marker")
    IN_PROJECTS = {"chess-puzzle-difficulty"}   # already described under Projects, so only the title here

    def home_item(p, title, below):
        return f"""        <div class="project with-thumb">
          {p['thumb']}
          <h3>{title}</h3>
          {"" if p['slug'] in IN_PROJECTS else "<p>" + html.escape(p['description']) + "</p>"}
          {below}
        </div>"""

    # a series is one entry with its parts under it, so every post is on the home page
    items, seen = [], set()
    for p in listed:
        link = f"""<a href="/blog/{p['slug']}/">{html.escape(p['title'])}</a>"""
        name = p.get("series")
        if not name:
            items.append(home_item(p, link, f"""<div class="meta">{p['pretty']} · {p['minutes']} min read<span data-readers="{p['slug']}" hidden></span></div>"""))
        elif name not in seen:
            seen.add(name)
            parts = "".join(f"""<li><a href="/blog/{q['slug']}/">{html.escape(q['title'])}</a></li>""" for q in listed if q.get("series") == name)
            items.append(home_item(p, html.escape(name) + ", a series", f'<ol class="series">{parts}</ol>'))
    listing = "\n".join(items[:3])
    # and the terminal's `blog` command gets every post
    if "<!-- post-list -->" not in home:
        fail("index.html has no <!-- post-list --> marker")
    every = json.dumps([[p["title"], f"/blog/{p['slug']}/"] for p in listed]).replace("<", "\\u003c")
    (DIST / "index.html").write_text(home.replace("<!-- posts -->", listing).replace("<!-- post-list -->", every), encoding="utf-8")
    parts = site_parts()

    for post in posts:
        post["url"] = f"{SITE}/blog/{post['slug']}/"

    for number, post in enumerate(posts):
        out = DIST / "blog" / post["slug"]
        out.mkdir(parents=True)
        math = post.get("math", "").lower() == "true"
        content, headings = render_markdown(post["body"], math)
        # the feed carries the whole post, with full addresses
        post["feed_html"] = re.sub(r'(src|href)="(?!https?:|#|/|mailto:)', rf'\1="{post["url"]}', content)
        post["plain"] = " ".join(html.unescape(re.sub(r"<[^>]+>", " ", content)).split()).lower()
        content = themed_images(content, ROOT / "posts" / post["slug"])
        for asset in (ROOT / "posts" / post["slug"]).iterdir():
            if asset.name != "index.md":
                shutil.copy2(asset, out / asset.name)
                # a short hash of the file in its address, so a changed image is never served from a browser's cache
                version = hashlib.sha256(asset.read_bytes()).hexdigest()[:8]
                content = content.replace(f'src="{asset.name}"', f'src="{asset.name}?v={version}"')
        content = narrow_images(content, ROOT / "posts" / post["slug"])
        # a figure opens full size in a new tab
        content = re.sub(r'((?:<picture><source[^>]*>)?<img\b[^>]*\bsrc="([^"]+)"[^>]*>(?:</picture>)?)', r'<a href="\2" target="_blank" rel="noopener">\1</a>', content)

        url = post["url"]
        image = f"{url}og.png" if (out / "og.png").is_file() else f"{SITE}/og-image.png"
        updated = post.get("updated")
        ld = (
            '  <script type="application/ld+json">\n'
            + json.dumps(
                {"@context": "https://schema.org", "@graph": [{
                    "@type": "BlogPosting",
                    "headline": post["title"],
                    "description": post["description"],
                    "datePublished": post["date"],
                    "dateModified": updated or post["date"],
                    "image": image,
                    "wordCount": post["words"],
                    "keywords": ", ".join(post["tags"]),
                    "author": {"@type": "Person", "@id": f"{SITE}/#person", "name": "Bhagyarsh Dhumal", "url": f"{SITE}/"},
                    "mainEntityOfPage": url,
                }, {
                    "@type": "BreadcrumbList",
                    "itemListElement": [
                        {"@type": "ListItem", "position": i, "name": name, "item": item}
                        for i, (name, item) in enumerate(
                            [("Home", f"{SITE}/"), ("Writing", f"{SITE}/blog/"), (post["title"], url)], 1)
                    ],
                }]},
                indent=2,
            )
            + "\n  </script>\n"
            + f'  <meta property="article:published_time" content="{post["date"]}" />\n'
        )

        # the other parts of the same series, by part number, then oldest first
        series = ""
        if post.get("series"):
            parts_of = sorted((p for p in posts if p.get("series") == post["series"]), key=lambda p: (int(p.get("part", 99)), p["when"]))
            if len(parts_of) > 1:
                rows = "\n".join(
                    f"        <li>{html.escape(p['title'])} (this post)</li>" if p is post
                    else f'        <li><a href="/blog/{p["slug"]}/">{html.escape(p["title"])}</a></li>' for p in parts_of)
                series = f"""    <div class="series">
      <p>Part {parts_of.index(post) + 1} of {len(parts_of)} in the series: {html.escape(post['series'])}</p>
      <ol>
{rows}
      </ol>
    </div>
"""
        # up to three other posts that share the most tags
        scored = sorted(((len(set(p["tags"]) & set(post["tags"])), p["when"], p) for p in posts if p is not post),
                        key=lambda t: t[:2], reverse=True)
        related = [p for shared, _, p in scored if shared][:3]
        more = ""
        if related:
            rows = "\n".join(f'        <li><a href="/blog/{p["slug"]}/">{html.escape(p["title"])}</a><span class="meta">{p["minutes"]} min</span></li>'
                             for p in related)
            more = f"""    <div class="more">
      <h2>More posts</h2>
      <ul>
{rows}
      </ul>
    </div>
"""
        comments = ""
        if COMMENTS_READY:
            comments = (f'    <div id="comments" data-repo="{GISCUS["repo"]}" data-repo-id="{GISCUS["repo-id"]}" '
                        f'data-category="{GISCUS["category"]}" data-category-id="{GISCUS["category-id"]}"></div>\n')
        toc = ""
        if len(headings) >= 3:
            rows = "\n".join(f'        <li><a href="#{i}">{html.escape(html.unescape(name))}</a></li>' for i, name in headings)
            toc = f"""    <details class="toc">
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
        words = ("Older", "Newer")
        if post.get("series") and len(parts_of) > 1:
            at = parts_of.index(post)
            older = parts_of[at - 1] if at else None
            newer = parts_of[at + 1] if at + 1 < len(parts_of) else None
            words = ("Previous part", "Next part")
        if newer or older:
            left = f'<div><span>{words[0]}</span><a href="/blog/{older["slug"]}/">{html.escape(older["title"])}</a></div>' if older else "<div></div>"
            right = f'<div><span>{words[1]}</span><a href="/blog/{newer["slug"]}/">{html.escape(newer["title"])}</a></div>' if newer else "<div></div>"
            nearby = f'    <div class="nearby">{left}{right}</div>\n'
        body = f"""<div class="post-wrap">
  <div class="post-head">
    <h1>{html.escape(post['title'])}</h1>
    <div class="byline">Bhagyarsh Dhumal · <time datetime="{post['date']}">{post['pretty']}</time>{changed} · {post['minutes']} min read<span data-readers="{post['slug']}" data-count hidden></span><br><span class="tags">{tag_links(post)}</span></div>
  </div>
  <article class="post">
{series}{toc}{content}
  <div class="post-end">
    <div class="share">Share: <a href="https://www.linkedin.com/sharing/share-offsite/?url={quoted(url, safe='')}" target="_blank" rel="noopener noreferrer">LinkedIn</a>
      <a href="https://x.com/intent/post?text={share_text}&amp;url={quoted(url, safe='')}" target="_blank" rel="noopener noreferrer">X</a>
      <a href="https://news.ycombinator.com/submitlink?u={quoted(url, safe='')}&amp;t={share_text}" target="_blank" rel="noopener noreferrer">Hacker News</a>
      <button type="button" id="copy-link">Copy link</button></div>
    <div class="about">
      <p><strong>Bhagyarsh Dhumal</strong> is a senior software developer working on LLM, RAG and backend systems.</p>
      <p>Found a mistake, or want to work together? <a href="/#contact">Email me</a> or <a href="/#book">book a call</a>. New posts are in the <a href="/blog/feed.xml">RSS feed</a>.</p>
    </div>
{more}    <div class="more" id="mentions" data-url="{url}" hidden>
      <h2>Mentions</h2>
      <ul></ul>
    </div>
{comments}{nearby}    <p><a href="/blog/">All posts</a> · <a href="#main">Back to top</a></p>
  </div>
  </article>
</div>"""
        (out / "index.html").write_text(
            page(parts, search_title(post), post.get("seo_description") or post["description"], url, body, ld,
                 image=image, kind="article", script=POST_SCRIPT + ("\n" + KATEX_SCRIPT if math else "")),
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
        rows = "\n".join(post_item(p) for p in series_order(tagged))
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
        robots = '<meta name="robots" content="noindex, follow" />\n  ' if len(tagged) < 3 else ""
        (folder / "index.html").write_text(
            page(parts, f"Posts tagged {tag} — Bhagyarsh Dhumal", f"Posts by Bhagyarsh Dhumal tagged {tag}, newest first.",
                 f"{SITE}/blog/tags/{slugify(tag)}/", tag_body).replace('<meta name="author"', robots + '<meta name="author"'),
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
    items = "\n".join(post_item(p) for p in listed)
    empty = "" if posts else "<p>Nothing here yet.</p>"
    index_body = f"""<div class="post-wrap">
  <div class="post-head"><h1>Writing</h1>
    <div class="byline"><a href="/blog/feed.xml">RSS feed</a></div>
  </div>
  <div class="post">
    <input class="search" id="search" type="search" placeholder="Search posts" aria-label="Search posts" autocomplete="off">
    <p class="meta" id="match-count" role="status"></p>
    <ul class="list">
{items}
    </ul>
    <p id="no-match" hidden>No posts match. <button type="button" id="clear-search">Clear search</button></p>
{empty}
  </div>
</div>"""
    (DIST / "blog").mkdir(exist_ok=True)
    (DIST / "blog" / "index.html").write_text(
        page(parts, "Writing — Bhagyarsh Dhumal", "Notes on LLM, RAG and backend engineering, and side projects.", f"{SITE}/blog/", index_body, script=SEARCH_SCRIPT),
        encoding="utf-8",
    )

    # what the search box looks through: title, summary, tags and the text of each post
    (DIST / "blog" / "search.json").write_text(json.dumps({
        p["slug"]: " ".join([p["title"], p["description"], " ".join(p["tags"]), p["plain"]]).lower() for p in posts
    }), encoding="utf-8")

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
    newest = max((p.get("updated") or p["date"] for p in posts), default="")
    urls = [f"  <url>\n    <loc>{SITE}/blog/</loc>\n    <lastmod>{newest}</lastmod>\n  </url>"] if posts else []
    urls += [f"  <url>\n    <loc>{p['url']}</loc>\n    <lastmod>{p.get('updated') or p['date']}</lastmod>\n  </url>" for p in posts]
    home = f"<loc>{SITE}/</loc>"
    if changed := last_changed("index.html"):
        sitemap = sitemap.replace(home, f"{home}\n    <lastmod>{changed}</lastmod>")
    (DIST / "sitemap.xml").write_text(sitemap.replace("</urlset>", "\n".join(urls) + "\n</urlset>"), encoding="utf-8")

    add_components()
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
