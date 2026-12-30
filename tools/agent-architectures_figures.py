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
    rows = (("Can rules or a trained\nmodel do it?", "No LLM\nrules, ML or DL"),
            ("Does one LLM call\ndo the job?", "One-shot\njust ask"),
            ("Do you know the\nsteps in advance?", "Workflow\nyour code decides"),
            ("Can one agent\ndo the job?", "Single agent\nthe model decides"),
            (None, "Multi-agent\nagents share the work"))
    for i, (question, answer) in enumerate(rows):
        y = 4 + i * 100
        if question:
            c.box(2, y, 172, 60, question, size=14)
            c.arrow((174, y + 30), (204, y + 30))
            c.text(189, y + 22, "yes", size=12, fill="note")
            c.box(204, y, 154, 60, answer, strong=True, size=13)
            c.arrow((88, y + 60), (88, y + 100))
            c.text(98, y + 85, "no", size=13, fill="note", anchor="start")
        else:
            c.box(2, y, 172, 60, answer, strong=True, size=13)


# narrow enough to read on a phone without swiping
figure(OUT, "choose", 360, 468, "Four questions in order. If rules or a trained model can do the job, you don't need an LLM. If one call is enough, use one-shot. If the steps are known, use a workflow. If one agent can do it, use a single agent. Otherwise use several agents.", choose)


def card(c):
    # few, large things: the list thumbnail is only about 210px wide
    c.text(80, 150, "Which agent?", size=112, weight=700, anchor="start")
    for k, label in enumerate(("Workflow", "Single", "Multi")):
        c.box(80 + k * 355, 240, 330, 220, label, strong=k == 0, size=56)


share(OUT, card)
