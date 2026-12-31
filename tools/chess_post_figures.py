"""Draw every figure for posts/chess-puzzle-difficulty/, in the site's dark colours on a transparent background.

Run:  uv run --with matplotlib --with chess python tools/chess_post_figures.py
Numbers come from the results/ folder of github.com/Bhagyarsh/chess-puzzle-difficulty.
"""

from pathlib import Path

import chess
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Rectangle  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "posts" / "chess-puzzle-difficulty"
FONT = 'font-family="DejaVu Sans, Arial, Helvetica, sans-serif"'
LIGHT_SQ, DARK_SQ, PIECE = "#DAD8D0", "#A3A199", "#111111"   # the board is a light board in both themes
ATTACK, DEFEND = "#B5301F", "#0B6B50"

# Every figure is drawn twice: name.svg for the dark theme and name.light.svg for the light one.
PALETTES = {
    #          text       mid grey   dim grey   accent     strong bar notes      rules      box        strong box
    "dark":  ("#E8E6E1", "#8A8983", "#55554F", "#00C896", "#C9C7C0", "#9A9993", "#4A4A46", "#1F1F1D", "#0F3D31"),
    "light": ("#1E1E1C", "#8F8E87", "#C2C0B8", "#008F6B", "#4A4944", "#5F5E58", "#B9B7AF", "#FFFFFF", "#CDEBE0"),
}
SUFFIX = ""


def use(theme):
    global INK, MUTE, PALE, ACC, SOFT, NOTE, RULE, BOX, STRONG_BOX, SUFFIX, LIGHT_SQ, DARK_SQ
    # on the light card the board needs whiter light squares to stand out
    LIGHT_SQ, DARK_SQ = ("#DAD8D0", "#A3A199") if theme == "dark" else ("#FFFFFF", "#B4B1A6")
    INK, MUTE, PALE, ACC, SOFT, NOTE, RULE, BOX, STRONG_BOX = PALETTES[theme]
    SUFFIX = "" if theme == "dark" else ".light"
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "svg.fonttype": "path", "text.color": INK,
                         "axes.labelcolor": INK, "axes.edgecolor": MUTE, "xtick.color": INK, "ytick.color": INK})


def on(colour):
    """Black or white text, whichever reads better on this fill."""
    r, g, b = (int(colour[i:i + 2], 16) for i in (1, 3, 5))
    return "#111111" if 0.299 * r + 0.587 * g + 0.114 * b > 140 else "#FFFFFF"


def svg(name, width, height, alt, parts):
    head = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" '
            f'height="{height}" role="img" aria-label="{alt}">')
    (OUT / name.replace(".svg", SUFFIX + ".svg")).write_text("\n".join([head, *parts, "</svg>"]), encoding="utf-8")


def text(x, y, body, size=13, fill=None, anchor="start", weight="400"):
    fill = fill or INK
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" font-weight="{weight}" {FONT}>{body}</text>'


def bars(name, alt, rows, most, notes, label_w=250, bar_w=320, row_h=30):
    left, top = 14, 12
    width = left + label_w + bar_w + 56
    height = top + row_h * len(rows) + 20 + 16 * len(notes)
    x0 = left + label_w
    parts = [f'<line x1="{x0}" y1="{top - 4}" x2="{x0}" y2="{top + row_h * len(rows)}" stroke="{RULE}"/>']
    for i, (label, value, colour) in enumerate(rows):
        y = top + i * row_h
        w = max(2, value / most * bar_w)
        parts.append(text(x0 - 10, y + row_h / 2 + 4, label, anchor="end"))
        parts.append(f'<rect x="{x0}" y="{y + 5}" width="{w:.1f}" height="{row_h - 10}" fill="{colour}"/>')
        parts.append(text(round(x0 + w + 6, 1), y + row_h / 2 + 4, f"{value:.1f}", weight="700"))
    for k, note in enumerate(notes):
        parts.append(text(left, top + row_h * len(rows) + 22 + 16 * k, note, size=11.5, fill=NOTE))
    svg(name, width, height, alt, parts)


def models():
    rows = [("Always guess the average", 457.8, PALE), ("Ridge regression", 258.7, MUTE),
            ("Random forest (400k puzzles)", 225.0, MUTE), ("CatBoost", 196.5, MUTE), ("XGBoost", 189.0, MUTE),
            ("LightGBM, 63 leaves", 188.2, MUTE), ("LightGBM, 255 leaves*", 179.2, MUTE),
            ("Board network*", 172.8, SOFT), ("Graph network", 169.0, SOFT), ("Average, no graph network", 165.6, SOFT),
            ("Average with a graph network", 161.4, SOFT), ("Final average, two graph networks", 158.2, ACC)]
    bars("models.svg", "Bar chart of the average miss in rating points for each model, from 457.8 for always guessing "
         "the average down to 158.2 for the final average", rows, 460,
         ["Average miss in rating points on all test puzzles (lower is better).",
          "* also trained on puzzles with unreliable ratings."])
    bars_narrow("models.narrow.svg", "Average miss in rating points for each model.", rows, 460,
                ["Average miss in rating points on all test", "puzzles (lower is better).",
                 "* also trained on puzzles with unreliable ratings."])


def removal():
    rows = [("Look-ahead removed", 1.0, MUTE), ("Tempting wrong moves removed", 8.5, MUTE),
            ("Later moves removed", 12.9, MUTE), ("Later and tempting moves removed", 21.8, MUTE),
            ("After move 1 hidden, length kept", 27.1, SOFT), ("After move 1 hidden", 43.7, ACC)]
    bars("removal.svg", "Bar chart of how much the average miss rises when groups of features are removed, from 1.0 "
         "for look-ahead to 43.7 for hiding everything after the first move", rows, 46,
         ["Rise in the average miss, in rating points.", "XGBoost, reliably rated test puzzles."], bar_w=300)
    bars_narrow("removal.narrow.svg", "Rise in the average miss when groups of features are removed.", rows, 46,
                ["Rise in the average miss, in rating points.", "XGBoost, reliably rated test puzzles."])


def by_rating():
    rows = [("Under 1200", 143.1, MUTE), ("1200 to 1599", 158.4, MUTE), ("1600 to 1999", 177.8, MUTE),
            ("2000 and up", 297.3, "#D9A441")]
    bars("byrating.svg", "Bar chart of the average miss by puzzle rating: 143.1 under 1200, 158.4 from 1200 to 1599, "
         "177.8 from 1600 to 1999 and 297.3 for 2000 and up", rows, 320,
         ["Average miss in rating points, by the puzzle's real rating.", "XGBoost, reliably rated test puzzles."],
         label_w=130, bar_w=360)
    bars_narrow("byrating.narrow.svg", "Average miss by the puzzle's real rating.", rows, 320,
                ["Average miss in rating points, by the", "puzzle's real rating.", "XGBoost, reliably rated test puzzles."])


def error_line():
    """What an average miss of 158 or 458 looks like around a puzzle rated 1377."""
    width, height, left, right = 640, 190, 30, 610
    low, high = 800, 2000

    def x(rating):
        return left + (rating - low) / (high - low) * (right - left)

    parts = []
    for y, half, colour, label in ((46, 458, PALE, "Always guessing the average: off by 458 on average"),
                                   (100, 158, ACC, "The final model: off by 158 on average")):
        parts.append(text(x(1377 - half), y - 8, label, size=12.5))
        parts.append(f'<rect x="{x(1377 - half):.1f}" y="{y}" width="{x(1377 + half) - x(1377 - half):.1f}" height="16" fill="{colour}"/>')
    parts.append(f'<line x1="{left}" y1="150" x2="{right}" y2="150" stroke="{MUTE}"/>')
    for rating in range(800, 2001, 200):
        parts.append(f'<line x1="{x(rating):.1f}" y1="150" x2="{x(rating):.1f}" y2="156" stroke="{MUTE}"/>')
        parts.append(text(round(x(rating), 1), 172, rating, size=12, anchor="middle"))
    parts.append(f'<line x1="{x(1377):.1f}" y1="30" x2="{x(1377):.1f}" y2="150" stroke="{MUTE}" stroke-dasharray="4 3"/>')
    parts.append(text(round(x(1377) + 6, 1), 140, "real rating: 1377", size=12, weight="700"))
    svg("error.svg", width, height, "A rating scale from 800 to 2000 with a puzzle rated 1377. A wide grey band from 919 "
        "to 1835 shows an average miss of 458. A narrow green band from 1219 to 1535 shows an average miss of 158.", parts)


def split():
    """Ten groups of puzzles: seven to train, one to tune, one to test, one kept aside."""
    width, height, box, top = 760, 150, 54, 34
    kinds = [("train", PALE)] * 7 + [("tune", MUTE), ("test", SOFT), ("kept aside", ACC)]
    starts = [22 + i * 60 for i in range(7)] + [22 + 7 * 60 + 30 + k * 112 for k in range(3)]
    parts = []
    for i, (_, colour) in enumerate(kinds):
        parts.append(f'<rect x="{starts[i]}" y="{top}" width="{box}" height="{box}" fill="{colour}"/>')
        parts.append(text(starts[i] + box / 2, top + box / 2 + 5, i, size=14, anchor="middle",
                          fill=on(colour), weight="700"))

    def label(first, last, body, sub):
        a, b = starts[first], starts[last] + box
        parts.append(f'<line x1="{a}" y1="{top + box + 8}" x2="{b}" y2="{top + box + 8}" stroke="{MUTE}"/>')
        parts.append(text((a + b) / 2, top + box + 26, body, size=12.5, anchor="middle", weight="700"))
        parts.append(text((a + b) / 2, top + box + 42, sub, size=11.5, anchor="middle", fill=NOTE))

    label(0, 6, "Train", "up to 4.4 million puzzles")
    label(7, 7, "Tune", "pick settings")
    label(8, 8, "Test", "622,233 puzzles")
    label(9, 9, "Kept aside", "used once")
    parts.append(text(22, 20, "All puzzles, in ten groups. Puzzles from the same game always share a group.", size=12.5))
    svg("split.svg", width, height, "Ten numbered boxes. Groups 0 to 6 are for training, group 7 for tuning, group 8 "
        "for testing and group 9 is kept aside and used once.", parts)


def top_features():
    """The ten features LightGBM gained most from (results/features4_importance.csv), scaled so the top one is 100."""
    gain = [("Most replies the opponent ever has", "later_max_replies", 106.74), ("Quiet moves in the solution", "line_quiet", 84.39),
            ("Kinds of piece the solver moves", "later_pieces_used", 44.53), ("Checks that don't lose material", "swap_safe_checks", 24.81),
            ("What move 2 wins or loses", "later_m2_swap", 24.06), ("Ends in checkmate?", "ends_in_mate", 19.55),
            ("Length of the solution", "solver_moves", 17.42), ("Checks available at the start", "legal_checks", 17.17),
            ("Other checks available at move 2", "later_m2_other_checks", 17.14), ("Best capture that isn't the answer", "swap_best_other", 13.83)]
    left, top, label_w, bar_w, row_h = 14, 12, 268, 250, 40
    width, height = left + label_w + bar_w + 50, top + row_h * len(gain) + 44
    x0 = left + label_w
    parts = [f'<line x1="{x0}" y1="{top - 4}" x2="{x0}" y2="{top + row_h * len(gain)}" stroke="{RULE}"/>']
    for i, (label, name, value) in enumerate(gain):
        y, score = top + i * row_h, value / gain[0][2] * 100
        parts.append(text(x0 - 10, y + 17, label, anchor="end"))
        parts.append(f'<text x="{x0 - 10}" y="{y + 32}" font-size="11" fill="{NOTE}" text-anchor="end" '
                     f'font-family="DejaVu Sans Mono, Menlo, Consolas, monospace">{name}</text>')
        parts.append(f'<rect x="{x0}" y="{y + 8}" width="{score / 100 * bar_w:.1f}" height="{row_h - 16}" fill="{ACC if i == 0 else MUTE}"/>')
        parts.append(text(round(x0 + score / 100 * bar_w + 6, 1), y + 25, f"{score:.0f}", weight="700"))
    parts.append(text(left, height - 26, "How much one tree model (LightGBM) gained from each number. The top one is set to 100.", size=11.5, fill=NOTE))
    parts.append(text(left, height - 10, "The grey names are the names in the code.", size=11.5, fill=NOTE))
    svg("features.svg", width, height, "Bar chart of the ten most useful numbers: most replies the opponent ever has 100, quiet moves "
        "in the solution 79, kinds of piece the solver moves 42, checks that don't lose material 23, what move 2 wins or loses 23, "
        "ends in checkmate 18, length of the solution 16, checks available at the start 16, other checks available at move 2 16, "
        "best capture that isn't the answer 13.", parts)
    bars_narrow("features.narrow.svg", "The ten most useful numbers, the top one set to 100.",
                [(label, round(value / gain[0][2] * 100), ACC if i == 0 else MUTE) for i, (label, _, value) in enumerate(gain)],
                100, ["How much one tree model (LightGBM) gained", "from each number. The top one is set to 100."])


# ---- phone versions (name.narrow.svg): the same numbers, 340 wide, labels above the bars ----

def bars_narrow(name, alt, rows, most, notes, row_h=40):
    top, bar_w = 6, 282
    height = top + row_h * len(rows) + 16 + 17 * len(notes)
    parts = []
    for i, (label, value, colour) in enumerate(rows):
        y = top + i * row_h
        w = max(2, value / most * bar_w)
        parts.append(text(4, y + 14, label))
        parts.append(f'<rect x="4" y="{y + 20}" width="{w:.1f}" height="13" fill="{colour}"/>')
        parts.append(text(round(w + 10, 1), y + 31, f"{value:.1f}" if isinstance(value, float) else value, weight="700"))
    for k, note in enumerate(notes):
        parts.append(text(4, top + row_h * len(rows) + 18 + 17 * k, note, size=12, fill=NOTE))
    svg(name, 340, height, alt, parts)


def error_line_narrow():
    left, right = 16, 324

    def x(rating):
        return left + (rating - 800) / 1200 * (right - left)

    parts = []
    for y, half, colour, label in ((30, 458, PALE, "Guessing the average: off by 458"),
                                   (86, 158, ACC, "The final model: off by 158")):
        parts.append(text(4, y - 8, label))
        parts.append(f'<rect x="{x(1377 - half):.1f}" y="{y}" width="{x(1377 + half) - x(1377 - half):.1f}" height="18" fill="{colour}"/>')
    parts.append(f'<line x1="{left}" y1="142" x2="{right}" y2="142" stroke="{MUTE}"/>')
    for rating in range(800, 2001, 300):
        parts.append(f'<line x1="{x(rating):.1f}" y1="142" x2="{x(rating):.1f}" y2="148" stroke="{MUTE}"/>')
        parts.append(text(round(x(rating), 1), 164, rating, size=12, anchor="middle"))
    for y1, y2 in ((26, 52), (82, 142)):   # broken around the label it would cross
        parts.append(f'<line x1="{x(1377):.1f}" y1="{y1}" x2="{x(1377):.1f}" y2="{y2}" stroke="{MUTE}" stroke-dasharray="4 3"/>')
    parts.append(text(round(x(1377) + 6, 1), 132, "real rating: 1377", size=12, weight="700"))
    svg("error.narrow.svg", 340, 172, "A puzzle rated 1377, with the average miss drawn around it.", parts)


def split_narrow():
    """The ten groups as rows, so every label has room."""
    parts = [text(4, 16, "All puzzles, in ten groups.", weight="700"),
             text(4, 34, "Puzzles from the same game share a group.", size=12, fill=NOTE)]

    def box(x, y, n, colour):
        parts.append(f'<rect x="{x}" y="{y}" width="42" height="42" fill="{colour}"/>')
        parts.append(text(x + 21, y + 26, n, size=14, anchor="middle", fill=on(colour), weight="700"))

    for i in range(7):
        box(4 + i * 47, 48, i, PALE)
    parts.append(text(4, 110, "Train: up to 4.4 million puzzles", weight="700"))
    for k, (colour, label) in enumerate(((MUTE, "Tune: pick settings"), (SOFT, "Test: 622,233 puzzles"),
                                         (ACC, "Kept aside: used once"))):
        box(4, 124 + k * 50, 7 + k, colour)
        parts.append(text(58, 150 + k * 50, label, weight="700"))
    svg("split.narrow.svg", 340, 268, "Groups 0 to 6 are for training, 7 for tuning, 8 for testing and 9 is kept aside.", parts)


def share_image():
    """og.png: the picture shown when the post is shared (1200x630), and og.light.png: the same for lists
    in the light theme. Needs rsvg-convert."""
    import subprocess
    import tempfile
    rows = [("Always guess the average", 457.8, PALE), ("Boosted trees", 188.2, MUTE), ("Graph network", 169.0, SOFT),
            ("Final model", 158.2, ACC)]
    parts = [f'<rect width="1200" height="630" fill="{"#FAFAF7" if SUFFIX else "#0E0E0D"}"/>',
             text(80, 140, "Predicting chess puzzle difficulty", size=56, weight="700"),
             text(80, 215, "from 6.2 million Lichess puzzles", size=56, weight="700")]
    for i, (label, value, colour) in enumerate(rows):
        y = 300 + i * 56
        parts.append(text(80, y + 26, label, size=24, fill=NOTE))
        parts.append(f'<rect x="420" y="{y}" width="{value / 457.8 * 560:.0f}" height="36" fill="{colour}"/>')
        parts.append(text(420 + value / 457.8 * 560 + 14, y + 27, f"{value:.0f}", size=26, weight="700"))
    parts.append(text(80, 580, "bhagyarsh.com", size=26, fill=ACC))
    parts.append(text(1120, 580, "average miss, in rating points", size=22, fill=NOTE, anchor="end"))
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "og.svg"
        source.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 630" width="1200" height="630">'
                          + "\n".join(parts) + "</svg>", encoding="utf-8")
        subprocess.run(["rsvg-convert", "-w", "1200", "-h", "630", str(source), "-o", str(OUT / f"og{SUFFIX}.png")], check=True)
    # a small copy for the lists on the site
    from PIL import Image
    Image.open(OUT / f"og{SUFFIX}.png").convert("RGB").resize((640, 336), Image.LANCZOS).save(OUT / f"thumb{SUFFIX}.webp", quality=85, method=6)


def draw_board(ax, placement):
    glyph = dict(zip("KQRBNPkqrbnp", "♔♕♖♗♘♙♚♛♜♝♞♟"))
    for file in range(8):
        for rank in range(8):
            ax.add_patch(Rectangle((file, rank), 1, 1, color=DARK_SQ if (file + rank) % 2 == 0 else LIGHT_SQ, lw=0))
    for row, line in enumerate(placement.split("/")):
        file = 0
        for char in line:
            if char.isdigit():
                file += int(char)
            else:
                ax.text(file + 0.5, 7 - row + 0.47, glyph[char], ha="center", va="center", fontsize=25,
                        color=PIECE, zorder=3)
                file += 1
    ax.add_patch(Rectangle((0, 0), 8, 8, fill=False, ec=DARK_SQ, lw=1, zorder=4))
    ax.set(xlim=(0, 8), ylim=(0, 8), aspect="equal")
    ax.set_xticks([i + 0.5 for i in range(8)], list("abcdefgh"))
    ax.set_yticks([i + 0.5 for i in range(8)], [str(i) for i in range(1, 9)])
    ax.tick_params(length=0)
    for side in ax.spines.values():
        side.set_visible(False)


def save(fig, name):
    fig.savefig(OUT / f"{name}{SUFFIX}.svg", bbox_inches="tight", pad_inches=0.05, transparent=True)
    plt.close(fig)


PLACEMENT = "8/p4p2/r4nkp/8/P2Q1R2/6P1/q5PK/8"  # Lichess puzzle 0KIHp: 1. Qd3+ Kg7 2. Qxa6


def example():
    fig, ax = plt.subplots(figsize=(4.3, 4.3))
    draw_board(ax, PLACEMENT)
    queen, target, king, rook = (3.5, 3.5), (3.5, 2.5), (6.5, 5.5), (0.5, 5.5)
    ax.annotate("", xy=target, xytext=queen, zorder=2,
                arrowprops={"arrowstyle": "-|>", "color": ATTACK, "lw": 2.2, "shrinkA": 12, "shrinkB": 0})
    for end in (king, rook):
        short = [target[i] + (end[i] - target[i]) * 0.8 for i in (0, 1)]
        ax.plot([target[0], short[0]], [target[1], short[1]], ls=(0, (3, 2)), color=ATTACK, lw=1.9, zorder=2)
    save(fig, "example")


def links():
    """The example position with the links a graph network gets: who attacks whom, who defends whom."""
    board = chess.Board(PLACEMENT + " w - - 0 1")
    fig, ax = plt.subplots(figsize=(4.3, 4.3))
    draw_board(ax, PLACEMENT)
    centre = lambda sq: (chess.square_file(sq) + 0.5, chess.square_rank(sq) + 0.5)  # noqa: E731
    for square, piece in board.piece_map().items():
        for target in board.attacks(square):
            other = board.piece_at(target)
            if other is None:
                continue
            attack = other.color != piece.color
            ax.annotate("", xy=centre(target), xytext=centre(square), zorder=2, arrowprops={
                "arrowstyle": "-|>", "lw": 1.6, "shrinkA": 12, "shrinkB": 12,
                "color": ATTACK if attack else DEFEND, "linestyle": "-" if attack else (0, (3, 2))})
    save(fig, "links")


def method(name="method", size=(5.6, 4.6), font=10):
    fig, ax = plt.subplots(figsize=size)
    if size[0] < 4:   # phone: use the whole width for the boxes
        fig.subplots_adjust(0, 0, 1, 1)
    ax.set(xlim=(0, 100), ylim=(0, 84))
    ax.axis("off")

    def box(x, y, w, h, label, strong=False):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.5",
                                    fc=STRONG_BOX if strong else BOX, ec=ACC if strong else MUTE, lw=1))
        ax.text(x + w / 2, y + h / 2, label, ha="center", va="center", fontsize=font, linespacing=1.3)

    def path(points, head=True):
        xs, ys = zip(*points)
        ax.plot(xs[:-1] if head else xs, ys[:-1] if head else ys, color=MUTE, lw=1)
        if head:
            ax.annotate("", xy=points[-1], xytext=points[-2], arrowprops={
                "arrowstyle": "-|>", "color": MUTE, "lw": 1, "shrinkA": 0, "shrinkB": 0, "mutation_scale": 9})

    box(14, 75, 72, 8, "Puzzle: position and solution moves")
    box(10, 55, 36, 11, "202 numbers\n(my own code)")
    box(58, 55, 36, 11, "Board and moves\n(plus the numbers)")
    box(0, 30, 23, 12, "LightGBM\ntrees, 0.06")
    box(25.7, 30, 23, 12, "Five plain\nnets, 0.08")
    box(51.3, 30, 23, 12, "Two board\nnets, 0.26")
    box(77, 30, 23, 12, "Two graph\nnets, 0.60")
    box(27, 13, 46, 8, "Weighted average", strong=True)
    box(33, 0, 34, 7, "Predicted rating")
    path([(50, 75), (50, 71), (28, 71), (28, 66)])
    path([(50, 71), (76, 71), (76, 66)])
    path([(28, 55), (28, 49), (11.5, 49), (11.5, 42)])
    path([(28, 49), (37.2, 49), (37.2, 42)])
    path([(76, 55), (76, 49), (62.8, 49), (62.8, 42)])
    path([(76, 49), (88.5, 49), (88.5, 42)])
    path([(11.5, 30), (11.5, 26), (88.5, 26), (88.5, 30)], head=False)
    path([(37.2, 30), (37.2, 26)], head=False)
    path([(62.8, 30), (62.8, 26)], head=False)
    path([(50, 26), (50, 21)])
    path([(50, 13), (50, 7)])
    save(fig, name)


def lengths(name="lengths", size=(6.2, 3.6)):
    hidden, tempting = [1.0, 24.0, 39.7, 41.4], [9.1, 9.6, 7.7, 3.3]
    fig, ax = plt.subplots(figsize=size)
    for offset, values, colour, label in ((-0.2, hidden, ACC, "Later moves hidden, length kept"),
                                          (0.2, tempting, MUTE, "Tempting wrong moves hidden")):
        drawn = ax.bar([i + offset for i in range(4)], values, 0.38, color=colour, label=label)
        ax.bar_label(drawn, fmt="+%.1f", fontsize=9.5, padding=2)
    ax.set_xticks(range(4), ["1", "2", "3", "4 or more"])
    ax.set_xlabel("Moves the solver has to find")
    ax.set_ylabel("Rise in the average miss")
    ax.set_ylim(0, 60)
    ax.legend(frameon=False, loc="upper left")
    ax.spines[["top", "right"]].set_visible(False)
    save(fig, name)


if __name__ == "__main__":
    for theme in ("dark", "light"):
        use(theme)
        models(), removal(), by_rating(), error_line(), split(), top_features(), example(), links(), method(), lengths()
        error_line_narrow(), split_narrow()
        method("method.narrow", (3.55, 4.0), 8.7), lengths("lengths.narrow", (3.6, 3.6))
    for theme in ("dark", "light"):
        use(theme)
        share_image()
