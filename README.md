# Perfect kicker or a back who always gains exactly 2 yards?

You are an NFL general manager and every other player on your roster is league average. Would you rather have:

- **The exactly-2 back.** A running back who gains exactly 2 yards on every carry, never more and never less.
- **The perfect kicker.** A kicker who is good from anywhere on the field.

This repo answers the question with ten seasons of real NFL play-by-play and an exact solve of the whole game in which both coaches always make the call that maximizes their chance of winning.

![Question card](images/kicker_vs_back_question.png)

![Answer card](images/kicker_vs_back_answer.png)

## Results

Win probability is the chance to win a single game, with a tie after overtime counted as half a win. Projected wins are 17 times the chance to beat an average team.

### Headline version: kicks cannot be blocked

| | Exactly-2 back | Perfect kicker |
|---|---|---|
| Head to head | 56.9% | 43.1% |
| Chance to beat an average team | 77.3% | 79.6% |
| Projected wins, 17-game season | 13.1 | 13.5 |

The back wins the direct matchup. The kicker has the slightly better season against average teams.

The same matchups with ordinary pass and run calls held at real NFL rates (see "Two versions of play-calling" below):

| | Exactly-2 back | Perfect kicker |
|---|---|---|
| Head to head | 54.9% | 45.1% |
| Chance to beat an average team | 77.5% | 82.1% |
| Projected wins, 17-game season | 13.2 | 14.0 |

### Variant: the perfect kicker can be blocked

Here the kicker never misses, but his kicks are blocked at the real rate for their distance. No real kick in the data is longer than 70 yards, so there are two assumptions for longer kicks: block risk stays flat at the 70-yard level (7.6%), or it keeps rising with distance (19% at 90 yards, 41% at 110).

| Matchup, fully optimal play-calling | Flat block risk past 70 yards | Rising block risk |
|---|---|---|
| Kicker beats an average team | 75.0% | 69.7% |
| Exactly-2 back beats an average team | 77.3% | 77.3% |
| Exactly-2 back beats the kicker | 61.0% | 65.2% |

With real play-calling rates the back beats the kicker 59.2% (flat) or 63.5% (rising).

### Variant: a back with a 2-yard floor

This back is a league-average runner whose carries can never gain less than 2 yards. Each carry is a real running back run from the data with any gain under 2 raised to 2. He still fumbles at the real rate. These numbers use blockable kicks with flat block risk.

| Matchup | Fully optimal | Real play-calling rates |
|---|---|---|
| Floor-2 back beats an average team | 87.2% | 88.6% |
| Floor-2 back beats the kicker | 76.9% | 77.9% |

He carries 77 to 85 times a game in the fully optimal strategy. Nothing in the model accounts for fatigue or injury. In the real play-calling version the defense gets its best box on every one of his carries, which is the harsh case for him.

## How it works

### Data

- nflverse play-by-play for the 2016 to 2025 regular seasons: 2,639 games and 462,773 play rows.
- nflverse participation data for the same seasons, which records how many defenders were in the box on each play. The box is the area near the line of scrimmage, and more defenders there means the defense is set up to stop the run.

### Outcomes come from real plays

Every action a team can take (pass, run, special-back carry, field goal, punt, kneel) is stored as the distribution of what actually happened on real plays in a similar spot: net yards, first downs by penalty, turnovers and where they were recovered, defensive touchdowns, safeties, and whether the clock kept running.

- Pass and run outcomes are grouped by down, distance, field position and the box the defense showed: light (6 or fewer), standard (7) or stacked (8 or more). This uses 257,219 pass and run plays with a recorded box count, compressed into 1,227 outcome pools holding 90,528 distinct outcomes.
- Pre-snap penalties are mixed into every snap at real rates.
- Field goal accuracy, punts, kickoff starting position and return touchdowns all come from the same data (10,276 field goal attempts, 27,002 kickoffs).

### The three special players

- **Perfect kicker.** Every field goal and extra point is good from any distance. In the blocked-kick variant, block probability by distance comes from a logistic fit to the 10,276 real attempts (184 were blocked): 0.75% at 25 yards, 2.1% at 45, 6.0% at 65.
- **Exactly-2 back.** Each carry gains exactly 2 yards with the clock running and no fumble. Penalties can still wipe out a carry at the real rate for run plays (1.9% to 2.7% depending on down), which is why his two-point tries succeed 97.3% of the time and not 100%.
- **Floor-2 back.** Real running back carries (88,544 with a known box) with gains under 2 yards raised to 2.

### The game is solved exactly, with both coaches optimal

The model works backward from the final whistle. For every possible situation it computes the win probability when both teams play their best from that point on. A situation is the half, the clock in 5-second steps, the score gap up to 28 points, who has the ball, down, distance, yard line, and timeouts left late in each half. That is about 1.7 billion situations per matchup.

On each snap:

- The offense picks a pass, a run or a special-back carry. At the same time the defense picks a light, standard or stacked box. Neither side sees the other's choice, so each uses its best mix of options. This is solved exactly as a small zero-sum game.
- The offense can instead kick a field goal, punt or kneel.
- The offense chooses how much clock to run between plays (15 to 45 seconds), and both sides choose when to use timeouts in the last three minutes of each half.
- After a touchdown the scoring team chooses between the extra point and a two-point try.
- In overtime each side gets a possession, then the next score wins, and a tie after 10 minutes counts as half a win.

### Two versions of play-calling

- **Fully optimal.** Offense and defense choose play type and box freely. In this version an average offense passes on almost every early down, because passing gains more than running in the data.
- **Real play-calling rates.** Ordinary snaps use the real mix of pass, run and box for that situation. Every other decision stays optimal: fourth downs, kicks, punts, tempo, timeouts, two-point tries and when to hand the ball to the special back.

The data cannot show how defenses would adjust to an offense that passes every down, so the truth for a fully optimal league is probably between the two versions. The conclusions are the same in both.

### Checks

- An even matchup (average team against average team) solves to exactly 50%.
- With real play-calling and real fourth-down habits, the model produces 21.4 points and 74.4 snaps per team per game against 22.8 and 72.8 in the real games. Per drive it produces 2.10 points against 2.17 real, and a touchdown on 23.0% of drives against 24.5% real. So the model runs about 6% low on scoring.
- Halving the clock step from 10 seconds to 5 moved no result by more than 2.2 percentage points.

## Limits

- The defense's only lever is the number of players in the box. Coverage, blitzes and personnel are not modeled.
- A box is only available to the defense in spots where real defenses used it often enough to measure.
- Timeouts are modeled only in the last three minutes of each half, and not in overtime.
- There are no onside kicks, fake kicks, spikes or penalties that extend a half.
- The score gap is tracked up to 28 points.
- The point and snap totals stored in the result files for optimal play run high (two average teams score about 33 points each). When pace makes no difference to win probability the solver defaults to the fastest tempo, and optimal fourth-down decisions add scoring. Win probabilities are not affected by the tempo default.
- "No blocked kicks" removes blocked field goals and extra points for every team. Average kickers still miss at real rates.

## Reproduce it

Requirements: Python 3 with `numpy`, `pandas` and `numba` (run with Python 3.13, numpy 2.1, pandas 2.2, numba 0.61). The image script also needs Google Chrome and uses the macOS install path.

```bash
bash scripts/download_data.sh
mkdir -p cache
python3 sim/load_pbp.py data/pbp cache/pbp.pkl
python3 sim/load_part.py data/participation cache/part.pkl

# arguments: cache folder, output file, clock step in seconds, largest score gap tracked
python3 sim/run_no_blocks.py cache results/no_blocks.json 5 28

# last argument: 6 also tracks points, special-player plays and snaps; 1 tracks win probability only
python3 sim/run_optimal.py cache results/optimal_with_blocks.json 5 28 6
python3 sim/run_real_mix.py cache results/real_mix_with_blocks.json 5 28 6

python3 viz/build_cards.py results/no_blocks.json images
```

The download is about 480 MB. Each run script skips matchups already present in its output file, so point it at a new file name to recompute from scratch. On a 10-core Apple M4 laptop with 24 GB of memory, a win-probability-only solve took roughly 2 to 4 minutes per matchup and a solve that also tracks points took roughly 8 to 10 minutes.

## What is in the repo

| Path | What it is |
|---|---|
| `sim/load_pbp.py`, `sim/load_part.py` | Load the downloaded files into two compact tables |
| `sim/prep.py`, `sim/prep2.py` | Turn real plays into outcome distributions for every action |
| `sim/game.py` | The solver for one clock step: the snap game, kicks, punts, tempo and timeouts |
| `sim/solve.py` | Runs the solver through overtime, both halves and the coin toss |
| `sim/run_no_blocks.py` | Headline version: kicker against exactly-2 back, no blocked kicks |
| `sim/run_optimal.py` | Blocked-kick variant, fully optimal play-calling, includes the floor-2 back |
| `sim/run_real_mix.py` | Blocked-kick variant with real play-calling rates |
| `viz/build_cards.py` | Builds the two images from `results/no_blocks.json` |
| `results/` | Saved output of each run, including the strategies at kickoff |
| `images/` | The question card and the answer card |
| `sim/engine.py`, `sim/run.py`, `sim/run_floor.py` | First version, kept for history (see below) |

### First version

The first pass at this question was a Monte Carlo simulation that sampled real plays, used strategies that maximized expected points, and did not allow blocked kicks. Its saved results are in `results/v1_exactly2_back.json` and `results/v1_floor2_back.json`. They were produced before a fix to how replayed downs after penalties are handled in `sim/prep.py`, so rerunning those scripts now will not reproduce them exactly. The exact solver above replaces that version.

## Data source

Play-by-play and participation data come from [nflverse](https://github.com/nflverse/nflverse-data). The raw files are not stored in this repo.
