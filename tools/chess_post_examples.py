"""Draw the five example puzzles of the chess post: case-<id>.svg and case-<id>.light.svg.

Each board is the position the solver sees (after the opponent's move), from the solver's side,
with an arrow on the first move of the solution. The puzzles were picked by rule in the project's
src/report.py (results/report_examples.json).

Run:  uv run --with matplotlib --with chess python tools/chess_post_examples.py
"""

import sys
from pathlib import Path

import chess
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

sys.path.insert(0, str(Path(__file__).resolve().parent))
import chess_post_figures as base  # noqa: E402

# id: (position before the opponent's move, the opponent's move followed by the solution)
PUZZLES = {
    "GYr9p": ("r5k1/2p3b1/1p1p3p/1PnPp1p1/P3q3/8/2Q2BPP/R2B2K1 w - - 0 28", "f2c5 e4e1"),
    "copFe": ("1k4r1/1pp5/p3Q2p/3p4/8/3q2P1/P3n2P/1R3R1K b - - 1 29", "g8g6 f1f8 b8a7 f8a8 a7a8 e6c8 a8a7 c8b7"),
    "6UdaZ": ("2r2k2/5R2/8/3B3N/7n/1p5P/1r4PK/8 b - - 0 40", "f8e8 h5f6 e8d8 f7d7"),
    "nJl6s": ("6r1/1b5p/8/2P5/2P1k3/1P2pN2/6PP/5R1K w - - 2 39", "f1e1 e4d3 c5c6 b7c6 f3e5 d3d2"),
    "S9a1R": ("1r4k1/5pp1/4p2p/4P3/1p3P2/2R1B3/p5PP/1R4K1 w - - 0 29", "b1a1 b4c3 a1a2 b8b1 e3c1 b1c1"),
}
GLYPH = dict(zip("KQRBNPkqrbnp", "♔♕♖♗♘♙♚♛♜♝♞♟"))


def draw(name, fen, moves, arrow=True):
    board = chess.Board(fen)
    line = [chess.Move.from_uci(u) for u in moves.split()]
    board.push(line[0])
    flip = board.turn == chess.BLACK  # the solver sits at the bottom

    def at(square):
        file, rank = chess.square_file(square), chess.square_rank(square)
        return (7 - file, 7 - rank) if flip else (file, rank)

    fig, ax = plt.subplots(figsize=(3.6, 3.6))
    for square in chess.SQUARES:
        x, y = at(square)
        dark = (chess.square_file(square) + chess.square_rank(square)) % 2 == 0
        ax.add_patch(Rectangle((x, y), 1, 1, color=base.DARK_SQ if dark else base.LIGHT_SQ, lw=0))
    for square, piece in board.piece_map().items():
        x, y = at(square)
        ax.text(x + 0.5, y + 0.47, GLYPH[piece.symbol()], ha="center", va="center", fontsize=21,
                color=base.PIECE, zorder=3)
    start, end = at(line[1].from_square), at(line[1].to_square)
    if arrow:
        ax.annotate("", xy=(end[0] + 0.5, end[1] + 0.5), xytext=(start[0] + 0.5, start[1] + 0.5), zorder=4,
                arrowprops={"arrowstyle": "-|>", "color": base.DEFEND, "lw": 2.4, "shrinkA": 9, "shrinkB": 2,
                                "mutation_scale": 14})
    files, ranks = list("abcdefgh"), [str(i) for i in range(1, 9)]
    ax.set(xlim=(0, 8), ylim=(0, 8), aspect="equal")
    ax.set_xticks([i + 0.5 for i in range(8)], files[::-1] if flip else files)
    ax.set_yticks([i + 0.5 for i in range(8)], ranks[::-1] if flip else ranks)
    ax.tick_params(length=0, labelsize=8)
    for side in ax.spines.values():
        side.set_visible(False)
    base.save(fig, f"case-{name}" if arrow else f"case-{name}-ask")


if __name__ == "__main__":
    for theme in ("dark", "light"):
        base.use(theme)
        for name, (fen, moves) in PUZZLES.items():
            draw(name, fen, moves)
            draw(name, fen, moves, arrow=False)
