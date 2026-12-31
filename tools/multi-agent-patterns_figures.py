"""Figures for posts/multi-agent-patterns/. Run: uv run --with pillow python tools/multi-agent-patterns_figures.py

Diagrams only; no measured numbers. The steps in the animations are a made-up example run.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/blog-images/scripts"))
from figures import Timeline, figure, share

OUT = ROOT / "posts" / "multi-agent-patterns"


def note(c, x, y, label):
    c.text(x, y, label, size=11.5, fill="note")


def overview(c):
    def panel(i, x, y, title, line):
        c.parts.append(f'<rect x="{x}" y="{y}" width="270" height="176" rx="8" fill="none" stroke="{c.c["rule"]}"/>')
        c.text(x + 14, y + 24, f"{i}. {title}" if i else title, size=13.5, weight=700, anchor="start")
        c.text(x + 135, y + 165, line, size=11.5, fill="note")

    def b(x, y, w, label, strong=False):
        c.box(x, y, w, 34, label, strong=strong)

    panel(0, 10, 10, "One agent: start here", "one loop, its own tools")
    b(40, 76, 80, "Model", True)
    b(170, 76, 80, "Tools")
    c.arrow((120, 86), (170, 86))
    c.arrow((170, 100), (120, 100), dashed=True)

    panel(1, 290, 10, "Handoff", "one passes the job on")
    for k, label in enumerate("ABC"):
        b(305 + k * 90, 76, 60, label, k == 1)
    c.arrow((365, 93), (395, 93))
    c.arrow((455, 93), (485, 93), dashed=True)

    panel(2, 10, 190, "Orchestrator and workers", "split, work side by side, combine")
    b(90, 226, 110, "Orchestrator", True)
    for x in (30, 115, 200):
        b(x, 294, 60, "Worker")
        c.arrow((145, 260), (145, 277), (x + 30, 277), (x + 30, 294))

    panel(3, 290, 190, "Generator and verifier", "retry until no problems")
    b(305, 256, 100, "Generator")
    b(445, 256, 100, "Verifier", True)
    c.arrow((405, 266), (445, 266))
    c.arrow((445, 280), (405, 280), dashed=True)

    panel(4, 10, 370, "Group chat", "a manager picks who speaks")
    b(100, 402, 90, "Manager", True)
    for x in (30, 115, 200):
        b(x, 444, 60, "Agent")
        c.arrow((145, 436), (x + 30, 444))
    b(30, 486, 230, "Shared chat")

    panel(5, 290, 370, "Blackboard", "agents add shared facts")
    b(375, 442, 100, "Facts", True)
    b(305, 402, 80, "Agent")
    b(465, 402, 80, "Agent")
    b(385, 488, 80, "Agent")
    c.arrow((345, 436), (345, 459), (375, 459))
    c.arrow((505, 436), (505, 459), (475, 459))
    c.arrow((425, 488), (425, 476))


def handoff(c):
    xs = (20, 215, 410)
    for x, label in zip(xs, ("Triage\nreads the failure", "Code fixer\nedits the code", "Test fixer\nedits the test")):
        c.box(x, 30, 140, 60, label, strong=x == 215)
    c.arrow((160, 60), (215, 60))
    c.arrow((355, 60), (410, 60), dashed=True)
    note(c, 187, 52, "bug")
    note(c, 382, 52, "if not")
    t = Timeline(c, 4)
    t.glow(20, 30, 140, 60, 0)
    t.flow(1, (160, 60), (215, 60))
    t.glow(215, 30, 140, 60, 2)
    t.finish()


def orchestrator_boxes(c):
    c.box(195, 20, 170, 56, "Orchestrator\nsplits the job", strong=True)
    for x, label in ((20, "Worker\nreads the parser"), (195, "Worker\nreads the tests"), (370, "Worker\nreads the history")):
        c.box(x, 130, 170, 56, label)
    c.box(195, 240, 170, 56, "Orchestrator\ncombines", strong=True)
    for x in (105, 280, 455):
        c.arrow((280, 76), (280, 103), (x, 103), (x, 130))
        c.arrow((x, 186), (x, 213), (280, 213), (280, 240))


def orchestrator(c):
    orchestrator_boxes(c)
    t = Timeline(c, 5)
    t.glow(195, 20, 170, 56, 0)
    for x in (105, 280, 455):
        t.flow(1, (280, 76), (280, 103), (x, 103), (x, 130))
        t.glow(x - 85, 130, 170, 56, 2)
        t.flow(3, (x, 186), (x, 213), (280, 213), (280, 240))
    t.glow(195, 240, 170, 56, 4)
    t.finish()


def verifier(c):
    c.box(20, 30, 170, 60, "Generator\nwrites the fix")
    c.box(330, 30, 170, 60, "Verifier\nfresh context", strong=True)
    c.arrow((190, 48), (330, 48))
    c.arrow((330, 74), (190, 74), dashed=True)
    note(c, 260, 39, "the change")
    note(c, 260, 91, "problems")
    c.arrow((415, 90), (415, 130))
    note(c, 448, 114, "none")
    c.box(330, 130, 170, 40, "Done")
    t = Timeline(c, 7)
    t.glow(20, 30, 170, 60, 0, 3)
    t.flow(1, (190, 48), (330, 48))
    t.glow(330, 30, 170, 60, 2, 5)
    t.flow(2, (330, 74), (190, 74))
    t.flow(4, (190, 48), (330, 48))
    t.flow(5, (415, 90), (415, 130))
    t.glow(330, 130, 170, 40, 6)
    t.finish()


def group(c):
    c.box(195, 20, 170, 50, "Manager\npicks who speaks", strong=True)
    agents = ((20, "Coder"), (195, "Tester"), (370, "Reviewer"))
    for x, label in agents:
        c.box(x, 120, 170, 44, label)
        c.arrow((x + 85, 164), (x + 85, 210), dashed=True)
    for x in (105, 280, 455):
        c.arrow((280, 70), (280, 95), (x, 95), (x, 120))
    c.box(20, 210, 520, 40, "Shared chat: everyone reads all of it")
    t = Timeline(c, 7)
    for i, (x, _) in enumerate(agents):
        t.glow(195, 20, 170, 50, 2 * i)
        t.glow(x, 120, 170, 44, 2 * i + 1)
        t.flow(2 * i + 1, (x + 85, 164), (x + 85, 210))
    t.finish()


def blackboard(c):
    c.box(195, 110, 170, 60, "Blackboard\nshared facts", strong=True)
    spots = ((20, 20, "Log reader\nadds the error"), (370, 20, "Code searcher\nadds the cause"),
             (195, 220, "Fixer\nadds the fix"))
    for x, y, label in spots:
        c.box(x, y, 170, 56, label)
    c.arrow((190, 48), (240, 48), (240, 110))
    c.arrow((370, 48), (320, 48), (320, 110))
    c.arrow((280, 220), (280, 170))
    t = Timeline(c, 7)
    paths = (((190, 48), (240, 48), (240, 110)), ((370, 48), (320, 48), (320, 110)), ((280, 220), (280, 170)))
    for i, ((x, y, _), path) in enumerate(zip(spots, paths)):
        t.glow(x, y, 170, 56, 2 * i)
        t.flow(2 * i + 1, *path)
        t.glow(195, 110, 170, 60, 2 * i + 1)
    t.finish()


figure(OUT, "overview", 662, 640, "Six panels: one agent, then five multi-agent patterns. Handoff, orchestrator and workers, generator and verifier, group chat, and blackboard.", lambda c: c.place(0, 0, 1.16, overview))
figure(OUT, "handoff", 570, 112, "A triage agent reads the failure and passes the job to a code fixer, which can pass it on to a test fixer.", handoff)
figure(OUT, "orchestrator", 560, 312, "An orchestrator splits the job between three workers that run side by side, then combines what they found.", orchestrator)
figure(OUT, "verifier", 520, 184, "A generator writes a fix, a separate verifier returns problems, and the work is done when there are none.", verifier)
figure(OUT, "group", 560, 264, "A manager picks which agent speaks next, and every agent writes to one shared chat.", group)
figure(OUT, "blackboard", 560, 292, "Three specialists each add what they know to a shared blackboard when they are able to.", blackboard)


def separate(c):
    c.box(60, 4, 240, 44, "Web pages, files, logs")
    c.arrow((180, 48), (180, 76))
    c.text(192, 66, "may hide instructions", size=12, fill="note", anchor="start")
    c.box(60, 76, 240, 52, "Reader agent\ncan't change anything")
    c.arrow((180, 128), (180, 156))
    c.text(192, 146, "findings, treated as data", size=12, fill="note", anchor="start")
    c.box(60, 156, 240, 52, "Writer agent\nthe only one that edits", strong=True)
    c.arrow((180, 208), (180, 236))
    c.box(60, 236, 240, 44, "Your code checks each edit")
    t = Timeline(c, 5)
    t.glow(60, 4, 240, 44, 0)
    t.flow(0, (180, 48), (180, 76))
    t.glow(60, 76, 240, 52, 1)
    t.flow(1, (180, 128), (180, 156))
    t.glow(60, 156, 240, 52, 2)
    t.flow(2, (180, 208), (180, 236))
    t.glow(60, 236, 240, 44, 3)
    t.finish()


def story(c):
    c.text(2, 16, "one run id for the whole job", size=14, weight=700, anchor="start")
    c.box(100, 30, 160, 44, "Orchestrator", strong=True)
    for i, (name, sent) in enumerate((("Worker A", "task"), ("Worker B", "task"), ("Verifier", "change"))):
        x = 2 + i * 126
        c.arrow((180, 74), (180, 92), (x + 52, 92), (x + 52, 130))
        c.text(x + 58, 114, sent, size=12, fill="note", anchor="start")
        c.box(x, 130, 104, 44, name, strong=True)
    c.text(180, 200, "log each agent, its parent and what passed between", size=12, fill="note")
    t = Timeline(c, 4)
    t.glow(100, 30, 160, 44, 0)
    for i, step in enumerate((1, 1, 2)):   # the workers run side by side, then the verifier
        x = 2 + i * 126
        t.flow(step - 1, (180, 74), (180, 92), (x + 52, 92), (x + 52, 130))
        t.glow(x, 130, 104, 44, step)
    t.finish()


figure(OUT, "separate", 360, 284, "Untrusted text goes to a reader agent that can't change anything. Its findings are treated as data by a single writer agent, and your code checks each edit.", separate)
figure(OUT, "story", 360, 210, "An orchestrator starts two workers and a verifier. All share one run id, and the log records each agent, which one started it and what passed between them.", story)


def overview_narrow(c):
    """The same panels as overview, one under the other and a little larger."""
    overview(c)
    starts = [i for i, part in enumerate(c.parts) if 'width="270" height="176"' in part]
    stacked = []
    for k, (a, b) in enumerate(zip(starts, starts[1:] + [len(c.parts)])):
        x, y = (float(c.parts[a].split(f'{key}="')[1].split('"')[0]) for key in ("x", "y"))
        stacked += [f'<g transform="translate({8 - 1.2 * x:g} {8 + k * 222 - 1.2 * y:g}) scale(1.2)">', *c.parts[a:b], "</g>"]
    c.parts[:] = stacked


def handoff_narrow(c):
    for y, label in zip((10, 110, 210), ("Triage\nreads the failure", "Code fixer\nedits the code", "Test fixer\nedits the test")):
        c.box(70, y, 200, 60, label, strong=y == 110)
    c.arrow((170, 70), (170, 110))
    c.arrow((170, 170), (170, 210), dashed=True)
    c.text(182, 94, "bug", size=12, fill="note", anchor="start")
    c.text(182, 194, "if not", size=12, fill="note", anchor="start")
    t = Timeline(c, 4)
    t.glow(70, 10, 200, 60, 0)
    t.flow(1, (170, 70), (170, 110))
    t.glow(70, 110, 200, 60, 2)
    t.finish()


def fan_out(y):
    """From the box at the top, down the left side, into the box whose top is y."""
    return (70, 38), (30, 38), (30, y + 28), (70, y + 28)


def fan_in(y, end):
    """Out of the box whose top is y, down the right side, into the box whose top is end."""
    return (270, y + 28), (310, y + 28), (310, end + 28), (270, end + 28)


def orchestrator_narrow(c):
    c.box(70, 10, 200, 56, "Orchestrator\nsplits the job", strong=True)
    ys = (96, 172, 248)
    for y, label in zip(ys, ("Worker\nreads the parser", "Worker\nreads the tests", "Worker\nreads the history")):
        c.box(70, y, 200, 56, label)
    c.box(70, 338, 200, 56, "Orchestrator\ncombines", strong=True)
    for y in ys:
        c.arrow(*fan_out(y))
        c.arrow(*fan_in(y, 338))
    t = Timeline(c, 5)
    t.glow(70, 10, 200, 56, 0)
    for y in ys:
        t.flow(1, *fan_out(y))
        t.glow(70, y, 200, 56, 2)
        t.flow(3, *fan_in(y, 338))
    t.glow(70, 338, 200, 56, 4)
    t.finish()


def verifier_narrow(c):
    c.box(70, 10, 200, 60, "Generator\nwrites the fix")
    c.box(70, 120, 200, 60, "Verifier\nfresh context", strong=True)
    c.arrow((120, 70), (120, 120))
    c.arrow((220, 120), (220, 70), dashed=True)
    c.text(112, 99, "the change", size=12, fill="note", anchor="end")
    c.text(228, 99, "problems", size=12, fill="note", anchor="start")
    c.arrow((170, 180), (170, 220))
    c.text(182, 204, "none", size=12, fill="note", anchor="start")
    c.box(70, 220, 200, 40, "Done")
    t = Timeline(c, 7)
    t.glow(70, 10, 200, 60, 0, 3)
    t.flow(1, (120, 70), (120, 120))
    t.glow(70, 120, 200, 60, 2, 5)
    t.flow(2, (220, 120), (220, 70))
    t.flow(4, (120, 70), (120, 120))
    t.flow(5, (170, 180), (170, 220))
    t.glow(70, 220, 200, 40, 6)
    t.finish()


def group_narrow(c):
    c.box(70, 10, 200, 56, "Manager\npicks who speaks", strong=True)
    agents = ((96, "Coder"), (172, "Tester"), (248, "Reviewer"))
    for y, label in agents:
        c.box(70, y, 200, 56, label)
        c.arrow(*fan_out(y))
        c.arrow((270, y + 28), (310, y + 28), (310, 338), dashed=True)
    c.box(20, 338, 310, 56, "Shared chat:\neveryone reads all of it")
    t = Timeline(c, 7)
    for i, (y, _) in enumerate(agents):
        t.glow(70, 10, 200, 56, 2 * i)
        t.glow(70, y, 200, 56, 2 * i + 1)
        t.flow(2 * i + 1, (270, y + 28), (310, y + 28), (310, 338))
    t.finish()


def blackboard_narrow(c):
    spots = ((8, 10, "Log reader\nadds the error"), (182, 10, "Code searcher\nadds the cause"),
             (95, 214, "Fixer\nadds the fix"))
    c.box(70, 110, 200, 60, "Blackboard\nshared facts", strong=True)
    for x, y, label in spots:
        c.box(x, y, 150, 56, label)
    paths = (((100, 66), (100, 110)), ((240, 66), (240, 110)), ((170, 214), (170, 170)))
    for path in paths:
        c.arrow(*path)
    t = Timeline(c, 7)
    for i, ((x, y, _), path) in enumerate(zip(spots, paths)):
        t.glow(x, y, 150, 56, 2 * i)
        t.flow(2 * i + 1, *path)
        t.glow(70, 110, 200, 60, 2 * i + 1)
    t.finish()


figure(OUT, "overview.narrow", 340, 1338, "Six panels: one agent, then five multi-agent patterns. Handoff, orchestrator and workers, generator and verifier, group chat, and blackboard.", overview_narrow)
figure(OUT, "handoff.narrow", 340, 280, "A triage agent reads the failure and passes the job to a code fixer, which can pass it on to a test fixer.", handoff_narrow)
figure(OUT, "orchestrator.narrow", 340, 404, "An orchestrator splits the job between three workers that run side by side, then combines what they found.", orchestrator_narrow)
figure(OUT, "verifier.narrow", 340, 270, "A generator writes a fix, a separate verifier returns problems, and the work is done when there are none.", verifier_narrow)
figure(OUT, "group.narrow", 340, 404, "A manager picks which agent speaks next, and every agent writes to one shared chat.", group_narrow)
figure(OUT, "blackboard.narrow", 340, 280, "Three specialists each add what they know to a shared blackboard when they are able to.", blackboard_narrow)


def card(c):
    # few, large things: the list thumbnail is only about 210px wide
    c.text(80, 150, "Multi-agent", size=112, weight=700, anchor="start")
    c.box(80, 240, 330, 120, "Handoff", strong=True, size=56)
    c.box(435, 240, 330, 120, "Workers", strong=False, size=56)
    c.box(790, 240, 330, 120, "Verifier", strong=False, size=56)
    c.box(80, 380, 330, 120, "Chat", strong=False, size=56)
    c.box(435, 380, 330, 120, "Board", strong=False, size=56)


share(OUT, card)
