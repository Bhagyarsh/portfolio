---
name: blog-images
description: Make images for posts on bhagyarsh.com - diagrams, charts, link-preview (og) images and thumbnails, in dark and light. Use when adding, changing, animating or checking any image in posts/<slug>/.
---

# Blog images

Images are drawn by code, not by an image generator, so they can be redrawn when text or numbers change.

## Rules

- One script per post: `tools/<slug>_figures.py`. It writes into `posts/<slug>/`. Edit the script, never the output.
- Every image has two files: `x.svg` (dark, the default) and `x.light.svg`. Background is transparent.
- A post also needs `og.png`, `og.light.png`, `thumb.webp`, `thumb.light.webp`.
- Numbers come from real results. Say in the script where they came from. Never invent data for a chart.
- One figure makes one point. Accent colour marks only the thing the point is about.
- Keep text at 11.5px or more. Keep width near 640, at most 760.
- Labels do not wrap. Break lines with "\n" in boxes and leave room.
- Plain words in labels, captions and alt text.

## Script

```python
"""Figures for posts/<slug>/. Run: uv run --with pillow python tools/<slug>_figures.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/blog-images/scripts"))
from figures import bars, figure, share

OUT = ROOT / "posts" / "<slug>"


def loop(c):
    c.box(20, 40, 160, 56, "Model\npicks an action")
    c.box(300, 40, 160, 56, "Tool\nruns it", strong=True)
    c.arrow((180, 56), (300, 56))
    c.arrow((300, 80), (180, 80), dashed=True)
    c.text(240, 46, "call", size=11.5, fill="note")
    c.text(240, 98, "result", size=11.5, fill="note")


figure(OUT, "react", 480, 130, "The model calls a tool and reads the result, in a loop.", loop)


def card(c):
    c.text(80, 150, "Title of the post", size=56, weight=700, anchor="start")
    c.place(80, 220, 2.2, loop)  # the post's main figure, enlarged


share(OUT, card)
```

`bars(OUT, name, alt, [(label, value, "mute" or "accent"), ...], notes=[...])` draws a bar chart.
Colour roles: ink, mute, pale, soft, note, rule, box, strong, accent.

For line or grouped charts, or chess boards, use matplotlib as in `tools/chess_post_figures.py`
(`use()`, `save()`): transparent, `svg.fonttype = "path"`, saved once per theme.

## Animation

Animate only when order matters: a loop, a handover, a request and its reply. Otherwise keep the figure still.
Use `Timeline`, so every post moves the same way. No JavaScript or GSAP: figures load through `<img>`.

```python
from figures import Timeline, figure

def loop_moving(c):
    loop(c)                                  # draw the complete still figure first
    t = Timeline(c, 3)                       # 3 steps of 1.4s; the last one is a pause
    t.glow(20, 40, 160, 56, 0)               # this box is working at step 0
    t.flow(0, (180, 56), (300, 56))          # dashes move along this arrow
    t.glow(300, 40, 160, 56, 1)
    t.flow(1, (300, 80), (180, 80))
    t.show(lambda: c.text(240, 122, "done", fill="accent"), 2)   # appears at step 2 and stays
    t.finish()                               # always last
```

- One thing happens per step. Keep a loop under about 15 seconds.
- `glow` marks what is working, `flow` marks what is travelling, `show` adds what now exists.
- The still picture is the finished run. Pass `still=False` to hide something that is gone by the end.
- With reduced motion, and in PNGs, only the still picture shows. It must make the point by itself.
- Do not change `STEP` for one post. Do not add new kinds of motion in a post script; add them to `Timeline`.
- Say in the alt text what happens, not that it moves.

Check every step of each animated file, dark and light:
`python $F frames posts/<slug>/x.svg <temp folder>`, then open the PNG.

## In the post

```html
<figure class="fig"><div class="plate"><img class="wide" src="react.svg" width="480" height="130" alt="..." loading="lazy"></div><figcaption>What to notice.</figcaption></figure>
```

Name only the dark file; the build adds the light one. `width` and `height` match the SVG.
Add `class="wide"` for figures over about 500px: phones then scroll them sideways instead of shrinking the text.
A figure wider than 380px needs a `.narrow` version (`x.narrow.svg`, about 340 wide, drawn stacked); phones show it instead.

## Before finishing

```
F=.agents/skills/blog-images/scripts/figures.py
python $F check posts/<slug>
python $F preview posts/<slug> <temp folder>
uv run --with markdown --with pygments --with pymdown-extensions python build.py
```

Open both preview PNGs and `og.png`, `og.light.png`. Look for clipped or overlapping text, arrows through
boxes and weak contrast. Fix the script and run it again. Do not commit or push unless asked.
