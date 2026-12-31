"""Figures for posts/agent-architectures/. Run: uv run --with pillow python tools/agent-architectures_figures.py

A decision diagram; no measured numbers.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/blog-images/scripts"))
from figures import Timeline, figure, share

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


def types(c):
    def label(y, name, who):
        c.text(2, y, name, size=14, weight=700, anchor="start")
        c.text(358, y, who, size=12, fill="note", anchor="end")

    label(16, "Workflow", "your code decides")
    for i, step in enumerate(("Step 1", "Step 2", "Step 3")):
        c.box(2 + i * 128, 28, 100, 40, step)
    c.arrow((102, 48), (130, 48))
    c.arrow((230, 48), (258, 48))

    label(104, "Single agent", "the model decides")
    c.box(2, 116, 140, 56, "Model", strong=True)
    c.box(218, 116, 140, 56, "Tools")
    c.arrow((142, 132), (218, 132))
    c.arrow((218, 156), (142, 156), dashed=True)
    c.text(180, 125, "act", size=12, fill="note")
    c.text(180, 172, "result", size=12, fill="note")

    label(208, "Multi-agent", "agents share the work")
    c.box(110, 220, 140, 40, "Agent", strong=True)
    for i, name in enumerate(("Agent", "Agent", "Agent")):
        x = 2 + i * 128
        c.box(x, 292, 100, 40, name, strong=True)
        c.arrow((180, 260), (180, 276), (x + 50, 276), (x + 50, 292))
    t = Timeline(c, 6)
    for i in range(3):
        t.glow(2 + i * 128, 28, 100, 40, i)
    for k in (0, 2):
        t.glow(2, 116, 140, 56, k)
        t.flow(k, (142, 132), (218, 132))
        t.glow(218, 116, 140, 56, k + 1)
        t.flow(k + 1, (218, 156), (142, 156))
    t.glow(110, 220, 140, 40, 0, 1)
    for i in range(3):
        x = 2 + i * 128
        t.flow(2, (180, 260), (180, 276), (x + 50, 276), (x + 50, 292))
        t.glow(x, 292, 100, 40, 3, 4)
    t.finish()


def tools(c):
    rows = (("Rules", "too many exceptions"), ("Classic ML", "signals won't fit in columns"),
            ("Deep learning", "the job is language"), ("LLM", None))
    for i, (name, why) in enumerate(rows):
        y = 4 + i * 82
        c.box(2, y, 150, 44, name, strong=name == "LLM", size=14)
        if why:
            c.arrow((77, y + 44), (77, y + 82))
            c.text(92, y + 68, why, size=12, fill="note", anchor="start")
    c.text(170, 31, "cheapest, most predictable", size=12, fill="note", anchor="start")
    c.text(170, 277, "costliest, can vary", size=12, fill="note", anchor="start")


def adapt(c):
    c.text(2, 16, "RAG: adds what the model knows", size=14, weight=700, anchor="start")
    c.box(2, 28, 100, 52, "Your\ndocuments")
    c.box(130, 28, 100, 52, "Search")
    c.box(258, 28, 100, 52, "Prompt\nto model", strong=True)
    c.arrow((102, 54), (130, 54))
    c.arrow((230, 54), (258, 54))
    c.text(2, 100, "at every question", size=12, fill="note", anchor="start")

    c.text(2, 144, "Fine-tuning: changes how it behaves", size=14, weight=700, anchor="start")
    c.box(2, 156, 100, 52, "Your\nexamples")
    c.box(130, 156, 100, 52, "Training")
    c.box(258, 156, 100, 52, "Changed\nmodel", strong=True)
    c.arrow((102, 182), (130, 182))
    c.arrow((230, 182), (258, 182))
    c.text(2, 228, "once, before anyone asks", size=12, fill="note", anchor="start")
    t = Timeline(c, 5)
    for y in (28, 156):     # both run at once, so the two can be compared
        for k, x in enumerate((2, 130, 258)):
            t.glow(x, y, 100, 52, k)
        t.flow(0, (102, y + 26), (130, y + 26))
        t.flow(1, (230, y + 26), (258, y + 26))
    t.finish()


figure(OUT, "types", 360, 336, "A workflow is fixed steps in a line. A single agent is one model that calls tools and reads the results, in a loop. In multi-agent, one agent hands work to several others.", types)
figure(OUT, "tools", 360, 298, "Start with rules. Move to classic ML when there are too many exceptions, to deep learning when the signals won't fit in columns, and to an LLM when the job is language.", tools)
figure(OUT, "adapt", 360, 236, "RAG searches your documents and puts what it finds in the prompt, at every question. Fine-tuning trains the model on your examples once, before anyone asks.", adapt)


def card(c):
    # few, large things: the list thumbnail is only about 210px wide
    c.text(80, 150, "Which agent?", size=112, weight=700, anchor="start")
    for k, label in enumerate(("Workflow", "Single", "Multi")):
        c.box(80 + k * 355, 240, 330, 220, label, strong=k == 0, size=56)


share(OUT, card)
