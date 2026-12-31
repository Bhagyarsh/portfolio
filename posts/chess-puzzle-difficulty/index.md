---
title: Predicting chess puzzle difficulty from 6.2 million Lichess puzzles
date: 2026-12-21
tags: chess, machine learning, python
math: true
seo_title: Predicting chess puzzle difficulty from 6.2M Lichess puzzles
seo_description: Can a model rate a Lichess puzzle before anyone plays it? Guessing the average misses by 458 rating points; my best model misses by 158.
description: I trained models to guess a Lichess puzzle's rating just by looking at the puzzle. Always guessing the average misses by 458 rating points. My best model misses by 158. Here is how it works, what it taught me about puzzles, and where it still fails.
---

Every puzzle on Lichess has a rating, just like a player does.[^glicko] A 900 puzzle is a warm-up. A 2400 puzzle can eat your whole evening.

Lichess doesn't decide that number by looking at the puzzle. It waits for people to try it. Each time someone solves the puzzle, its rating drops a little. Each time someone fails, it goes up. After enough attempts the number settles.

That means a brand-new puzzle has no rating you can trust. So I asked a simple question: **can a model look at a puzzle and guess its rating before anyone has played it?**

The short answer is yes, roughly. If you always guess the average rating, you miss by about 458 points. My best model misses by about 158.

<p class="skips">Skip to: <a href="#five-puzzles-five-guesses">five real puzzles</a> · <a href="#what-makes-a-puzzle-hard">what makes a puzzle hard</a></p>

<figure class="fig"><div class="plate"><img class="wide" src="error.svg" width="640" height="190" alt="A rating scale from 800 to 2000 with a puzzle rated 1377. A wide grey band from 919 to 1835 shows an average miss of 458. A narrow green band from 1219 to 1535 shows an average miss of 158." loading="lazy"></div><figcaption>What those two numbers look like for a puzzle rated 1377. These are average misses, so some guesses land closer and some further away.</figcaption></figure>

158 points is still a real gap. It is the difference between a puzzle that feels comfortable and one that makes you think. But it is close enough to sort new puzzles into easy, medium and hard. I check that claim further down.

People find this hard too. In a 2014 study by Hristova, Guid and Bratko, 12 strong players ranked 12 chess puzzles by difficulty.[^hristova] They often got the order wrong, and the stronger players did no better. It is a small study, so take it as a hint. I read about it in [NDpatzer's article](https://lichess.org/@/NDpatzer/blog/science-of-chess-can-you-tell-an-easy-puzzle-from-a-tough-one/Yc5V0Qta).

## What the model gets to see

The model gets two things: the position, and the moves that solve it. Here is one puzzle from the data.

<figure class="fig"><div class="plate"><img src="example.svg" width="340" height="345" alt="A chess position. White: king h2, queen d4, rook f4, pawns a4, g2 and g3. Black: king g6, queen a2, rook a6, knight f6, pawns a7, f7 and h6. Dashed lines run from d3 to the black king and the black rook." loading="lazy"></div><figcaption>Lichess puzzle 0KIHp, rated 1377. White plays 1. Qd3+, which checks the king and attacks the rook at the same time (dashed lines). After 1&hellip;Kg7, White takes the rook with 2. Qxa6.</figcaption></figure>

The puzzles come from the [Lichess open puzzle database](https://database.lichess.org/#puzzles), which is free to use. It has about 6.2 million of them.

Lichess also tags puzzles with themes like "fork" or "pin". I left those tags out on purpose. I wanted the model to judge difficulty from the board position and the solution moves alone, without leaning on labels that come from somewhere else.

## Keeping the test honest

A model can look good just by memorising. To check that it really learned something, you test it on puzzles it has never seen.

I split the puzzles into ten groups. Seven are for training. One is for tuning, which means picking settings. One is the test. The last one I locked away and used a single time, right at the end.

<figure class="fig"><div class="plate"><img class="wide" src="split.svg" width="760" height="150" alt="Ten numbered boxes. Groups 0 to 6 are for training, group 7 for tuning, group 8 for testing and group 9 is kept aside and used once." loading="lazy"></div><figcaption>How the puzzles were divided. The group kept aside has 622,647 puzzles.</figcaption></figure>

One detail matters here. Several puzzles can come from the same game, and they look alike. If one went into training and its sibling into the test, the model would get an unfair hint. So puzzles from the same game always stay in the same group.

When I say a model "misses by 158", I mean this: take every test puzzle, measure how far the guess is from the real rating, and average those distances. The usual name for it is mean absolute error, or MAE.[^mae]

## Step 1: describe the puzzle with numbers

Most models can't read a chess board directly. So first I turned each puzzle into 202 numbers, using the [python-chess](https://github.com/niklasf/python-chess) library. Each number answers a small question about the puzzle. In the code they are called features, and they come in seven groups:

| Group | How many | What it asks |
|---|---|---|
| Basics | 36 | How long is the solution? Which piece moves, and which way? How many checks and captures are available? |
| Captures and safety | 30 | Which pieces are undefended? Are there other good captures? What is attacked around each king? |
| Tactic spotters | 20 | Is there a fork, a pin, a skewer, a discovered attack, a back-rank mate? |
| Later moves | 48 | What do the second, third and last moves look like? How many replies does the opponent have? |
| The position | 55 | Who has more material? How mobile are the pieces? How safe are the kings? |
| Exchanges | 8 | Does a capture or a check win material or lose it, once everything is taken back? |
| Tiny look-ahead | 5 | Is there a threat of mate or of winning material? |

That adds up to 202. To make it concrete, here are the ten the tree model found most useful.

<figure class="fig"><div class="plate"><img class="wide" src="features.svg" width="582" height="456" alt="Bar chart of the ten most useful numbers: most replies the opponent ever has 100, quiet moves in the solution 79, kinds of piece the solver moves 42, checks that don't lose material 23, what move 2 wins or loses 23, ends in checkmate 18, length of the solution 16, checks available at the start 16, other checks available at move 2 16, best capture that isn't the answer 13." loading="lazy"></div><figcaption>Ten of the 202 numbers, ranked by how much the tree model used them.</figcaption></figure>

The top two make sense to a chess player. If the opponent has many possible replies, you have more lines to check. And a quiet move, one that is not a check or a capture, is the kind of move people don't look at first.

The capture question is a good example of how these work. Taking a pawn with your queen looks like winning a pawn. If the pawn is protected, you just lost a queen. So the code plays out the whole exchange on that square before it counts anything:

```python
def swap(board, move):
    """Material won by `move` once all recaptures on its square are played out."""
    gain = captured_value(board, move)
    if move.promotion:
        gain += VALUE[move.promotion] - 1
    board.push(move)
    gain -= best_reply_on(board, move.to_square)
    board.pop()
    return gain
```

## Step 2: try different kinds of models

I tried three families of models. Each one sees the puzzle in a different way.

**Boosted trees.** Picture a long chain of small yes-or-no flowcharts. Each new one tries to fix the mistakes of the ones before it. They work only from the 202 numbers. I used [LightGBM](https://proceedings.neurips.cc/paper/2017/file/6449f44a102fde848669bdd9eb6b76fa-Paper.pdf) and XGBoost, two popular tools for this.

**Board networks.** These are neural networks that look at the board itself, square by square, along with the 202 numbers.

**Graph networks.** These treat the board as a web. Every square is a point, and lines connect the points: this piece attacks that one, this piece defends that one, this move goes from here to there. Chess players already think this way. A fork is one piece with two attack lines.

<figure class="fig"><div class="plate"><img src="links.svg" width="340" height="345" alt="The example position with arrows between pieces. Solid red arrows show attacks, such as the white queen attacking the pawn on a7 and the knight on f6. Dashed green arrows show defences, such as the black king defending the knight and two pawns." loading="lazy"></div><figcaption>The same puzzle as a web of links. Solid red arrows are attacks and dashed green arrows are defences. Only links that end on a piece are drawn here; the model also gets the links to empty squares and the squares each solution move joins.</figcaption></figure>

<details class="tech" markdown="1">
<summary>The graph network in detail</summary>

**Nodes.** The 64 squares. Each square starts with 56 numbers: which piece stands on it in the starting position (12), which piece stands on it at the end of the solution (12), which of the solution's moves start or end on it (16), and its file and rank (16).

**Links.** Twelve kinds. "Attacks" and "defends", each in the starting position and in the final position, each in both directions, make eight. The solver's moves and the opponent's replies, from the square a piece leaves to the square it lands on, in both directions, make four more.

**Passing messages.** Six layers, with 96 numbers per square. In each layer a square sends a 16-number message along every kind of link, and averages what it receives for each kind. It combines that with its own state and with the average state of the whole board, through a small two-layer network. The result is added to the old state and normalised.

**Reading the answer.** The network takes the average and the maximum over all squares, plus the states of the squares the solution moves touch, in move order. The 202 numbers come in through their own 256-unit layer. A final 512-unit layer turns all of this into one number, the rating.

**Training.** The loss is the absolute error on the rating, scaled to mean 0 and spread 1. The optimiser is AdamW with a one-cycle learning rate that peaks at 0.002, weight decay 0.01, and batches of 1,024 puzzles. After every pass the network is scored on the tuning group, and the best pass is kept. The second graph network adds the puzzles with unreliable ratings at a lower weight, trains for 40 passes and uses 10% dropout.

**Size.** 1,163,961 weights.

**The final vote.** The weights are chosen on the tuning group, in steps of 0.05, to give the lowest average miss. The earlier models (board networks, plain networks, trees) get 0.40 together, the first graph network 0.25 and the second 0.35. Nothing was tuned on the test group or on the group kept aside.

</details>

At the end I didn't pick one winner. I let all the models vote and took a weighted average, with the better models getting a bigger say.

<figure class="fig"><div class="plate"><img src="method.svg" width="460" height="377" alt="Flow chart. A puzzle (position and solution moves) feeds 202 numbers and a board-and-moves input. The numbers feed LightGBM trees (weight 0.06) and five plain networks (0.08). The board input feeds two board networks (0.26) and two graph networks (0.60). All four are combined in a weighted average that produces the predicted rating." loading="lazy"></div><figcaption>The full pipeline. The number in each box is how much that group counts in the final vote. The two graph networks carry 60% of it.</figcaption></figure>

## How well did each one do?

<figure class="fig"><div class="plate"><img class="wide" src="models.svg" width="640" height="424" alt="Bar chart of the average miss in rating points: always guess the average 457.8, ridge regression 258.7, random forest 225.0, CatBoost 196.5, XGBoost 189.0, LightGBM 63 leaves 188.2, LightGBM 255 leaves 179.2, board network 172.8, graph network 169.0, average without a graph network 165.6, average with a graph network 161.4, final average 158.2." loading="lazy"></div><figcaption>The average miss for each model on the test puzzles. Shorter bars are better.</figcaption></figure>

Reading the chart from the top:

- **Always guessing the average** misses by 457.8. This is the number to beat.
- **Simple models** on the 202 numbers already help a lot. The simplest one cuts the miss to 258.7.
- **Boosted trees** get to around 188. With a bigger setup and more training puzzles, 179.2.
- **Networks that see the board** do better: 172.8 for the board network, and 169.0 for the graph network.
- **Voting** beats every single model. The final average misses by **158.2**.

The graph network came out as the best single model. Seeing who attacks and defends whom seems to help.

Then came the locked-away group. I scored the final model on the 622,647 puzzles I had kept aside, a different group from the test group, exactly once, with every setting fixed beforehand. It got 158.2 again. If the model had only been lucky on the test group, this is where it would have shown. (I hadn't saved some of the networks, so I had to train those again with the same settings first.)

I also trained three of the models again with different random starting points, to see how much luck was involved. The scores moved by a tenth of a point or less.

## A closer look at the score

One number is not enough to judge a model, so here are a few more, all on the 622,233 test puzzles. The baseline here guesses the median rating instead of the average, so it reads 455.7 rather than 457.8.

Some names used here and in the chart above: ridge regression is a simple straight-line model. Random forest, CatBoost, XGBoost and LightGBM are all tree models, and "leaves" is how detailed each tree may be. RMSE punishes big misses more, R² is the share of the spread explained, and Spearman measures how well the order matches.

| Measure | Always guess the median | Tree model | Graph network | Final model |
|---|---|---|---|---|
| Average miss (MAE) | 455.7 | 179.2 | 169.0 | 158.2 |
| Half of the guesses are closer than | 415 | 136 | 123 | 115 |
| RMSE, which punishes big misses more | 548.9 | 238.3 | 230.6 | 215.9 |
| R², share of the spread explained | 0.00 | 0.81 | 0.82 | 0.85 |
| Spearman rank correlation | none | 0.909 | 0.919 | 0.929 |
| Guesses within 100 points | 12% | 39% | 42% | 45% |
| Guesses within 200 points | 24% | 66% | 69% | 72% |

A note on the baseline. For the average miss, the best single number to guess is the median rating, not the mean. It scores 455.7 against 457.8 for the mean, so the starting point barely moves. Both come from the training puzzles.

The rank correlation of 0.93 is the number I find most useful. It says that if you sort puzzles by the model's guess, the order is close to the real order, even when the exact rating is off.

### Easy, medium or hard?

Earlier I said the model is good enough to sort puzzles into three groups. Here is that claim checked. I call a puzzle easy below 1200, hard from 2000 up, and medium in between.

| Really is | Model says easy | Model says medium | Model says hard | Got right |
|---|---|---|---|---|
| Easy | 199,374 | 32,090 | 36 | 86% |
| Medium | 25,482 | 228,746 | 18,358 | 84% |
| Hard | 162 | 38,233 | 79,752 | 68% |

The model picks the right group for 81.6% of puzzles. Always answering "medium" would be right 43.8% of the time. It almost never confuses easy with hard: that happens for 198 puzzles out of 622,233. The weak spot is the same as before. A third of the hard puzzles get called medium.

## Five puzzles, five guesses

Averages hide a lot, so here are five real test puzzles with the model's guess next to the real rating. I picked them by rule, not by eye. I only looked at puzzles with a reliable rating and at least 5,000 plays. From those I took the most-played easy and hard puzzles the model got within 10 points, the most-played one with a typical miss, and the single worst miss in each direction.

Each board is shown from the solver's side. Before you open an answer, guess the rating yourself. In the answer, the arrow is the first move of the solution.

<div class="case"><figure class="fig ask"><div class="plate"><img src="case-GYr9p-ask.svg" width="300" height="304" alt="Chess position, Black to move." loading="lazy"></div></figure><figure class="fig answer"><div class="plate"><img src="case-GYr9p.svg" width="300" height="304" alt="Chess position from Black's side. An arrow shows the black queen going from e4 to e1." loading="lazy"></div></figure><div class="case-text">
<h3>1. An easy one, guessed right</h3>
<p class="nums">Black to move</p>
<details class="reveal"><summary>Show the answer and the guess</summary>
<p class="nums">Real 981 · guessed 972 · off by 9 · <a href="https://lichess.org/training/GYr9p">GYr9p</a></p>
<p>Black plays Qe1 and it is checkmate. One move, a check, and the game is over. Every signal the model has says "easy": the shortest possible solution, a forcing move, mate at the end.</p>
</details>
</div></div>

<div class="case"><figure class="fig ask"><div class="plate"><img src="case-copFe-ask.svg" width="300" height="304" alt="Chess position, White to move." loading="lazy"></div></figure><figure class="fig answer"><div class="plate"><img src="case-copFe.svg" width="300" height="304" alt="Chess position from White's side. An arrow shows the white rook going from f1 to f8." loading="lazy"></div></figure><div class="case-text">
<h3>2. A hard one, guessed right</h3>
<p class="nums">White to move</p>
<details class="reveal"><summary>Show the answer and the guess</summary>
<p class="nums">Real 2236 · guessed 2233 · off by 3 · <a href="https://lichess.org/training/copFe">copFe</a></p>
<p>White mates in four: Rf8+, then Ra8+ giving up the rook, then Qc8+ and Qxb7. The model sees a four-move solution with a sacrifice in the middle, and both of those push the guess up. The tree model alone said 2086 and the graph network 2387. The average of the models landed almost exactly on the real rating, which is partly luck.</p>
</details>
</div></div>

<div class="case"><figure class="fig ask"><div class="plate"><img src="case-6UdaZ-ask.svg" width="300" height="304" alt="Chess position, White to move." loading="lazy"></div></figure><figure class="fig answer"><div class="plate"><img src="case-6UdaZ.svg" width="300" height="304" alt="Chess position from White's side. An arrow shows the white knight going from h5 to f6." loading="lazy"></div></figure><div class="case-text">
<h3>3. A typical miss</h3>
<p class="nums">White to move</p>
<details class="reveal"><summary>Show the answer and the guess</summary>
<p class="nums">Real 1585 · guessed 1474 · off by 111 · <a href="https://lichess.org/training/6UdaZ">6UdaZ</a></p>
<p>White mates in two with Nf6+ and Rd7. The model reads two checks and a forced reply, so it guesses a little low. People find it somewhat harder than that. This is what a normal error looks like: right neighbourhood, wrong house, and nothing in my 202 numbers explains the gap.</p>
</details>
</div></div>

<div class="case"><figure class="fig ask"><div class="plate"><img src="case-nJl6s-ask.svg" width="300" height="304" alt="Chess position, Black to move." loading="lazy"></div></figure><figure class="fig answer"><div class="plate"><img src="case-nJl6s.svg" width="300" height="304" alt="Chess position from Black's side. An arrow shows the black king going from e4 to d3." loading="lazy"></div></figure><div class="case-text">
<h3>4. Guessed far too hard</h3>
<p class="nums">Black to move</p>
<details class="reveal"><summary>Show the answer and the guess</summary>
<p class="nums">Real 1132 · guessed 2096 · off by 964 · <a href="https://lichess.org/training/nJl6s">nJl6s</a></p>
<p>Black walks the king in with Kd3 and later Kd2 to escort the passed pawn. To the model this looks difficult: three moves, two of them quiet, and the opponent has up to 21 replies. Those are exactly the signals that usually mean "hard". To a person it is the natural plan, so most people get it right. The model counts quiet moves. It cannot tell an obvious quiet move from a hidden one.</p>
</details>
</div></div>

<div class="case"><figure class="fig ask"><div class="plate"><img src="case-S9a1R-ask.svg" width="300" height="304" alt="Chess position, Black to move." loading="lazy"></div></figure><figure class="fig answer"><div class="plate"><img src="case-S9a1R.svg" width="300" height="304" alt="Chess position from Black's side. An arrow shows the black pawn on b4 capturing the white rook on c3." loading="lazy"></div></figure><div class="case-text">
<h3>5. Guessed far too easy</h3>
<p class="nums">Black to move</p>
<details class="reveal"><summary>Show the answer and the guess</summary>
<p class="nums">Real 2320 · guessed 1102 · off by 1,218 · <a href="https://lichess.org/training/S9a1R">S9a1R</a></p>
<p>This is the worst miss of the group. The solution starts by taking a rook with a pawn, then wins a bishop too. The model sees a capture that wins material on every move and calls it easy. Yet people fail it often enough to rate it 2320. My guess is that many prefer to keep the two connected pawns with b3 and never take the rook, but that is a guess. The data shows what the right moves are, not which wrong ones people play. The tree model and the graph network were both wrong here by about the same amount, so averaging did not help.</p>
</details>
</div></div>

Cases 4 and 5 fail for the same reason. The model knows what the solution looks like. It does not know what the solver was tempted by, beyond a few simple counts.

## What makes a puzzle hard?

A model that guesses well is nice. I also wanted to know *why* a puzzle is hard.

One way to find out is to take information away from the model and watch how much worse it gets. If hiding something hurts a lot, that thing mattered.

<figure class="fig"><div class="plate"><img class="wide" src="removal.svg" width="620" height="244" alt="Bar chart of how much the average miss rises when groups of features are removed: look-ahead 1.0, tempting wrong moves 8.5, later moves 12.9, later and tempting moves 21.8, everything after the first move hidden but length kept 27.1, everything after the first move hidden 43.7." loading="lazy"></div><figcaption>How much the average miss grows when one kind of information is hidden. Longer bars mean that information mattered more.</figcaption></figure>

These bars come from the XGBoost model. The two "after move 1 hidden" bars differ in one thing: whether the model is still told how many moves the solution has. "Look-ahead" means the check for a threat of mate or of winning material.

Three things stood out.

**The first move is not the whole story.** When I hid everything after the first move, the miss grew by 43.7 points. That is the biggest jump in the chart.

**Part of that is just length.** If the model is still told how many moves the solution has, the miss grows by 27.1 instead. Longer puzzles tend to be harder, and the model leans on that.

**Tempting wrong moves matter.** These are moves that look good and aren't the answer. Hiding them costs 8.5 points.

It gets more interesting when you split puzzles by how long the solution is.

<figure class="fig"><div class="plate"><img src="lengths.svg" width="540" height="337" alt="Grouped bar chart by number of solver moves (1, 2, 3, 4 or more). Hiding later play raises the miss by 1.0, 24.0, 39.7 and 41.4. Removing the tempting-move features raises it by 9.1, 9.6, 7.7 and 3.3." loading="lazy"></div><figcaption>The same test, split by how many moves you have to find. Green bars: later moves hidden. Grey bars: tempting wrong moves hidden.</figcaption></figure>

In a one-move puzzle there is nothing after the first move, so hiding it changes almost nothing (+1.0). In puzzles of four moves or more, it costs 41.4 points.

The tempting moves go the other way. They matter most in short puzzles (+9.1) and least in the longest ones (+3.3).

My reading: **a short puzzle is hard when the wrong move looks right. A long puzzle is hard because you have to see the whole line.** That matches how solving feels, but it is a pattern in the model, not a study of how people think.

## Where the model struggles

The model is not equally good everywhere. Here is the average miss of one of the tree models, grouped by how hard the puzzle really is.

<figure class="fig"><div class="plate"><img class="wide" src="byrating.svg" width="560" height="184" alt="Bar chart of the average miss by puzzle rating: 143.1 under 1200, 158.4 from 1200 to 1599, 177.8 from 1600 to 1999 and 297.3 for 2000 and up." loading="lazy"></div><figcaption>The harder the puzzle, the worse the guess.</figcaption></figure>

For puzzles under 1200 it misses by 143 points. For puzzles rated 2000 and up it misses by 297, about twice as much. The hardest puzzles are hard to rate too.

Part of this is expected. Very hard puzzles are rare, and a model that is unsure tends to guess towards the middle, which hurts most at the ends of the scale. So I read this chart as "be careful with the top end", not as an exact measurement.

## What this does not show

!!! warning "The biggest caveat"
    The model is told the answer. It sees the solution moves, and those were found by a chess engine. So it rates a puzzle whose answer is known. It does not solve anything.

- **My pattern detectors are simple.** They are hand-written rules, and I only checked some of them against positions I set up myself.
- **Some results come from a single run.** I repeated three models to check for luck, not all of them.
- **I looked at the test group many times.** Every model in the chart was scored on it, which makes those numbers a little flattering. That is why the locked-away group matters, and I can't use it again.
- **Other people have done better.** Published results use different test puzzles, so I can't compare directly. But going by the numbers in their papers, the winner of a 2025 competition on this task is probably well ahead of me.


## Three things to take away

- A model can guess a new puzzle's rating to within about 158 points, against 458 for guessing the average.
- In this model, a short puzzle is hard when the wrong move looks right. A long one is hard because you have to see the whole line.
- It cannot tell an obvious quiet move from a hidden one, and it is weakest on puzzles rated 2000 and up.

## What it cost to run

Everything ran on one laptop-class GPU, an 8 GB RTX 4060, with 62 GB of RAM and 20 CPU threads. Training times come from the training logs. Prediction speeds I measured afterwards on the same machine.

| Step | Time | Notes |
|---|---|---|
| Computing the 202 numbers | 2.0 ms per puzzle on one core | About 2.2 core-hours for the 3.9 million puzzles, spread over 14 processes |
| Tree model, 15,000 trees | about half an hour | CPU only |
| One plain network | 4 minutes | Five of these are averaged |
| Board network | 60 to 90 minutes | 24 passes over the data |
| Graph network, 2.9 million puzzles | 91 minutes | 24 passes, 1.8 GB of GPU memory at peak |
| Graph network, 4.4 million puzzles | 3.8 hours | 40 passes, same memory |
| Guessing with the graph network | 0.04 ms per puzzle | In batches of 4,096: all 622,233 test puzzles in 24 seconds. One puzzle on its own takes 2 ms |
| Guessing with the big tree model | 0.23 ms per puzzle | CPU |

The models are small. The graph network has 1.16 million weights and is a 4.7 MB file. The big tree model is the heavy one at 408 MB. I did not measure peak RAM; the table of numbers is 3 GB on disk.

Three things kept this workable on one machine:

- **Compute once, save to disk.** The 202 numbers take hours of CPU time, so they are computed once and saved as plain arrays. Every later experiment starts from those files.
- **Build the graph on the GPU.** Working out who attacks whom with a chess library, one puzzle at a time, would have been far too slow for millions of puzzles and dozens of passes. Instead the network builds the links itself from lookup tables, a whole batch at a time. I checked the result against the chess library on 1,000 positions.
- **Half-size numbers and checkpoints.** Training uses 16-bit numbers where it can, which is why 1.8 GB of GPU memory is enough. The state is saved after every pass, so a stopped run can carry on.

## Try it yourself

The code, every result file and the steps to run it are in the [repository](https://github.com/Bhagyarsh/chess-puzzle-difficulty), under the MIT licence. There is also a draft paper in the `paper/` folder with the full details and references.

[^glicko]: Lichess uses the [Glicko-2](http://www.glicko.net/glicko/glicko2.pdf) system. Besides the rating it keeps a "rating deviation", which says how sure the rating is. I call a puzzle's rating reliable when that deviation is at most 90 and the puzzle has been played at least 100 times.

[^mae]: For $n$ test puzzles with real ratings $y_i$ and guesses $\hat{y}_i$, it is $\text{MAE} = \frac{1}{n}\sum_{i=1}^{n} \lvert y_i - \hat{y}_i \rvert$.
[^hristova]: D. Hristova, M. Guid and I. Bratko, "Assessing the difficulty of chess tactical positions", International Journal on Advances in Intelligent Systems, 7(3), 728-738, 2014.
