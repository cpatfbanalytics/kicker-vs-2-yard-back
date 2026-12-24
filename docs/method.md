# Method notes

This page has the details behind the [README](../README.md): every result, how the model works, how it was checked, and where it is simplified.

Win probability is the chance to win a single game, with a tie after overtime counted as half a win. Projected wins are 17 times the chance to beat an average team.

## Correction

The first published version tracked distance to go only up to 15 yards, so a 3rd and 28 was solved as a 3rd and 15. That made long conversions too easy and helped the back's team more than the kicker's, because the back's team depends on first downs. Distance is now tracked up to 30 yards (in the real data 4% of snaps have more than 15 to go and 0.04% have more than 30). The back's head-to-head number moved from 56.9% to 54.1%.

Every result on this page uses the corrected model. The blocked-kick numbers moved the same way: with flat block risk the back's head-to-head number went from 61.0% to 58.6%.

## Results

### Headline version: kicks cannot be blocked

| | Exactly-2 back | Perfect kicker |
|---|---|---|
| Head to head | 54.1% | 45.9% |
| Chance to beat an average team | 76.7% | 81.2% |
| Projected wins, 17-game season | 13.0 | 13.8 |

The same matchups with ordinary pass and run calls held at real NFL rates (see "Two versions of play-calling" below):

| | Exactly-2 back | Perfect kicker |
|---|---|---|
| Head to head | 52.2% | 47.8% |
| Chance to beat an average team | 76.9% | 83.4% |
| Projected wins, 17-game season | 13.1 | 14.2 |

### The 10,000 simulated games

These are full games between the two teams, played snap by snap with the solved strategies and no blocked kicks.

| | Exactly-2 back's team | Perfect kicker's team |
|---|---|---|
| Wins in regulation | 52.7% | 44.5% |
| Points a game | 37.8 | 38.8 |
| Touchdowns a game | 4.3 | 2.8 |
| Field goals made a game | 1.2 | 6.3 |
| Two-point tries a game | 4.3 (4.1 made) | 0.6 |
| Offensive snaps a game | 104.8 | 68.1 |
| Fourth-down tries a game | 11.5 | 1.7 |
| Punts a game | 0.7 | 0.03 |
| Turnovers a game | 1.6 | 1.1 |

2.8% of the games were tied after regulation. When the back's team wins, the average margin is 9 points; when the kicker's team wins, it is 13. The typical game shown in the video is simulated game 1,673 (back 35, kicker 32): the one decided in regulation, won by the back's team, whose box score (points, touchdowns and field goals for each side, the back's carries, and drives for each side) is closest to the median across all 10,000 games.

### Kicking on every snap

| Kicker's strategy | Beats an average team | Beats the exactly-2 back |
|---|---|---|
| Solved strategy | 81.2% | 45.9% |
| Field goal on every snap | 65.5% | 21.4% |

At the opening kickoff of a tied game against an average team, the solved strategy kicks immediately on 1st and 10 from its own 1 through its own 18, on 2nd and 10 through its own 23, on 3rd and 10 through its own 25, and on 4th and 10 from everywhere. The kick-every-snap rule still allows kneeling and punting.

### Variant: the perfect kicker can be blocked

Here the kicker never misses, but his kicks are blocked at the real rate for their distance. No real kick in the data is longer than 70 yards, so there are two assumptions for longer kicks: block risk stays flat at the 70-yard level (7.6%), or it keeps rising with distance (19% at 90 yards, 41% at 110).

| Matchup | Play-calling | Flat block risk past 70 yards | Rising block risk |
|---|---|---|---|
| Exactly-2 back beats the kicker | Fully optimal | 58.6% | 63.2% |
| Exactly-2 back beats the kicker | Real rates | 56.9% | 61.6% |
| Kicker beats an average team | Fully optimal | 76.3% | 70.9% |
| Kicker beats an average team | Real rates | 78.6% | 73.2% |

The exactly-2 back beats an average team 76.7% of the time in this version (76.9% with real play-calling rates), almost unchanged from the headline version. With flat block risk the kicker's team projects to 13.0 wins instead of 13.8, level with the back's team. With rising block risk it projects to 12.0.

### Variant: a back with a 2-yard floor

This back is a league-average runner whose carries can never gain less than 2 yards. Each carry is a real running back run from the data with any gain under 2 raised to 2. He still fumbles at the real rate.

| Matchup | Fully optimal | Real play-calling rates |
|---|---|---|
| Floor-2 back beats an average team, no blocked kicks | 87.2% | 88.6% |
| Floor-2 back beats the kicker, no blocked kicks | 72.9% | 74.0% |
| Floor-2 back beats the kicker, flat block risk | 75.9% | 76.9% |
| Floor-2 back beats the kicker, rising block risk | 78.8% | 79.8% |

His team projects to 14.8 wins in a 17-game season, against 13.8 for the kicker's team and 13.0 for the exactly-2 back's team. His chance to beat an average team barely moves when kicks can be blocked (87.2% and 88.5%). The floor-2 back and the exactly-2 back were not solved against each other.

Nothing in the model accounts for fatigue or injury. In the real play-calling version the defense gets its best box on every one of his carries, which is the harsh case for him.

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

The model works backward from the final whistle. For every possible situation it computes the win probability when both teams play their best from that point on. A situation is the half, the clock in 5-second steps, the score gap up to 28 points, who has the ball, down, distance up to 30 yards, yard line, and timeouts left late in each half. That is about 3.1 billion situations per matchup.

On each snap:

- The offense picks a pass, a run or a special-back carry. At the same time the defense picks a light, standard or stacked box. Neither side sees the other's choice, so each uses its best mix of options. This is solved exactly as a small zero-sum game.
- The offense can instead kick a field goal, punt or kneel.
- The offense chooses how much clock to run between plays (15 to 45 seconds), and both sides choose when to use timeouts in the last three minutes of each half.
- After a touchdown the scoring team chooses between the extra point and a two-point try.
- In overtime each side gets a possession, then the next score wins, and a tie after 10 minutes counts as half a win.

### Playing games forward

`sim/simulate_games.py` solves the kicker against exactly-2 back matchup once and keeps the win probability of every situation on disk. It then plays games forward: at each snap it rebuilds both teams' best choices from those saved values, draws the play call and box from their best mixes, draws a real outcome, and moves to the next situation. Regulation ties are not played out; they are credited with the solved overtime value.

Two details make the play-by-play read like a real game. The forward games track the true distance to go, even beyond the solver's 30-yard limit. And each outcome carries the result of the real NFL play it came from (complete pass, incomplete pass, sack, scramble, interception, fumble lost, run or penalty), so the video captions report what actually happened. Keeping that label does not change any win probability.

Because the forward games use the same rules as the solve, their results should match it, and they do: across 10,000 games the kicker's side came out at 45.9% (standard error 0.5 points) against 45.9% from the solve.

Calls made in a decided game carry no meaning. Once one team is certain to win, every call is worth the same and the simulator's pick is arbitrary. The clearest sign is the exactly-2 back carrying on 4th and 3 or more, where 2 yards turns the ball over. That happened 642 times in the 3,000 recorded games behind the usage chart. In 613 of them one team's win probability was already under 0.1%, and in 554 the carry was exactly tied with the best other call. None was worse than another call. Of the 253 on 4th and 4, 230 followed carries on 1st and 10, 2nd and 8 and 3rd and 6, which is the same tie repeated down the series. Of the 29 in games that were not yet settled, 24 were the last snap of the first half: the model offers no kneel on 4th down, and a carry that cannot be fumbled, intercepted or blocked is the safest way to run out the clock. The usage chart therefore counts only snaps where each team still has at least a 1% chance to win. By that count he carries 23.2 times a game (27.0 over all snaps) and 24 times in 3,000 games on 4th and 3 or more. `sim/check_decided_calls.py` reproduces these counts.

### Two versions of play-calling

- **Fully optimal.** Offense and defense choose play type and box freely. In this version an average offense passes on almost every early down, because passing gains more than running in the data.
- **Real play-calling rates.** Ordinary snaps use the real mix of pass, run and box for that situation. Every other decision stays optimal: fourth downs, kicks, punts, tempo, timeouts, two-point tries and when to hand the ball to the special back.

The data cannot show how defenses would adjust to an offense that passes every down, so the truth for a fully optimal league is probably between the two versions. The conclusions are the same in both.

## Checks

- An even matchup (average team against average team) solves to exactly 50%.
- With real play-calling and real fourth-down habits, the model produces 21.3 points and 74.5 snaps per team per game against 22.8 and 72.8 in the real games. Per drive it produces 2.05 points against 2.17 real, and a touchdown on 22.3% of drives against 24.5% real. So the model runs 5 to 7% low on scoring.
- Halving the clock step from 10 seconds to 5 moved no result by more than 2.2 percentage points. This check was run on the version before the distance correction and has not been repeated.
- The 10,000 forward-simulated games reproduce the solved win probability (see "Playing games forward").

## Limits

- The defense's only lever is the number of players in the box. Coverage, blitzes and personnel are not modeled.
- A box is only available to the defense in spots where real defenses used it often enough to measure.
- Timeouts are modeled only in the last three minutes of each half, and not in overtime.
- There are no onside kicks, fake kicks, spikes or penalties that extend a half.
- The score gap is tracked up to 28 points, and distance to go up to 30 yards.
- Optimal football scores far more than real football: the two teams here average about 38 points each. Optimal fourth-down decisions and pass-heavy play-calling add scoring, and when pace makes no difference to win probability the solver defaults to the fastest tempo, which adds snaps. Win probabilities are not affected by the tempo default.
- "No blocked kicks" removes blocked field goals and extra points for every team. Average kickers still miss at real rates.

## Reproduce it

Requirements: Python 3 with `numpy`, `pandas`, `numba` and `Pillow` (run with Python 3.13, numpy 2.1, pandas 2.2, numba 0.61). The image scripts need Google Chrome at the macOS install path, and the MP4 step needs Swift on macOS.

```bash
bash scripts/download_data.sh
mkdir -p cache
python3 sim/load_pbp.py data/pbp cache/pbp.pkl
python3 sim/load_part.py data/participation cache/part.pkl

# arguments: cache folder, output file, clock step in seconds, largest score gap tracked
python3 sim/run_no_blocks.py cache results/no_blocks.json 5 28
python3 sim/check_always_kick.py cache results/always_kick.json

# last argument: 1 tracks win probability only, as in the saved results; 6 also tracks points, special-player plays and snaps
python3 sim/run_optimal.py cache results/optimal_with_blocks.json 5 28 1
python3 sim/run_real_mix.py cache results/real_mix_with_blocks.json 5 28 1

# forward games: the solve step writes about 14 GB to cache/, the run step takes games and starting seed
python3 sim/simulate_games.py solve cache
python3 sim/simulate_games.py run cache results/sim 10000 1
python3 sim/snap_examples.py cache results/sim/snap_examples.json
python3 sim/chart_tables.py cache results/sim/chart_tables.json
python3 sim/check_decided_calls.py cache results/sim/decided_calls.json

python3 viz/build_cards.py results/no_blocks.json images
python3 viz/build_charts.py results images
python3 viz/make_video.py results/sim media
```

The download is about 480 MB. Each run script skips matchups already present in its output file, so point it at a new file name to recompute from scratch. On a 10-core Apple M4 laptop with 24 GB of memory, a win-probability-only solve took roughly 4 to 6 minutes per matchup, and the 10,000 forward games took about a minute once the values were saved.

## Files

| Path | What it is |
|---|---|
| `sim/load_pbp.py`, `sim/load_part.py` | Load the downloaded files into two compact tables |
| `sim/prep.py`, `sim/prep2.py` | Turn real plays into outcome distributions for every action |
| `sim/game.py` | The solver for one clock step: the snap game, kicks, punts, tempo and timeouts |
| `sim/solve.py` | Runs the solver through overtime, both halves and the coin toss |
| `sim/run_no_blocks.py` | Headline version: kicker against exactly-2 back, no blocked kicks. Also solves the floor-2 back under the same rules |
| `sim/run_optimal.py` | Blocked-kick variant, fully optimal play-calling, includes the floor-2 back |
| `sim/run_real_mix.py` | Blocked-kick variant with real play-calling rates |
| `sim/check_always_kick.py` | The kick-on-every-snap comparison |
| `sim/simulate_games.py` | Plays full games forward under the solved strategies |
| `sim/snap_examples.py` | Writes out the play-call and box choice for a few example snaps |
| `sim/chart_tables.py` | Usage tables from 3,000 recorded games and the fourth-down choice from every spot |
| `sim/check_decided_calls.py` | Looks at every carry by the exactly-2 back on 4th and 3 or more in those games |
| `viz/build_cards.py` | The question and answer cards |
| `viz/build_charts.py` | The README charts |
| `viz/make_video.py`, `viz/encode_mp4.swift` | The typical-game GIF and MP4 |
| `results/` | Saved output of each run; `results/sim/` holds the 10,000 games and the typical game's play-by-play |
| `sim/engine.py`, `sim/run.py`, `sim/run_floor.py` | First version, kept for history (see below) |

### First version

The first pass at this question was a Monte Carlo simulation that sampled real plays, used strategies that maximized expected points, and did not allow blocked kicks. Its saved results are in `results/v1_exactly2_back.json` and `results/v1_floor2_back.json`. They were produced before a fix to how replayed downs after penalties are handled in `sim/prep.py`, so rerunning those scripts now will not reproduce them exactly. The exact solver above replaces that version.

## Data source

Play-by-play and participation data come from [nflverse](https://github.com/nflverse/nflverse-data). The raw files are not stored in this repo.
