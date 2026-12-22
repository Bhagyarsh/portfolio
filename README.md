# bhagyarsh.com

Source for my personal site: a static home page plus a small blog.

- `index.html` is the home page
- `fonts/` holds the two typefaces (Open Font License), so no font service is called
- `posts/<slug>/index.md` is one blog post; images and other files in that folder are copied next to it
- the home page's Writing section is filled in at the `<!-- posts -->` marker with the three newest posts
- `tools/chess_post_figures.py` redraws the figures of the chess post (dark colours, transparent background)
- `build.py` copies the static files into `dist/`, renders the posts to `/blog/`, writes the RSS feed and sitemap entries, and fails if a local link or image is broken

## Writing a post

Make `posts/<slug>/index.md` starting with:

```
---
title: ...
date: 2026-12-21
description: one or two sentences for search results and link previews
tags: chess, machine learning
---
```

`tags` is optional, and so are `updated: 2027-01-05`, `series: Name` (links the parts of a series) and `math: true` (formulas with `$...$`). Callouts are written `!!! note "Title"` with indented text below, footnotes `[^1]`. An image `x.svg` is for the dark theme; put `x.light.svg` next to it for the light one. Add `draft: true` to keep a post out of the build. Put an `og.png` (1200x630) in the folder for the link preview image, and an `og.light.png` for the list thumbnail in the light theme. Smaller `thumb.webp` and `thumb.light.webp` (640x336) are used in lists instead when they exist. Reading time, the contents list, share links and the rest are added by the build. Preview with:

```
uv run --with markdown --with pygments --with pymdown-extensions python build.py
# or: pip install markdown pygments pymdown-extensions && python build.py
python -m http.server -d dist
```

## Deploy

Pushing to `main` runs `.github/workflows/deploy.yml`: build and check, then publish `dist/` to Cloudflare Pages (project `bhagyarsh`). Pull requests run the build and checks only.

The workflow needs two repository secrets: `CLOUDFLARE_API_TOKEN` (Pages edit permission) and `CLOUDFLARE_ACCOUNT_ID`.

To deploy by hand, after building:

```
npx wrangler@3 pages deploy dist --project-name bhagyarsh --branch main
```

## Lighthouse check before a push

A git hook builds the commit being pushed to `main` and runs Lighthouse on the home page, the blog list and every post, each as desktop and as mobile. The push stops if performance is below 90, or accessibility, best practices or SEO is below 95. It takes about 30 seconds per page and needs `uv`, Node and Chrome. Turn it on once per clone:

```
ln -s ../../tools/hooks/pre-push .git/hooks/pre-push
```

Skip it once with `git push --no-verify`, or run it by hand on a built site with `python tools/lighthouse_check.py`.

## Components

A file in `components/` (markup, style and script together) is added to the end of every built page. The floating up and down buttons are `components/jump-buttons.html`.
