"""Figures for posts/single-agent-patterns/. Run: uv run --with pillow python tools/single-agent-patterns_figures.py

Diagrams only; no measured numbers. The steps in the animations are a made-up example run.

The three figures are animated with CSS inside the SVG. With reduced motion, or in a renderer
without animation, they show the finished run as a still picture.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".agents/skills/blog-images/scripts"))
from figures import Timeline, figure, share

OUT = ROOT / "posts" / "single-agent-patterns"


def chip(c, x, y, w, label, strong=False, size=11.5):
    c.rect(x, y, w, 28, "strong" if strong else "box", "accent" if strong else "rule", radius=5)
    c.text(x + w / 2, y + 18, label, size=size)


def overview(c):
    def panel(i, x, y, title, line):
        c.parts.append(f'<rect x="{x}" y="{y}" width="270" height="176" rx="8" fill="none" stroke="{c.c["rule"]}"/>')
        c.text(x + 14, y + 24, f"{i}. {title}" if i else title, size=13.5, weight=700, anchor="start")
        c.text(x + 135, y + 165, line, size=11.5, fill="note")

    def b(x, y, w, label, strong=False):
        c.box(x, y, w, 34, label, strong=strong)

    panel(0, 10, 10, "One-shot: start here", "one call, no loop")
    b(30, 80, 62, "Task")
    b(114, 80, 62, "Model", True)
    b(198, 80, 62, "Answer")
    c.arrow((92, 97), (114, 97))
    c.arrow((176, 97), (198, 97))

    panel(1, 290, 10, "ReAct", "act, look, repeat")
    b(310, 80, 90, "Model", True)
    b(450, 80, 90, "Tool")
    c.arrow((400, 90), (450, 90))
    c.arrow((450, 104), (400, 104), dashed=True)

    panel(2, 10, 194, "Plan-and-execute", "plan again if tests fail")
    b(25, 264, 68, "Plan", True)
    b(111, 264, 68, "Execute")
    b(197, 264, 68, "Test")
    c.arrow((93, 281), (111, 281))
    c.arrow((179, 281), (197, 281))
    c.arrow((231, 298), (231, 325), (59, 325), (59, 298), dashed=True)

    panel(3, 290, 194, "Reflection", "try, criticise, retry")
    b(310, 264, 90, "Worker")
    b(450, 264, 90, "Critic", True)
    c.arrow((400, 274), (450, 274))
    c.arrow((450, 288), (400, 288), dashed=True)


def react_boxes(c):
    c.box(20, 40, 170, 60, "Model\npicks an action")
    c.box(330, 40, 170, 60, "Tool\nread, edit, test", strong=True)
    c.arrow((190, 58), (330, 58))
    c.arrow((330, 84), (190, 84), dashed=True)
    c.text(260, 49, "action", size=11.5, fill="note")
    c.text(260, 101, "result", size=11.5, fill="note")
    c.arrow((105, 100), (105, 150))
    c.text(116, 130, "no action left", size=11.5, fill="note", anchor="start")
    c.box(20, 150, 170, 44, "Answer")


def react(c):
    react_boxes(c)
    t = Timeline(c, 9)
    t.glow(20, 40, 170, 60, 0, 2, 4, 6)
    t.glow(330, 40, 170, 60, 1, 3, 5)
    t.glow(20, 150, 170, 44, 7)
    for k in (1, 3, 5):
        t.flow(k, (190, 58), (330, 58))
    for k in (2, 4, 6):
        t.flow(k, (330, 84), (190, 84))
    t.flow(7, (105, 100), (105, 150))
    c.text(20, 222, "history", size=11.5, fill="note", anchor="start")
    history = ["task", "read the test", "1 test fails", "edit the code", "file saved",
               "run the tests", "all pass", "answer"]
    for i, label in enumerate(history):
        t.show(lambda: chip(c, 20 + i % 4 * 122, 232 + i // 4 * 34, 114, label, strong=i == 7), i)
    t.finish()


def plan(c):
    c.box(20, 30, 150, 60, "Planner\nwrites steps", strong=True)
    c.box(210, 30, 150, 60, "Executor\ndoes one step")
    c.box(400, 30, 120, 60, "Tests\npass?")
    c.arrow((170, 60), (210, 60))
    c.arrow((360, 60), (400, 60))
    c.arrow((460, 90), (460, 132), (95, 132), (95, 90), dashed=True)
    c.text(278, 150, "no: plan again with what was learned", size=11.5, fill="note")
    t = Timeline(c, 10)
    t.glow(20, 30, 150, 60, 0, 5)
    t.glow(210, 30, 150, 60, 1, 2, 6)
    t.glow(400, 30, 120, 60, 3, 7)
    for k in (1, 6):
        t.flow(k, (170, 60), (210, 60))
    for k in (3, 7):
        t.flow(k, (360, 60), (400, 60))
    t.flow(4, (460, 90), (460, 132), (95, 132), (95, 90))
    for label, first, last in (("plan 1: 2 steps", 0, 4), ("plan 2: 1 step", 5, 9)):
        t.show(lambda: c.text(95, 20, label, size=11.5, fill="accent"), first, last, still=first > 0)
    for label, first, last in (("fail", 3, 6), ("pass", 7, 9)):
        t.show(lambda: c.text(460, 20, label, size=11.5, fill="accent", weight=700), first, last, still=first == 7)
    c.text(20, 182, "notes", size=11.5, fill="note", anchor="start")
    for i, (label, k) in enumerate((("read the test", 1), ("edit the code", 2), ("fix empty input", 6))):
        t.show(lambda: chip(c, 20 + i * 170, 192, 160, label), k)
    t.finish()


def reflect(c):
    c.box(20, 30, 170, 60, "Worker\nmakes a fix")
    c.box(330, 30, 170, 60, "Critic\nsame model", strong=True)
    c.arrow((190, 48), (330, 48))
    c.arrow((330, 74), (190, 74), dashed=True)
    c.text(260, 39, "attempt", size=11.5, fill="note")
    c.text(260, 91, "what is wrong", size=11.5, fill="note")
    t = Timeline(c, 8)
    t.glow(20, 30, 170, 60, 0, 3)
    t.glow(330, 30, 170, 60, 2)
    for k in (1, 4):
        t.flow(k, (190, 48), (330, 48))
    t.flow(2, (330, 74), (190, 74))
    for label, first, last in (("try 1", 0, 2), ("try 2", 3, 7)):
        t.show(lambda: c.text(105, 20, label, size=11.5, fill="accent"), first, last, still=first > 0)
    for label, first, last in (("tests fail", 1, 3), ("tests pass", 4, 7)):
        t.show(lambda: c.text(415, 20, label, size=11.5, fill="accent", weight=700), first, last, still=first == 4)
    c.text(20, 126, "feedback", size=11.5, fill="note", anchor="start")
    t.show(lambda: chip(c, 90, 108, 200, "empty"), 0, 1, still=False)
    t.show(lambda: chip(c, 90, 108, 200, "fails on an empty list"), 2)
    t.finish()


figure(OUT, "overview", 662, 441, "Four panels: one-shot, a single model call, then three single-agent patterns. ReAct, plan-and-execute and reflection.", lambda c: c.place(0, 0, 1.16, overview))
figure(OUT, "react", 520, 302, "A model picks an action, a tool runs it and returns the result. This repeats until the model answers.", react)
figure(OUT, "plan", 540, 226, "A planner writes steps, an executor does them, and if tests fail the planner plans again.", plan)
figure(OUT, "reflect", 520, 142, "A worker makes a fix, a critic says what is wrong, and the worker tries again.", reflect)


def gate(c):
    c.box(90, 4, 180, 44, "Model asks for\na tool call")
    c.arrow((180, 48), (180, 72))
    c.box(90, 72, 180, 44, "Your code checks it", strong=True)
    rows = (("safe, inside\nthe project", "Run it"), ("can't be\nundone", "Ask a\nperson"), ("outside, or\na test file", "Refuse"))
    for i, (when, then) in enumerate(rows):
        x = 2 + i * 122
        c.arrow((180, 116), (180, 134), (x + 56, 134), (x + 56, 152))
        c.text(x + 56, 170, when.split("\n")[0], size=12, fill="note")
        c.text(x + 56, 186, when.split("\n")[1], size=12, fill="note")
        c.box(x, 198, 112, 48, then)
    t = Timeline(c, 5)
    t.glow(90, 4, 180, 44, 0)
    t.flow(0, (180, 48), (180, 72))
    t.glow(90, 72, 180, 44, 1)
    for i in range(3):      # run it, ask a person, refuse: one after another
        x = 2 + i * 122
        t.flow(i + 2, (180, 116), (180, 134), (x + 56, 134), (x + 56, 152))
        t.glow(x, 198, 112, 48, i + 2)
    t.finish()


def errors(c):
    c.box(2, 26, 120, 56, "Model", strong=True)
    c.box(238, 26, 120, 56, "Tool")
    c.arrow((122, 42), (238, 42))
    c.arrow((238, 68), (122, 68), dashed=True)
    c.text(180, 34, "call", size=12, fill="note")
    c.text(180, 86, "result, or the error", size=12, fill="note")
    c.arrow((62, 82), (62, 122))
    c.text(74, 108, "step, time or money limit", size=12, fill="note", anchor="start")
    c.box(2, 122, 200, 44, "Stop, and record why")
    t = Timeline(c, 6)
    for k in (0, 2):        # two trips round the loop, then the limit
        t.glow(2, 26, 120, 56, k)
        t.flow(k, (122, 42), (238, 42))
        t.glow(238, 26, 120, 56, k + 1)
        t.flow(k + 1, (238, 68), (122, 68))
    t.flow(4, (62, 82), (62, 122))
    t.glow(2, 122, 200, 44, 5)
    t.finish()


def trace(c):
    c.text(2, 16, "run 7f3a", size=14, weight=700, anchor="start")
    rows = (("1", "model", "asks to read a file"), ("1", "tool", "read_file: ok"),
            ("2", "model", "asks to edit the file"), ("2", "tool", "edit_file: ok"),
            ("3", "tool", "run_tests: 1 failed"), ("end", "", "out of steps"))
    for i, (step, who, what) in enumerate(rows):
        y = 28 + i * 36
        c.rect(2, y, 356, 30, fill="box", stroke="strong" if who == "" else "rule", radius=4)
        c.text(14, y + 20, step, size=12, fill="note", anchor="start")
        c.text(56, y + 20, who, size=12, fill="note", anchor="start")
        c.text(118, y + 20, what, size=13, anchor="start")
    t = Timeline(c, 7)
    for i in range(6):      # the lines light up in the order they are written
        t.glow(2, 28 + i * 36, 356, 30, i)
    t.finish()


figure(OUT, "gate", 360, 250, "The model asks for a tool call and your code checks it. Safe calls inside the project run, actions that can't be undone wait for a person, and anything outside the project or touching tests is refused.", gate)
figure(OUT, "errors", 360, 170, "The model calls a tool and gets back the result or the error. When the step, time or money limit is reached, stop and record why.", errors)
figure(OUT, "trace", 360, 244, "An example trace of one run: each model call and tool call is a line with its step number, and the last line says the run ran out of steps.", trace)


def overview_narrow(c):
    """The same panels as overview, one under the other and a little larger."""
    overview(c)
    starts = [i for i, part in enumerate(c.parts) if 'width="270" height="176"' in part]
    stacked = []
    for k, (a, b) in enumerate(zip(starts, starts[1:] + [len(c.parts)])):
        x, y = (float(c.parts[a].split(f'{key}="')[1].split('"')[0]) for key in ("x", "y"))
        stacked += [f'<g transform="translate({8 - 1.2 * x:g} {8 + k * 222 - 1.2 * y:g}) scale(1.2)">', *c.parts[a:b], "</g>"]
    c.parts[:] = stacked


def react_narrow(c):
    c.box(6, 40, 130, 60, "Model\npicks an action")
    c.box(204, 40, 130, 60, "Tool\nread, edit, test", strong=True)
    c.arrow((136, 58), (204, 58))
    c.arrow((204, 84), (136, 84), dashed=True)
    c.text(170, 49, "action", size=12, fill="note")
    c.text(170, 101, "result", size=12, fill="note")
    c.arrow((71, 100), (71, 150))
    c.text(82, 130, "no action left", size=12, fill="note", anchor="start")
    c.box(6, 150, 130, 44, "Answer")
    t = Timeline(c, 9)
    t.glow(6, 40, 130, 60, 0, 2, 4, 6)
    t.glow(204, 40, 130, 60, 1, 3, 5)
    t.glow(6, 150, 130, 44, 7)
    for k in (1, 3, 5):
        t.flow(k, (136, 58), (204, 58))
    for k in (2, 4, 6):
        t.flow(k, (204, 84), (136, 84))
    t.flow(7, (71, 100), (71, 150))
    c.text(6, 222, "history", size=12, fill="note", anchor="start")
    history = ["task", "read the test", "1 test fails", "edit the code", "file saved",
               "run the tests", "all pass", "answer"]
    for i, label in enumerate(history):   # read left to right, then down
        t.show(lambda: chip(c, 6 + i % 2 * 168, 232 + i // 2 * 34, 160, label, strong=i == 7, size=12), i)
    t.finish()


def plan_narrow(c):
    c.box(70, 30, 200, 56, "Planner\nwrites steps", strong=True)
    c.box(70, 116, 200, 56, "Executor\ndoes one step")
    c.box(70, 202, 200, 56, "Tests\npass?")
    c.arrow((170, 86), (170, 116))
    c.arrow((170, 172), (170, 202))
    back = ((170, 258), (170, 284), (30, 284), (30, 58), (70, 58))
    c.arrow(*back, dashed=True)
    c.text(170, 304, "no: plan again with what was learned", size=12, fill="note")
    t = Timeline(c, 10)
    t.glow(70, 30, 200, 56, 0, 5)
    t.glow(70, 116, 200, 56, 1, 2, 6)
    t.glow(70, 202, 200, 56, 3, 7)
    for k in (1, 6):
        t.flow(k, (170, 86), (170, 116))
    for k in (3, 7):
        t.flow(k, (170, 172), (170, 202))
    t.flow(4, *back)
    for label, first, last in (("plan 1: 2 steps", 0, 4), ("plan 2: 1 step", 5, 9)):
        t.show(lambda: c.text(170, 20, label, size=12, fill="accent"), first, last, still=first > 0)
    for label, first, last in (("fail", 3, 6), ("pass", 7, 9)):
        t.show(lambda: c.text(284, 235, label, size=13, fill="accent", weight=700, anchor="start"), first, last, still=first == 7)
    c.text(70, 334, "notes", size=12, fill="note", anchor="start")
    for i, (label, k) in enumerate((("read the test", 1), ("edit the code", 2), ("fix empty input", 6))):
        t.show(lambda: chip(c, 70, 344 + i * 34, 200, label, size=12), k)
    t.finish()


def reflect_narrow(c):
    c.box(70, 30, 200, 60, "Worker\nmakes a fix")
    c.box(70, 140, 200, 60, "Critic\nsame model", strong=True)
    c.arrow((120, 90), (120, 140))
    c.arrow((220, 140), (220, 90), dashed=True)
    c.text(112, 119, "attempt", size=12, fill="note", anchor="end")
    c.text(228, 119, "what is wrong", size=12, fill="note", anchor="start")
    t = Timeline(c, 8)
    t.glow(70, 30, 200, 60, 0, 3)
    t.glow(70, 140, 200, 60, 2)
    for k in (1, 4):
        t.flow(k, (120, 90), (120, 140))
    t.flow(2, (220, 140), (220, 90))
    for label, first, last in (("try 1", 0, 2), ("try 2", 3, 7)):
        t.show(lambda: c.text(170, 20, label, size=12, fill="accent"), first, last, still=first > 0)
    for label, first, last in (("tests fail", 1, 3), ("tests pass", 4, 7)):
        t.show(lambda: c.text(170, 220, label, size=12, fill="accent", weight=700), first, last, still=first == 4)
    c.text(70, 248, "feedback", size=12, fill="note", anchor="start")
    t.show(lambda: chip(c, 70, 258, 200, "empty", size=12), 0, 1, still=False)
    t.show(lambda: chip(c, 70, 258, 200, "fails on an empty list", size=12), 2)
    t.finish()


figure(OUT, "overview.narrow", 340, 894, "Four panels: one-shot, a single model call, then three single-agent patterns. ReAct, plan-and-execute and reflection.", overview_narrow)
figure(OUT, "react.narrow", 340, 368, "A model picks an action, a tool runs it and returns the result. This repeats until the model answers.", react_narrow)
figure(OUT, "plan.narrow", 340, 448, "A planner writes steps, an executor does them, and if tests fail the planner plans again.", plan_narrow)
figure(OUT, "reflect.narrow", 340, 292, "A worker makes a fix, a critic says what is wrong, and the worker tries again.", reflect_narrow)


def card(c):
    # few, large things: the list thumbnail is only about 210px wide
    c.text(80, 150, "Single-agent", size=112, weight=700, anchor="start")
    c.box(80, 240, 330, 220, "ReAct", strong=True, size=56)
    c.box(435, 240, 330, 220, "Plan", strong=False, size=56)
    c.box(790, 240, 330, 220, "Reflect", strong=False, size=56)


share(OUT, card)
