# Method notes

This page has the details behind the [README](../README.md): every result, how the model works, how it was checked, and where it is simplified.

Win probability is the chance to win a single game, with a tie after overtime counted as half a win. Projected wins are 17 times the chance to beat an average team.

## Corrections

**1. Distance to go.** The first published version tracked distance to go only up to 15 yards, so a 3rd and 28 was solved as a 3rd and 15. That made long conversions too easy and helped the back's team more than the kicker's, because the back's team depends on first downs. Distance is now tracked up to 30 yards (in the real data 4% of pass and run snaps have more than 15 to go and 0.04% have more than 30). The back's head-to-head number moved from 56.9% to 54.1%. The blocked-kick numbers moved the same way: with flat block risk the back's head-to-head number went from 61.0% to 58.6%.

**2. Snaps after a game is decided.** The per-game numbers from the simulated games (points, snaps, carries, kicks, margins) used to run to the final whistle. Once one team cannot lose, every call has the same value and the simulator's pick is arbitrary, so those minutes added noise: a usage chart showed the exactly-2 back carrying on 4th and 3 or more, which turns the ball over. Every game is now counted only up to the point it was decided (see "How the simulated games are counted"). This changed the per-game numbers and the featured game. It did not change any win probability, because a call in a decided game cannot change who wins.

**3. Smaller fixes made in the same audit.**

- The kicker's chance to beat an average team is 81.1% (81.145%), not the 81.2% printed in two tables here. The 13.8 wins was already right.
- The README said the back's team "almost never gives the ball up" and that the kicker's team "never comes away empty". Neither was true: the back's team turns it over 1.5 times a game and the kicker's team scores on 85% of its drives.
- The README reported the kicker's season edge without saying that it disappears if his kicks can be blocked.
- The chart of where the kicker kicks early was labeled as the head-to-head matchup. It is the kicker against an average team.
- The featured game was described as the one closest to the middle of all 10,000 games. It is the closest among the games won by the back's team.
- The margins chart grouped margins at 42 and labeled the group 40. It now groups at 28, the largest lead the model tracks.
- The video's opening card showed the win probability after the opening kickoff instead of before it, never gave timeouts back at halftime, and captioned 1-yard touchdown carries as 2 yards.
- A text label in the saved policy notes named some yard lines on the wrong side of midfield. No number was affected.

Every result on this page uses the corrected model and counting.

## Results

### Headline version: kicks cannot be blocked

| | Exactly-2 back | Perfect kicker |
|---|---|---|
| Head to head | 54.1% | 45.9% |
| Chance to beat an average team | 76.7% | 81.1% |
| Projected wins, 17-game season | 13.0 | 13.8 |

The same matchups with ordinary pass and run calls held at real NFL rates (see "Two versions of play-calling" below):

| | Exactly-2 back | Perfect kicker |
|---|---|---|
| Head to head | 52.2% | 47.8% |
| Chance to beat an average team | 76.9% | 83.4% |
| Projected wins, 17-game season | 13.1 | 14.2 |

### The 10,000 simulated games

These are full games between the two teams, played snap by snap with the solved strategies and no blocked kicks. Each game is counted up to the point it was decided (see below).

| | Exactly-2 back's team | Perfect kicker's team |
|---|---|---|
| Wins in regulation | 52.7% | 44.5% |
| Points a game | 35.8 | 36.0 |
| Touchdowns a game | 4.1 | 2.7 |
| Field goals made a game | 1.1 | 5.8 |
| Two-point tries a game | 4.1 (4.0 made) | 0.6 |
| Offensive snaps a game | 96.6 | 62.0 |
| Fourth-down tries a game | 10.4 | 1.3 |
| Punts a game | 0.6 | 0.01 |
| Turnovers a game | 1.5 | 1.0 |
| Share of drives that end in a score | 50% | 85% |

2.8% of the games were tied after regulation. The back's team wins by a median of 8 points (average 9.4), and 55% of its wins are by 8 or fewer. The kicker's team wins by a median of 11 (average 11.5), and 42% of its wins are by 8 or fewer. Turnovers here are interceptions, lost fumbles and defensive touchdowns; a failed fourth down is not counted as one.

The game shown in the video is simulated game 788 (back 35, kicker 33). It is chosen from the 5,273 games the back's team won in regulation, as the one whose box score (points, touchdowns and field goals for each side, the back's carries, and drives for each side) is closest to the median across all 10,000 games. Across all games the median score is kicker 37, back 35, so the featured game is a typical win for the back's team and not the single most typical game.

### How the simulated games are counted

A game is decided after the last snap at which both teams still had at least a 0.1% chance to win. Everything up to and including that snap is counted. The rest of the game is still played, because the final whistle decides the winner, but its plays and points are left out of every per-game number. If the score at that point does not show the final result (a comeback from under 0.1%), the whole game is counted.

- 77.5% of games are decided before the last snap, with a median of 145 seconds left.
- At the final whistle the averages are 37.8 points and 104.8 snaps for the back's team and 38.8 points and 68.1 snaps for the kicker's team. So the uncounted minutes hold about 2 to 3 points and 6 to 8 snaps per team.
- In the first 500 recorded games, 3,256 of the 7,697 snaps after the game was decided had every available call exactly tied in value. None of the 79,511 counted snaps did. `sim/check_decided_calls.py` reproduces this.
- After a game is decided the simulator also defaults to its fastest tempo, which is why those minutes hold so many snaps.

The clearest sign of the problem was the exactly-2 back carrying on 4th and 3 or more. That happened 642 times in the 3,000 recorded games behind the usage chart: 613 came after the game was decided, and 554 were exactly tied with the best other call. None was worse than another call. Of the 253 on 4th and 4, 230 followed carries on 1st and 10, 2nd and 8 and 3rd and 6, which is the same tie repeated down the series. The 29 that are counted are deliberate: 24 are the last snap of the first half (the model offers no kneel on 4th down, and a carry that cannot be fumbled, intercepted or blocked is the safest way to run out the clock) and 5 are late in games his team led with at least a 99.6% chance to win.

### Calls that look wrong but are deliberate

These come from counted snaps in 3,000 recorded games (`sim/check_odd_calls.py`). A kneel in the model loses 1 yard, keeps the clock running and carries no risk.

| Call | How often | When |
|---|---|---|
| Kicker's team kneels | 1.91 a game | 94% are followed by a field goal on the same series. 61% come in the last 200 seconds of a half. Earlier first-half kneels (0.25 a game) are 93% inside its own 25 and 82% with more than 10 to go. Earlier second-half kneels (0.50 a game) are 95.5% while ahead. |
| Back's team kneels | 1.05 a game | 89% come with 2 or fewer to go and 89% are followed by a carry from the back. 48% are inside the opponent's 3, and 78% of those are while ahead or tied. |
| Kicker tries a field goal before 4th down | 0.35 a game, 6.0% of his tries | 49% in the last 30 seconds of a half, 44% from inside his own 25, 8% other. |
| Back carries when 2 yards a carry cannot reach the line | 0.44 a game, 1.8% of his carries | 78% in the last 2 minutes of a half. The rest are earlier with a lead, at a median 99.8% chance to win. |
| Kicker's team punts | 12 times in 3,000 games | 10 of the 12 came with a lead of 28 or more, where the model sees no value in more points (see Limits). |
| Back's team punts | 0.57 a game | At the start of a tied game it goes for it from every spot in its own half with 10 or fewer to go. On 4th and 10 from its own 25, going for it is worth 1.7 points of win probability more than punting. |

### Kicking on every snap

| Kicker's strategy | Beats an average team | Beats the exactly-2 back |
|---|---|---|
| Solved strategy | 81.1% | 45.9% |
| Field goal on every snap | 65.5% | 21.4% |

At the opening kickoff of a tied game against an average team, the solved strategy kicks immediately on 1st and 10 from its own 1 through its own 18, on 2nd and 10 through its own 23, on 3rd and 10 through its own 25, and on 4th and 10 from everywhere. Against the exactly-2 back the same snapshot has it kicking early only from its own 1; pinned deep in that matchup it often kneels first and then kicks. The kick-every-snap rule still allows kneeling and punting.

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

### Variant: the exactly-2 back kept off two-point tries

Here the exactly-2 back may not be used on two-point tries. After a touchdown his team chooses between the extra point (good 94.4% of the time) and a two-point try by its other players (47.7%, the real rate over the ten seasons). With him the try works 97.3% of the time. Nothing else changes: he can carry on any other snap and both coaches still make the best call, including the choice between the kick and the try.

| Matchup | Play-calling | Kicks | Back takes the tries | Back kept off the tries |
|---|---|---|---|---|
| Exactly-2 back beats the kicker | Fully optimal | Cannot be blocked | 54.1% | 42.7% |
| Exactly-2 back beats the kicker | Real rates | Cannot be blocked | 52.2% | 41.4% |
| Exactly-2 back beats the kicker | Fully optimal | Flat block risk past 70 yards | 58.6% | 47.5% |
| Exactly-2 back beats the kicker | Real rates | Flat block risk past 70 yards | 56.9% | 46.3% |
| Exactly-2 back beats the kicker | Fully optimal | Rising block risk | 63.2% | 52.4% |
| Exactly-2 back beats the kicker | Real rates | Rising block risk | 61.6% | 51.4% |
| Exactly-2 back beats an average team | Fully optimal | Cannot be blocked | 76.7% | 69.5% |
| Exactly-2 back beats an average team | Real rates | Cannot be blocked | 76.9% | 70.5% |
| Exactly-2 back beats an average team | Fully optimal | Flat block risk past 70 yards | 76.7% | 69.5% |

Losing the try costs him 10.2 to 11.4 points of head-to-head win probability in all six versions. That turns his lead into a deficit when kicks cannot be blocked or block risk is flat. With rising block risk he keeps a narrow lead.

His team projects to 11.8 wins in a 17-game season instead of 13.0 (12.0 instead of 13.1 with real play-calling rates). The kicker's projected wins do not change, because they are measured against an average team: 13.8, 13.0 with flat block risk and 12.0 with rising block risk. The back's team against an average team was not solved with rising block risk; its number barely moves between the two versions that were solved (69.5% in both).

The best his team can expect after a touchdown falls from 1.95 points (two points 97.3% of the time) to 0.95 (two points 47.7% of the time, slightly more than the 0.94 from kicking).

10,000 games of this variant were played forward, head to head with no blocked kicks and fully optimal calls, and counted the same way as the headline games (`results/sim_no_two_point/`):

| A game | Back's team, back takes the tries | Back's team, back kept off | Kicker's team, back takes the tries | Kicker's team, back kept off |
|---|---|---|---|---|
| Points | 35.8 | 30.8 | 36.0 | 34.1 |
| Touchdowns | 4.1 | 3.9 | 2.7 | 2.4 |
| Field goals made | 1.1 | 1.2 | 5.8 | 5.8 |
| Two-point tries | 4.1 (4.0 made) | 2.5 (1.2 made) | 0.6 (0.3 made) | 0.3 (0.1 made) |
| Offensive snaps | 96.6 | 93.5 | 62.0 | 57.7 |
| Exactly-2 back carries | 24.4 | 23.8 | | |
| Fourth-down tries | 10.4 | 10.1 | 1.3 | 1.0 |

Kept off the tries, his team still goes for 2 after 64% of its touchdowns (it went for 2 after 99.7% of them when he could take the try) and makes 48% of them. The kick and the ordinary try are nearly equal in expected points, so the choice depends on the score.

Both teams have about half a drive fewer per game in this variant: 9.4 instead of 9.9 for the kicker's team and 10.0 instead of 10.5 for the back's team. That is why the kicker's team scores less too. Per drive nothing changes for it (3.6 points both ways), and the back's team scores a touchdown on 39% of its drives both ways. The counted part of a game has fewer snaps because more game time passes per snap (22.2 seconds against 21.4) and a little more of the game falls after the point it was decided (244 seconds on average against 214). The likely cause is the team in front running the clock more often, which was not checked directly.

Two checks on this variant. The 10,000 games gave the kicker's team a win probability of 56.5% with a standard error of 0.5 points. That is 1.8 standard errors below the 57.3% from the exact solve, so a second batch of 40,000 games was played from different random draws (`results/sim_no_two_point/second_batch_summary.json`). It gave 57.3% with a standard error of 0.2 points. As a check on the code, the head-to-head matchup was also solved in the headline setup with the back's two-point rate overwritten by the ordinary one. That gave the identical number, which shows the new team type changes nothing else.

## How it works

### Data

- nflverse play-by-play for the 2016 to 2025 regular seasons: 2,639 games and 462,773 play rows.
- nflverse participation data for the same seasons, which records how many defenders were in the box on each play. The box is the area near the line of scrimmage, and more defenders there means the defense is set up to stop the run.

### Outcomes come from real plays

Every action a team can take (pass, run, special-back carry, field goal, punt, kneel) is stored as the distribution of what actually happened on real plays in a similar spot: net yards, first downs by penalty, turnovers and where they were recovered, defensive touchdowns, safeties, and whether the clock kept running.

- Pass and run outcomes are grouped by down (third and fourth down share a group), distance, field zone and the box the defense showed: light (6 or fewer), standard (7) or stacked (8 or more). This uses 257,219 pass and run plays with a recorded box count, compressed into 1,227 outcome pools holding 87,206 distinct outcomes (90,528 in the blocked-kick versions, which add blocked kicks).
- The field zones end 2, 5, 9, 14, 20, 30, 45, 60, 75 and 90 yards from the goal line. Outcomes change in steps at those lines, so a close decision can flip right at a zone edge. The fourth-down chart dims every choice that is within half a point of the next best one for this reason.
- Pre-snap penalties are mixed into every snap at real rates.
- Field goal accuracy, punts, kickoff starting position and return touchdowns all come from the same data (10,276 field goal attempts, 27,002 kickoffs).

### The three special players

- **Perfect kicker.** Every field goal and extra point is good from any distance. In the blocked-kick variant, block probability by distance comes from a logistic fit to the 10,276 real attempts (184 were blocked): 0.75% at 25 yards, 2.1% at 45, about 6% at 65.
- **Exactly-2 back.** Each carry gains exactly 2 yards with the clock running and no fumble. Penalties can still wipe out a carry at the real rate for run plays (1.9% to 2.7% depending on down), which is why his two-point tries succeed 97.3% of the time and not 100%.
- **Floor-2 back.** Real running back carries (88,544 with a known box) with gains under 2 yards raised to 2.

### The game is solved exactly, with both coaches optimal

The model works backward from the final whistle. For every possible situation it computes the win probability when both teams play their best from that point on. A situation is the half, the clock in 5-second steps, the score gap up to 28 points, who has the ball, down, distance up to 30 yards, yard line, and timeouts left late in each half. That is about 3.1 billion situations per matchup.

On each snap:

- The offense picks a pass, a run or a special-back carry. At the same time the defense picks a light, standard or stacked box. Neither side sees the other's choice, so each uses its best mix of options. This is solved exactly as a small zero-sum game.
- The offense can instead kick a field goal, punt (fourth down only) or kneel (first to third down only).
- The offense chooses how much clock to run between plays (15 to 45 seconds), and both sides choose when to use timeouts in the last three minutes of each half.
- After a touchdown the scoring team chooses between the extra point and a two-point try.
- In overtime each side gets a possession, then the next score wins, and a tie after 10 minutes counts as half a win.

### Playing games forward

`sim/simulate_games.py` solves the kicker against exactly-2 back matchup once and keeps the win probability of every situation on disk. It then plays games forward: at each snap it rebuilds both teams' best choices from those saved values, draws the play call and box from their best mixes, draws a real outcome, and moves to the next situation. Regulation ties are not played out; they are credited with the solved overtime value.

Two details make the play-by-play read like a real game. The forward games track the true distance to go, even beyond the solver's 30-yard limit. And each outcome carries the result of the real NFL play it came from (complete pass, incomplete pass, sack, scramble, interception, fumble lost, run or penalty), so the video captions report what actually happened. Keeping that label does not change any win probability.

Because the forward games use the same rules as the solve, their results should match it, and they do: across 10,000 games the kicker's side came out at 45.9% (standard error 0.5 points) against 45.9% from the solve.

### Two versions of play-calling

- **Fully optimal.** Offense and defense choose play type and box freely. In this version an average offense passes on almost every early down, because passing gains more than running in the data.
- **Real play-calling rates.** Ordinary snaps use the real mix of pass, run and box for that situation. Every other decision stays optimal: fourth downs, kicks, punts, tempo, timeouts, two-point tries and when to hand the ball to the special back.

The data cannot show how defenses would adjust to an offense that passes every down, so the truth for a fully optimal league is probably between the two versions. The conclusions are the same in both.

## Checks

- An even matchup (average team against average team) solves to exactly 50%.
- With real play-calling and real fourth-down habits, the model produces 21.3 points and 74.5 snaps per team per game against 22.8 and 72.8 in the real games. Per drive it produces 2.05 points against 2.17 real, and a touchdown on 22.3% of drives against 24.5% real. So the model runs 5 to 9% low on scoring.
- Two settings of the solver's grid were changed and the three headline matchups solved again on the corrected model (`results/sensitivity.json`). Tracking the score gap to 35 points instead of 28 moved no number by more than 0.02 points. A 10-second clock step instead of 5 moved the back's head-to-head number from 54.1% to 52.5%, his chance to beat an average team from 76.7% to 75.2%, and the kicker's from 81.1% to 80.8%. A play uses one clock step, so the 10-second run also makes every play last 10 seconds. Five seconds is closer to a real play, and the real-tendency check above matches real snap counts at that setting. A step finer than 5 seconds has not been run.
- The 10,000 forward-simulated games reproduce the solved win probability (see "Playing games forward").

## Limits

- The defense's only lever is the number of players in the box. Coverage, blitzes and personnel are not modeled.
- A box is only available to the defense in spots where real defenses used it often enough to measure.
- Timeouts are modeled only in the last three minutes of each half, and not in overtime. Earlier in a half the defense cannot stop the clock, so a kneel-down there always runs a full 45 seconds.
- A kneel-down is free of risk in the model: no fumbled snap and no penalty. It is offered on first to third down only, so a team that wants to run out the clock on fourth down has to run a play.
- There are no onside kicks, fake kicks, spikes or penalties that extend a half.
- The score gap is tracked up to 28 points, and distance to go up to 30 yards. A team that leads by 28 sees no value in more points, so its calls with a lead that big are slightly off. 1.2% of simulated games have a lead past 28 when they are decided. The margins chart groups everything from 28 up for this reason, and so do most of the kicker's team's rare punts (10 of the 12 in 3,000 recorded games came with a lead of 28 or more).
- Optimal football scores more than real football: the two teams here score about 36 points each. Optimal fourth-down decisions and pass-heavy play-calling add scoring.
- When pace makes no difference to win probability the solver defaults to the fastest tempo. In the forward games that only happens after a game is decided, and those snaps are not counted. Before that, tempo follows the score: after an in-bounds play the offense runs 45 seconds off 96% of the time when it leads and 15 seconds 82% of the time when it trails.
- "No blocked kicks" removes blocked field goals for every team and blocked extra points for the perfect kicker. Average kickers still miss at real rates. An ordinary extra point is good 94.4% of the time in every version: that is the real rate, and it counts the 0.85% of tries that were blocked as misses.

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

# forward games: the solve step writes about 15 GB to cache/, the run step takes games and starting seed
python3 sim/simulate_games.py solve cache
python3 sim/simulate_games.py run cache results/sim 10000 1
python3 sim/snap_examples.py cache results/sim/snap_examples.json
python3 sim/chart_tables.py cache results/sim/chart_tables.json
python3 sim/check_decided_calls.py cache results/sim/decided_calls.json
python3 sim/check_odd_calls.py cache results/sim/odd_calls.json

# the headline matchups on a 10-second clock and with the score gap tracked to 35
python3 sim/check_sensitivity.py cache results/no_blocks.json results/sensitivity.json

# the exactly-2 back kept off two-point tries: win probabilities, then 10,000 forward games (about 15 GB more in cache/)
python3 sim/run_no_two_point.py solve cache results/no_blocks.json results/optimal_with_blocks.json results/real_mix_with_blocks.json results/no_two_point_back.json
python3 sim/run_no_two_point.py games cache results/sim_no_two_point 10000 1
python3 sim/run_no_two_point.py check cache results/no_two_point_back.json
# the second batch of games; its sim_summary.json is saved as results/sim_no_two_point/second_batch_summary.json
python3 sim/run_no_two_point.py games cache second_batch 40000 20001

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
| `sim/check_decided_calls.py` | What the simulator's calls look like after a game is decided, and a check that none of it is counted |
| `sim/check_odd_calls.py` | When and why kneel-downs, early field goals and out-of-reach carries happen in live games |
| `sim/check_sensitivity.py` | The headline matchups on a coarser clock and a wider score gap |
| `sim/run_no_two_point.py` | Variant: the exactly-2 back kept off two-point tries, solved and played forward |
| `viz/build_cards.py` | The question and answer cards |
| `viz/build_charts.py` | The README charts |
| `viz/make_video.py`, `viz/encode_mp4.swift` | The typical-game GIF and MP4 |
| `results/` | Saved output of each run; `results/sim/` holds the 10,000 games and the typical game's play-by-play, `results/sim_no_two_point/` the 10,000 games of the no-two-point variant |
| `sim/engine.py`, `sim/run.py`, `sim/run_floor.py` | First version, kept for history (see below) |

### First version

The first pass at this question was a Monte Carlo simulation that sampled real plays, used strategies that maximized expected points, and did not allow blocked kicks. Its saved results are in `results/v1_exactly2_back.json` and `results/v1_floor2_back.json`. They were produced before a fix to how replayed downs after penalties are handled in `sim/prep.py`, so rerunning those scripts now will not reproduce them exactly. The exact solver above replaces that version.

## Data source

Play-by-play and participation data come from [nflverse](https://github.com/nflverse/nflverse-data). The raw files are not stored in this repo.
