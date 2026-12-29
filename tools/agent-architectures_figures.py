"""Figures for posts/agent-architectures/. Run: uv run --with pillow python tools/agent-architectures_figures.py

A decision diagram; no measured numbers.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/blog-images/scripts"))
from figures import figure, share

OUT = ROOT / "posts" / "agent-architectures"


def choose(c):
    rows = (("Does one model call\ndo the job?", "One-shot\njust ask"),
            ("Do you know the\nsteps in advance?", "Workflow\nyour code decides"),
            ("Can one agent\ndo the job?", "Single agent\nthe model decides"),
            (None, "Multi-agent\nagents share the work"))
    for i, (question, answer) in enumerate(rows):
        y = 20 + i * 100
        if question:
            c.box(20, y, 240, 60, question, size=15)
            c.arrow((260, y + 30), (380, y + 30))
            c.text(320, y + 22, "yes", size=13, fill="note")
            c.box(380, y, 240, 60, answer, strong=True, size=15)
            c.arrow((140, y + 60), (140, y + 100))
            c.text(150, y + 85, "no", size=13, fill="note", anchor="start")
        else:
            c.box(20, y, 240, 60, answer, strong=True, size=15)


figure(OUT, "choose", 640, 400, "Three questions in order. If one call is enough, use one-shot. If the steps are known, use a workflow. If one agent can do it, use a single agent. Otherwise use several agents.", choose)


def card(c):
    # few, large things: the list thumbnail is only about 210px wide
    c.text(80, 150, "Which agent?", size=112, weight=700, anchor="start")
    for k, label in enumerate(("Workflow", "Single", "Multi")):
        c.box(80 + k * 355, 240, 330, 220, label, strong=k == 0, size=56)


share(OUT, card)
