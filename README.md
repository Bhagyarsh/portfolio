# bhagyarsh.com

Source for my personal site: a static home page plus a small blog.

- `index.html` is the home page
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
---
```

Add `draft: true` to keep it out of the build. Preview with:

```
uv run --with markdown python build.py     # or: pip install markdown && python build.py
python -m http.server -d dist
```

## Deploy

Pushing to `main` runs `.github/workflows/deploy.yml`: build and check, then publish `dist/` to Cloudflare Pages (project `bhagyarsh`). Pull requests run the build and checks only.

The workflow needs two repository secrets: `CLOUDFLARE_API_TOKEN` (Pages edit permission) and `CLOUDFLARE_ACCOUNT_ID`.

To deploy by hand, after building:

```
npx wrangler@3 pages deploy dist --project-name bhagyarsh --branch main
```
