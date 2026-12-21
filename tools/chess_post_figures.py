"""Draw the charts for posts/chess-puzzle-difficulty/ (the three paper figures are copied from the project repo).

Run:  uv run --with matplotlib --with chess python tools/chess_post_figures.py
Numbers come from the results/ folder of github.com/Bhagyarsh/chess-puzzle-difficulty.
"""

from pathlib import Path

import chess
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "posts" / "chess-puzzle-difficulty"
FONT = 'font-family="DejaVu Sans, Arial, Helvetica, sans-serif"'
INK, MUTE, PALE, ACC = "#2b2b2b", "#8a8a8a", "#c4c4c4", "#0a8f6b"


def svg(name, width, height, alt, parts):
    head = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" '
            f'height="{height}" role="img" aria-label="{alt}">\n<rect width="{width}" height="{height}" fill="#ffffff"/>')
    (OUT / name).write_text("\n".join([head, *parts, "</svg>"]), encoding="utf-8")


def text(x, y, body, size=13, fill=INK, anchor="start", weight="400"):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" font-weight="{weight}" {FONT}>{body}</text>'


def bars(name, alt, rows, most, notes, label_w=250, bar_w=320, row_h=30):
    left, top = 14, 12
    width = left + label_w + bar_w + 56
    height = top + row_h * len(rows) + 20 + 16 * len(notes)
    x0 = left + label_w
    parts = [f'<line x1="{x0}" y1="{top - 4}" x2="{x0}" y2="{top + row_h * len(rows)}" stroke="#bbbbbb"/>']
    for i, (label, value, colour) in enumerate(rows):
        y = top + i * row_h
        w = max(2, value / most * bar_w)
        parts.append(text(x0 - 10, y + row_h / 2 + 4, label, anchor="end"))
        parts.append(f'<rect x="{x0}" y="{y + 5}" width="{w:.1f}" height="{row_h - 10}" fill="{colour}"/>')
        parts.append(text(round(x0 + w + 6, 1), y + row_h / 2 + 4, f"{value:.1f}", weight="700"))
    for k, note in enumerate(notes):
        parts.append(text(left, top + row_h * len(rows) + 22 + 16 * k, note, size=11.5, fill="#666666"))
    svg(name, width, height, alt, parts)


def models():
    rows = [("Always guess the average", 457.8, PALE), ("Ridge regression", 258.7, MUTE),
            ("Random forest (400k puzzles)", 225.0, MUTE), ("CatBoost", 196.5, MUTE), ("XGBoost", 189.0, MUTE),
            ("LightGBM, 63 leaves", 188.2, MUTE), ("LightGBM, 255 leaves*", 179.2, MUTE),
            ("Board network*", 172.8, INK), ("Graph network", 169.0, INK), ("Average, no graph network", 165.6, INK),
            ("Average with a graph network", 161.4, INK), ("Final average, two graph networks", 158.2, ACC)]
    bars("models.svg", "Bar chart of the average miss in rating points for each model, from 457.8 for always guessing "
         "the average down to 158.2 for the final average", rows, 460,
         ["Average miss in rating points on all test puzzles (lower is better).",
          "* also trained on puzzles with unreliable ratings."])


def removal():
    rows = [("Look-ahead removed", 1.0, MUTE), ("Tempting wrong moves removed", 8.5, MUTE),
            ("Later moves removed", 12.9, MUTE), ("Later and tempting moves removed", 21.8, MUTE),
            ("After move 1 hidden, length kept", 27.1, INK), ("After move 1 hidden", 43.7, ACC)]
    bars("removal.svg", "Bar chart of how much the average miss rises when groups of features are removed, from 1.0 "
         "for look-ahead to 43.7 for hiding everything after the first move", rows, 46,
         ["Rise in the average miss, in rating points.", "XGBoost, reliably rated test puzzles."], bar_w=300)


def by_rating():
    rows = [("Under 1200", 143.1, MUTE), ("1200 to 1599", 158.4, MUTE), ("1600 to 1999", 177.8, MUTE),
            ("2000 and up", 297.3, ACC)]
    bars("byrating.svg", "Bar chart of the average miss by puzzle rating: 143.1 under 1200, 158.4 from 1200 to 1599, "
         "177.8 from 1600 to 1999 and 297.3 for 2000 and up", rows, 320,
         ["Average miss in rating points, by the puzzle's real rating.", "XGBoost, reliably rated test puzzles."],
         label_w=130, bar_w=360)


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
    parts.append(f'<line x1="{left}" y1="150" x2="{right}" y2="150" stroke="{INK}"/>')
    for rating in range(800, 2001, 200):
        parts.append(f'<line x1="{x(rating):.1f}" y1="150" x2="{x(rating):.1f}" y2="156" stroke="{INK}"/>')
        parts.append(text(round(x(rating), 1), 172, rating, size=12, anchor="middle"))
    parts.append(f'<line x1="{x(1377):.1f}" y1="30" x2="{x(1377):.1f}" y2="150" stroke="{INK}" stroke-dasharray="4 3"/>')
    parts.append(text(round(x(1377) + 6, 1), 140, "real rating: 1377", size=12, weight="700"))
    svg("error.svg", width, height, "A rating scale from 800 to 2000 with a puzzle rated 1377. A wide grey band from 919 "
        "to 1835 shows an average miss of 458. A narrow green band from 1219 to 1535 shows an average miss of 158.", parts)


def split():
    """Ten groups of puzzles: seven to train, one to tune, one to test, one kept aside."""
    width, height, box, top = 760, 150, 54, 34
    kinds = [("train", PALE)] * 7 + [("tune", MUTE), ("test", INK), ("kept aside", ACC)]
    starts = [22 + i * 60 for i in range(7)] + [22 + 7 * 60 + 30 + k * 112 for k in range(3)]
    parts = []
    for i, (_, colour) in enumerate(kinds):
        parts.append(f'<rect x="{starts[i]}" y="{top}" width="{box}" height="{box}" fill="{colour}"/>')
        parts.append(text(starts[i] + box / 2, top + box / 2 + 5, i, size=14, anchor="middle",
                          fill=INK if colour == PALE else "#ffffff", weight="700"))

    def label(first, last, body, sub):
        a, b = starts[first], starts[last] + box
        parts.append(f'<line x1="{a}" y1="{top + box + 8}" x2="{b}" y2="{top + box + 8}" stroke="{INK}"/>')
        parts.append(text((a + b) / 2, top + box + 26, body, size=12.5, anchor="middle", weight="700"))
        parts.append(text((a + b) / 2, top + box + 42, sub, size=11.5, anchor="middle", fill="#666666"))

    label(0, 6, "Train", "up to 4.4 million puzzles")
    label(7, 7, "Tune", "pick settings")
    label(8, 8, "Test", "622,233 puzzles")
    label(9, 9, "Kept aside", "used once")
    parts.append(text(22, 20, "All puzzles, in ten groups. Puzzles from the same game always share a group.", size=12.5))
    svg("split.svg", width, height, "Ten numbered boxes. Groups 0 to 6 are for training, group 7 for tuning, group 8 "
        "for testing and group 9 is kept aside and used once.", parts)


def links():
    """The example position with the links a graph network gets: who attacks whom, who defends whom."""
    board = chess.Board("8/p4p2/r4nkp/8/P2Q1R2/6P1/q5PK/8 w - - 0 1")
    glyph = dict(zip("KQRBNPkqrbnp", "♔♕♖♗♘♙♚♛♜♝♞♟"))
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "svg.fonttype": "path"})
    fig, ax = plt.subplots(figsize=(4.3, 4.3))
    for file in range(8):
        for rank in range(8):
            if (file + rank) % 2 == 0:
                ax.add_patch(Rectangle((file, rank), 1, 1, color="0.88", lw=0))
    centre = lambda sq: (chess.square_file(sq) + 0.5, chess.square_rank(sq) + 0.5)  # noqa: E731
    counts = {"attack": 0, "defend": 0}
    for square, piece in board.piece_map().items():
        for target in board.attacks(square):
            other = board.piece_at(target)
            if other is None:
                continue
            kind = "defend" if other.color == piece.color else "attack"
            counts[kind] += 1
            (x1, y1), (x2, y2) = centre(square), centre(target)
            ax.annotate("", xy=(x2, y2), xytext=(x1, y1), zorder=2, arrowprops={
                "arrowstyle": "-|>", "lw": 1.5, "shrinkA": 11, "shrinkB": 11,
                "color": "#c0392b" if kind == "attack" else ACC,
                "linestyle": "-" if kind == "attack" else (0, (3, 2))})
    for square, piece in board.piece_map().items():
        px, py = centre(square)
        ax.text(px, py - 0.03, glyph[piece.symbol()], ha="center", va="center", fontsize=24, zorder=3)
    ax.add_patch(Rectangle((0, 0), 8, 8, fill=False, lw=0.8))
    ax.set(xlim=(0, 8), ylim=(0, 8), aspect="equal")
    ax.set_xticks([i + 0.5 for i in range(8)], list("abcdefgh"))
    ax.set_yticks([i + 0.5 for i in range(8)], [str(i) for i in range(1, 9)])
    ax.tick_params(length=0)
    for side in ax.spines.values():
        side.set_visible(False)
    fig.savefig(OUT / "links.svg", bbox_inches="tight", pad_inches=0.05, facecolor="white")
    plt.close(fig)
    print("links drawn:", counts)


if __name__ == "__main__":
    models(), removal(), by_rating(), error_line(), split(), links()
