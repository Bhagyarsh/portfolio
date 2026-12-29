"""Figures for posts/workflow-patterns/. Run: uv run --with pillow python tools/workflow-patterns_figures.py

Diagrams only; no measured numbers. The steps in the animations are a made-up example run.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/blog-images/scripts"))
from figures import Timeline, figure, share

OUT = ROOT / "posts" / "workflow-patterns"


def overview(c):
    def panel(i, x, y, title, line):
        c.parts.append(f'<rect x="{x}" y="{y}" width="270" height="176" rx="8" fill="none" stroke="{c.c["rule"]}"/>')
        c.text(x + 14, y + 24, f"{i}. {title}" if i else title, size=13.5, weight=700, anchor="start")
        c.text(x + 135, y + 165, line, size=11.5, fill="note")

    def b(x, y, w, label, strong=False):
        c.box(x, y, w, 34, label, strong=strong)

    panel(0, 10, 10, "One-shot: start here", "one call does it all")
    b(30, 80, 62, "Task")
    b(114, 80, 62, "Model", True)
    b(198, 80, 62, "Answer")
    c.arrow((92, 97), (114, 97))
    c.arrow((176, 97), (198, 97))

    panel(1, 290, 10, "Chaining", "check between steps")
    for k, label in enumerate(("Find", "Fix", "Explain")):
        b(305 + k * 90, 80, 60, label, k == 0)
    c.arrow((365, 97), (395, 97))
    c.arrow((455, 97), (485, 97))

    panel(2, 10, 194, "Routing", "label it, then pick one path")
    b(100, 230, 90, "Router", True)
    for x, label in ((30, "Code"), (115, "Test"), (200, "Other")):
        b(x, 298, 60, label)
        c.arrow((145, 264), (145, 281), (x + 30, 281), (x + 30, 298))

    panel(3, 290, 194, "Parallel steps", "run together, then combine")
    for x, label in ((310, "Bugs"), (395, "Security"), (480, "Tests")):
        b(x, 232, 60, label)
        c.arrow((x + 30, 266), (x + 30, 283), (425, 283), (425, 300))
    b(375, 300, 100, "Combine", True)


def chain(c):
    for x, label, strong in ((20, "Find\nthe cause", False), (215, "Write\nthe fix", False), (410, "Explain\nthe change", False)):
        c.box(x, 30, 140, 60, label, strong=strong)
    for x in (160, 355):
        c.arrow((x, 60), (x + 55, 60))
        c.text(x + 27, 52, "check", size=11.5, fill="note")
    c.arrow((187, 62), (187, 120), dashed=True)
    c.text(196, 114, "fails: stop here", size=11.5, fill="note", anchor="start")
    t = Timeline(c, 6)
    t.glow(20, 30, 140, 60, 0)
    t.flow(1, (160, 60), (215, 60))
    t.glow(215, 30, 140, 60, 2)
    t.flow(3, (355, 60), (410, 60))
    t.glow(410, 30, 140, 60, 4)
    t.finish()


def routing(c):
    c.box(195, 20, 170, 56, "Router\nlabels the failure", strong=True)
    spots = ((20, "Code fixer\nwrong result"), (195, "Test fixer\noutdated test"), (370, "Ask a person\nanything else"))
    for x, label in spots:
        c.box(x, 130, 170, 56, label)
        c.arrow((280, 76), (280, 103), (x + 85, 103), (x + 85, 130))
    t = Timeline(c, 4)
    t.glow(195, 20, 170, 56, 0)
    t.flow(1, (280, 76), (280, 103), (105, 103), (105, 130))
    t.glow(20, 130, 170, 56, 2)
    t.finish()


def parallel(c):
    spots = ((20, "Reviewer\nbugs"), (195, "Reviewer\nsecurity"), (370, "Reviewer\ntests"))
    c.box(195, 20, 170, 44, "One change")
    for x, label in spots:
        c.box(x, 120, 170, 56, label)
        c.arrow((280, 64), (280, 92), (x + 85, 92), (x + 85, 120))
        c.arrow((x + 85, 176), (x + 85, 204), (280, 204), (280, 232))
    c.box(195, 232, 170, 56, "Code combines\nthe answers", strong=True)
    t = Timeline(c, 5)
    t.glow(195, 20, 170, 44, 0)
    for x, _ in spots:
        t.flow(1, (280, 64), (280, 92), (x + 85, 92), (x + 85, 120))
        t.glow(x, 120, 170, 56, 2)
        t.flow(3, (x + 85, 176), (x + 85, 204), (280, 204), (280, 232))
    t.glow(195, 232, 170, 56, 4)
    t.finish()


def graph(c):
    c.box(20, 50, 90, 44, "Start")
    c.box(170, 50, 120, 44, "Write fix", strong=True)
    c.box(350, 50, 120, 44, "Run tests")
    c.box(350, 160, 120, 44, "End")
    c.arrow((110, 72), (170, 72))
    c.arrow((290, 72), (350, 72))
    c.arrow((410, 94), (410, 160))
    c.arrow((380, 50), (380, 22), (230, 22), (230, 50), dashed=True)
    c.text(305, 14, "fail: edge back, a loop", size=11.5, fill="note")
    c.text(420, 130, "pass", size=11.5, fill="note", anchor="start")
    c.text(230, 112, "node: a step", size=11.5, fill="note")
    c.text(320, 64, "edge", size=11.5, fill="note")
    c.text(20, 182, "State: the data each step reads and updates", size=11.5, fill="note", anchor="start")


figure(OUT, "overview", 662, 441, "Four panels: one-shot, then three workflow patterns. Chaining, routing and parallel steps.", lambda c: c.place(0, 0, 1.16, overview))
figure(OUT, "chain", 570, 130, "Three steps run in order with a check between them, and the chain stops when a check fails.", chain)
figure(OUT, "routing", 560, 200, "A router labels the failure and sends it to one of three handlers.", routing)
figure(OUT, "parallel", 560, 300, "Three reviewers look at one change at the same time, and code combines their answers.", parallel)
figure(OUT, "graph", 500, 216, "A graph with three steps: write a fix, run tests, and either loop back or end.", graph)


def card(c):
    # few, large things: the list thumbnail is only about 210px wide
    c.text(80, 150, "Workflows", size=112, weight=700, anchor="start")
    for k, label in enumerate(("Chain", "Route", "Parallel")):
        c.box(80 + k * 355, 240, 330, 220, label, strong=k == 0, size=56)


share(OUT, card)
