"""Shared drawing helpers for blog figures on bhagyarsh.com. Every image is made for both themes.

As a library: see ../SKILL.md. As a command, from the repo root:
    python .agents/skills/blog-images/scripts/figures.py check posts/<slug>
    python .agents/skills/blog-images/scripts/figures.py preview posts/<slug> /some/folder
    python .agents/skills/blog-images/scripts/figures.py frames posts/<slug>/x.svg /some/folder
Needs rsvg-convert (share images, preview), Pillow (thumbnails) and ImageMagick (preview).
"""

import html
import re
import subprocess
import sys
import tempfile
from pathlib import Path

FONT = "DejaVu Sans, Arial, Helvetica, sans-serif"
# same colours as tools/chess_post_figures.py
THEMES = {
    "dark": dict(suffix="", page="#0E0E0D", ink="#E8E6E1", mute="#8A8983", pale="#55554F", accent="#00C896",
                 soft="#C9C7C0", note="#9A9993", rule="#4A4A46", box="#1F1F1D", strong="#0F3D31"),
    "light": dict(suffix=".light", page="#FAFAF7", ink="#1E1E1C", mute="#8F8E87", pale="#C2C0B8", accent="#008F6B",
                  soft="#4A4944", note="#5F5E58", rule="#B9B7AF", box="#FFFFFF", strong="#CDEBE0"),
}


class Canvas:
    """One figure in one theme. Colours are given by role: "ink", "accent", "mute", ..."""

    def __init__(self, theme, width, height):
        self.c, self.width, self.height, self.parts = THEMES[theme], width, height, []

    def text(self, x, y, body, size=13, fill="ink", anchor="middle", weight=400):
        self.parts.append(f'<text x="{x:g}" y="{y:g}" font-family="{FONT}" font-size="{size}" fill="{self.c[fill]}" '
                          f'text-anchor="{anchor}" font-weight="{weight}">{html.escape(str(body))}</text>')

    def rect(self, x, y, w, h, fill="mute", stroke=None, radius=0):
        edge = f' stroke="{self.c[stroke]}"' if stroke else ""
        self.parts.append(f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{radius}" fill="{self.c[fill]}"{edge}/>')

    def box(self, x, y, w, h, label, strong=False, size=13):
        """A diagram node. "\\n" in the label starts a new line."""
        self.rect(x, y, w, h, "strong" if strong else "box", "accent" if strong else "mute", radius=6)
        lines = label.split("\n")
        for i, line in enumerate(lines):
            self.text(x + w / 2, y + h / 2 + size * 0.36 + (i - (len(lines) - 1) / 2) * size * 1.3, line, size)

    def arrow(self, *points, dashed=False, colour="mute", head=True):
        """A line through the points, with a head at the last one."""
        path = " ".join(f"{x:g},{y:g}" for x, y in points)
        dash = ' stroke-dasharray="4 3"' if dashed else ""
        end = f' marker-end="url(#head-{colour})"' if head else ""
        self.parts.append(f'<polyline points="{path}" fill="none" stroke="{self.c[colour]}" stroke-width="1.3"{dash}{end}/>')

    def place(self, x, y, scale, draw):
        """Runs draw(canvas) moved to (x, y) and enlarged by scale, to reuse a figure on the share card."""
        start = len(self.parts)
        draw(self)
        self.parts[start:] = [f'<g transform="translate({x:g} {y:g}) scale({scale:g})">', *self.parts[start:], "</g>"]

    def markup(self, alt=""):
        used = sorted(set(re.findall(r"url\(#head-(\w+)\)", "".join(self.parts))))
        markers = "".join(f'<marker id="head-{n}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
                          f'orient="auto"><path d="M0 0L10 5L0 10z" fill="{self.c[n]}"/></marker>' for n in used)
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.width} {self.height}" width="{self.width}" '
                f'height="{self.height}" role="img" aria-label="{html.escape(alt)}"><defs>{markers}</defs>\n'
                + "\n".join(self.parts) + "\n</svg>\n")


STEP = 1.4  # seconds per step


class Timeline:
    """Shows parts of a figure during some steps of a loop. Steps count from 0; the last one is a pause."""

    def __init__(self, c, steps):
        self.c, self.steps, self.rules = c, steps, {}

    def show(self, draw, first, last=None, still=True):
        """Runs draw() so that it is visible from step first to step last (default: the end).
        still says whether it is also visible in the picture without animation."""
        last = self.steps - 1 if last is None else last
        name = f"s{first}-{last}"
        a, b = 100 * first / self.steps, 100 * (last + 1) / self.steps
        frames = [f"0%{{opacity:{int(first == 0)}}}"]
        if first:
            frames.append(f"{a:.2f}%{{opacity:1}}")
        if last < self.steps - 1:
            frames.append(f"{b:.2f}%{{opacity:0}}")
        self.rules[name] = "".join(frames)
        start = len(self.c.parts)
        draw()
        hidden = "" if still else ' opacity="0"'
        self.c.parts[start:] = [f'<g class="{name}"{hidden}>', *self.c.parts[start:], "</g>"]

    def glow(self, x, y, w, h, *steps):
        """Outlines a box while it is working."""
        for k in steps:
            self.show(lambda: self.c.parts.append(
                f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="none" '
                f'stroke="{self.c.c["accent"]}" stroke-width="2.6"/>'), k, k, still=False)

    def flow(self, step, *points):
        """Moving dashes along an arrow, in the direction of travel."""
        path = " ".join(f"{x},{y}" for x, y in points)
        self.show(lambda: self.c.parts.append(
            f'<polyline class="flow" points="{path}" fill="none" stroke="{self.c.c["accent"]}" '
            f'stroke-width="2.6" stroke-dasharray="7 5"/>'), step, step, still=False)

    def finish(self):
        total = self.steps * STEP
        css = "".join(f"@keyframes {n}{{{f}}}.{n}{{animation:{n} {total:g}s step-end 2}}"
                      for n, f in self.rules.items())
        # twice through, then the still picture; the dashes keep moving for as long as that takes
        css += f"@keyframes flow{{to{{stroke-dashoffset:-24}}}}.flow{{animation:flow .8s linear {2 * total / .8:g}}}"
        self.c.parts.insert(0, f"<style>@media (prefers-reduced-motion: no-preference){{{css}}}</style>")


def figure(folder, name, width, height, alt, draw):
    """Writes <name>.svg and <name>.light.svg. draw(canvas) is called once per theme."""
    for theme in THEMES:
        canvas = Canvas(theme, width, height)
        draw(canvas)
        (Path(folder) / f"{name}{canvas.c['suffix']}.svg").write_text(canvas.markup(alt), encoding="utf-8")


def bars(folder, name, alt, rows, notes=(), most=None, label_w=200, bar_w=300, fmt="{:.1f}"):
    """Horizontal bar chart. rows is a list of (label, value, colour role)."""
    most = most or max(value for _, value, _ in rows)
    row_h, x0 = 30, 14 + label_w

    def draw(c):
        c.arrow((x0, 8), (x0, 12 + row_h * len(rows)), colour="rule", head=False)
        for i, (label, value, colour) in enumerate(rows):
            y, w = 12 + i * row_h, max(2, value / most * bar_w)
            c.text(x0 - 10, y + 19, label, anchor="end")
            c.rect(x0, y + 5, w, row_h - 10, colour)
            c.text(x0 + w + 6, y + 19, fmt.format(value), anchor="start", weight=700)
        for k, note in enumerate(notes):
            c.text(14, 34 + row_h * len(rows) + 16 * k, note, size=11.5, fill="note", anchor="start")

    figure(folder, name, x0 + bar_w + 66, 32 + row_h * len(rows) + 16 * len(notes), alt, draw)


def share(folder, draw):
    """og.png, og.light.png (1200x630) and thumb.webp, thumb.light.webp (640x336). draw(canvas) draws on 1200x630."""
    from PIL import Image

    folder = Path(folder)
    for theme in THEMES:
        canvas = Canvas(theme, 1200, 630)
        canvas.rect(0, 0, 1200, 630, "page")
        draw(canvas)
        canvas.text(80, 580, "bhagyarsh.com", size=26, fill="accent", anchor="start")
        suffix = canvas.c["suffix"]
        png = folder / f"og{suffix}.png"
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "og.svg"
            source.write_text(canvas.markup(), encoding="utf-8")
            subprocess.run(["rsvg-convert", str(source), "-o", str(png)], check=True)
        Image.open(png).convert("RGB").resize((640, 336), Image.LANCZOS).save(folder / f"thumb{suffix}.webp", quality=85, method=6)


def check(folder):
    """Every image in the post has a light twin, alt text and the right width and height."""
    folder = Path(folder)
    problems = []
    for tag in re.findall(r"<img\b[^>]*>", (folder / "index.md").read_text(encoding="utf-8")):
        attrs = dict(re.findall(r'(\w+)="([^"]*)"', tag))
        name = attrs.get("src", "")
        if "/" in name or ":" in name:
            continue
        light = re.sub(r"\.(\w+)$", r".light.\1", name)
        for file in (name, light):
            if not (folder / file).is_file():
                problems.append(f"{file}: missing")
        for key in ("alt", "width", "height"):
            if not attrs.get(key):
                problems.append(f"{name}: no {key}")
        if name.endswith(".svg") and (folder / name).is_file():
            box = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', (folder / name).read_text(encoding="utf-8"))
            if box and attrs.get("width") and attrs.get("height"):
                real = float(box[1]) / float(box[2])
                if abs(float(attrs["width"]) / float(attrs["height"]) / real - 1) > 0.02:
                    problems.append(f"{name}: width/height in index.md do not match the SVG ({box[1]}x{box[2]})")
    for svg in sorted(folder.glob("*.svg")):
        source = svg.read_text(encoding="utf-8")
        if "<script" in source:
            problems.append(f"{svg.name}: has a script, which does not run inside <img>")
        if re.search(r"@keyframes|<animate|<set\b", source) and "prefers-reduced-motion" not in source:
            problems.append(f"{svg.name}: animated without a prefers-reduced-motion rule")
    for file in ("og.png", "og.light.png", "thumb.webp", "thumb.light.webp"):
        if not (folder / file).is_file():
            problems.append(f"{file}: missing")
    return problems


def preview(folder, out):
    """One PNG per theme with every SVG of the post on that theme's background, to look at."""
    folder, out = Path(folder), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for theme, c in THEMES.items():
        svgs = sorted(p for p in folder.glob("*.svg") if p.name.endswith(".light.svg") == (theme == "light"))
        if not svgs:
            sys.exit(f"no {theme} SVGs in {folder}")
        with tempfile.TemporaryDirectory() as tmp:
            pngs = []
            for svg in svgs:
                pngs.append(str(Path(tmp) / f"{svg.stem}.png"))
                subprocess.run(["rsvg-convert", "-b", c["page"], str(svg), "-o", pngs[-1]], check=True)
            sheet = out / f"{folder.name}-{theme}.png"
            subprocess.run(["magick", *pngs, "-background", c["page"], "-gravity", "north", "-splice", "0x24",
                            "-append", str(sheet)], check=True)
        print(sheet)


def frames(svg, out):
    """One PNG with every step of an animated figure, top to bottom, to look at."""
    svg, out = Path(svg), Path(out)
    source = svg.read_text(encoding="utf-8")
    total = re.search(r"animation:s\d+-\d+ ([\d.]+)s", source)
    if not total:
        sys.exit(f"{svg.name}: no Timeline animation")
    page = THEMES["light" if svg.name.endswith(".light.svg") else "dark"]["page"]
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        pngs = []
        for step in range(round(float(total[1]) / STEP)):
            def freeze(group):
                shown = int(int(group[1]) <= step <= int(group[2]))
                return f'<g opacity="{shown}">'

            still = Path(tmp) / f"{step}.svg"
            still.write_text(re.sub(r'<g class="s(\d+)-(\d+)"(?: opacity="0")?>', freeze, source), encoding="utf-8")
            pngs.append(str(still.with_suffix(".png")))
            subprocess.run(["rsvg-convert", "-b", page, str(still), "-o", pngs[-1]], check=True)
        sheet = out / f"{svg.stem}-frames.png"
        subprocess.run(["magick", *pngs, "-background", "#808080", "-splice", "0x4", "-append", str(sheet)], check=True)
    print(sheet)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "check":
        found = check(sys.argv[2])
        print("\n".join(found) or "ok")
        sys.exit(1 if found else 0)
    if len(sys.argv) == 4 and sys.argv[1] == "preview":
        preview(sys.argv[2], sys.argv[3])
    elif len(sys.argv) == 4 and sys.argv[1] == "frames":
        frames(sys.argv[2], sys.argv[3])
    else:
        sys.exit(__doc__)
