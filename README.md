# Perfect kicker or a back who always gains exactly 2 yards?

You are an NFL general manager. Every other player on your roster is league average, and you get one superpower:

- **The exactly-2 back.** A running back who gains exactly 2 yards on every carry. Never more, never less.
- **The perfect kicker.** A kicker who is good from anywhere on the field. Never misses, never blocked.

Which one wins you more games? This project answers it with ten seasons of real NFL plays and a computer model in which both coaches always make the smartest possible call.

> **Corrected.** An earlier version of this page had the back winning head to head 57 to 43. That version treated any distance longer than 15 yards to go as 15, which made long conversions too easy. With distances tracked up to 30 yards the result is 54 to 46. Every number, chart and video on this page now uses the corrected model.

![Question card](images/kicker_vs_back_question.png)

## The short answer

- **Head to head, take the back.** His team beats the kicker's team 54% of the time.
- **Over a season, the kicker is slightly ahead.** Against average teams the kicker's team projects to 13.8 wins in 17 games and the back's team to 13.0.

![Answer card](images/kicker_vs_back_answer.png)

Either player turns an average roster into a 13 or 14 win team. Over a full season against average opponents, the kicker's team finishes a little ahead:

![Season win totals](images/chart_season.png)

## Watch a typical game

The matchup was played out 10,000 times, snap by snap. This is the game whose box score is closest to the middle of all of them: the back's team wins 35 to 32.

![The typical simulated game](media/typical_game.gif)

The line under the scoreboard is each team's chance to win as the game goes on. There is a smoother [MP4 version](media/typical_game.mp4) too.

The same game as a single chart, with every score marked:

![Win probability through the typical game](images/chart_wp_game.png)

## What 10,000 games look like

![Final margins](images/chart_margins.png)

- The back's team won 53% of the games in regulation, the kicker's team won 44%, and 3% were tied and went to overtime.
- The back's wins are mostly close. The kicker's wins are often comfortable.

![How each team scores](images/chart_scoring.png)

Both teams average about 38 points, but they get there differently:

- **The back's team scores touchdowns worth 8.** His two-point tries work 97% of the time, because only a penalty can stop a guaranteed 2 yards.
- **The back's team almost never gives the ball up.** Fourth and 2 or shorter is automatic, so it goes for it on fourth down about 12 times a game and runs 105 plays to the kicker's 68.
- **The kicker's team never comes away empty.** It kicks about 6 field goals a game and makes all of them, including from its own side of the field.

## How each superpower gets used

The back does not carry on every play. While the game is still in doubt he averages about 23 carries, and they come when a sure 2 yards finishes the job: almost always on 4th and 1 or 2 and on 3rd and 2 to 4, and almost never on 1st and 10. He stays out on 4th and 3 or more, where 2 yards would hand the ball over (24 carries in 3,000 games, all to run out the clock on the last snap of the first half).

![When the back carries](images/chart_back_usage.png)

The chart counts only snaps where each team still has at least a 1% chance to win. Once a game is decided every play call is worth the same, so the model's pick there means nothing. Counting those snaps too, he has about 27 carries a game.

The kicker turns the whole field into scoring range. He tries about 6 field goals a game, and his typical kick is from 77 yards. The longest real field goal made in ten seasons of data is 68.

![Length of the kicker's field goals](images/chart_fg_distance.png)

Fourth down is where the two teams look most different. The back's team keeps the ball, going for it almost everywhere when it needs 9 yards or less. The kicker's team takes the points from almost anywhere, and only goes for it on short yardage close to the other end zone.

![Fourth-down choices](images/chart_fourth_down.png)

## Why not just kick every time?

If the kicker can't miss, why not take 3 points on every snap? Because the 3 points do not go away. He can still kick on fourth down from anywhere, so using the first three downs to chase a touchdown is close to a free roll. Kicking right away also hands the ball straight back to the other team.

![Kick every snap](images/chart_always_kick.png)

The smart version of the kicker's team only kicks early when it is pinned near its own goal line, where a turnover would hurt the most:

![When the kicker kicks](images/chart_kick_map.png)

## Does the answer hold up?

The head-to-head matchup was solved again under different assumptions. The back wins in every one.

![Does the answer hold up](images/chart_versions.png)

- **Real play-calling.** Both teams call passes and runs at real NFL rates, instead of the pass-heavy mix the model prefers. The back still wins, 52 to 48.
- **Blocked kicks.** The kicker never misses, but his kicks can be blocked at the real rate for their distance. The back wins 59 to 41. No real kick in the data is longer than 70 yards, so nobody knows how often a 90-yard try would be blocked. If the risk keeps rising with distance, the back wins 63 to 37.

The full tables are in the [method notes](docs/method.md).

## What if the back could break long runs?

The exactly-2 back gives up every long run in exchange for certainty. A third player was tested too, the 2-yard-floor back: a league-average runner whose carries can never gain less than 2 yards but can still go the distance. By season wins he is the best of the three. His team projects to 14.8 wins a season and beats the kicker's team 73% of the time.

![The 2-yard-floor back](images/chart_floor.png)

## The rules of the thought experiment

![What the model includes and leaves out](images/chart_assumptions.png)

- **Unlimited workload.** Both players are available on every snap of every game. The back's 2 yards never wear down and the kicker's leg never tires.
- **No injuries, suspensions or career length.** The question is which player helps more over one full season, not which is the safer long-term investment.
- **Everything else is league average.** Both teams have the same average quarterback, line, receivers and defense, so the only difference is the superpower.
- **The rest of football stays real.** Penalties, sacks, turnovers, the clock and the scoreboard all work the way they do in real games.

## Common objections

**"A back who only gains 2 yards is worse than an average runner."** Per carry, yes: an average running back carry gains a little over 4 yards. But certainty is the point. Second and 6, third and 4, and fourth and 2 all become first downs unless a penalty gets in the way, and every touchdown can be worth 8. The model only hands him the ball when a sure 2 yards beats a normal play.

**"What about penalties?"** They are in the model at real NFL rates, and they are the only thing that can stop him.

**"He's no help late in a half, when you need yards fast."** The clock is part of every decision, so his team is free to throw when time is short. Both coaches manage the clock as well as it can be managed.

**"The kicker scores on every drive."** Not quite. His offense can still turn the ball over before fourth down, and taking the 3 right away every time turns out to be a bad plan (see "Why not just kick every time?" above).

**"Running backs get hurt, get suspended and age faster than kickers."** True in real life, and left out on purpose. This is a one-season question with both players always available.

## How it works

1. **Start with real plays.** Ten NFL seasons (2016 to 2025, 2,639 games) show what actually happens on passes, runs, punts and kicks from every down, distance and spot on the field.
2. **Add the superpowers.** The back's carries always gain 2. The kicker's kicks always go in. Everything else stays league average.
3. **Solve the game backward.** Starting from the final whistle, the model works out the best decision in every possible situation: about 3.1 billion of them per matchup. The offense picks its play, the defense picks how to line up, and neither knows what the other chose.
4. **Play it out.** With the best decisions known, 10,000 full games are simulated. As a check, the kicker's side came out at 45.9% across those games once overtime is counted, the same as the 45.9% the solve predicted.

The [method notes](docs/method.md) cover the details, every result table, the checks against real NFL scoring, and the limits of the model.

## What "both coaches play it perfectly" means

![What each coach decides on every snap](images/chart_decisions.png)

Neither team gets to play against a predictable opponent.

- **On every snap both sides pick at once.** The offense picks a pass, a run or a handoff to the special back. The defense picks how many players to put in the box, which is the area near the line of scrimmage. More defenders there helps against the run and leaves more room to pass.
- **Real plays say how each matchup goes.** Ten seasons of data show what passes and runs actually gained against light, standard and stacked boxes, for every down, distance and part of the field.
- **The model finds the mix neither side can beat.** If the defense always stacked the box, the offense would always pass. So the defense has to mix its looks and the offense has to mix its calls, like a game of rock paper scissors where some throws are stronger than others. The model works out the exact percentages for every situation.
- **The bigger calls are optimized too.** Whether to go for it, kick or punt on fourth down, how fast to play, when to call timeout, and whether to kick the extra point or go for two.
- **The goal is winning, not points.** Every choice is the one that gives the best chance to win the game from that exact score, time and spot on the field.

Here is one real example from the model. On third and 2 the kicker's offense runs a little more than it passes, and the defense mostly plays a light box but stacks it a quarter of the time. If either side leaned further one way, the other could take advantage.

![One snap as a guessing game](images/chart_snap_game.png)

One limit: the defense cannot invent a brand new scheme for these players. Its choices are the looks real defenses have used.

## Run it yourself

You need Python 3 with `numpy`, `pandas`, `numba` and `Pillow`. The images and video also need Google Chrome and macOS.

```bash
bash scripts/download_data.sh
mkdir -p cache
python3 sim/load_pbp.py data/pbp cache/pbp.pkl
python3 sim/load_part.py data/participation cache/part.pkl
python3 sim/run_no_blocks.py cache results/no_blocks.json 5 28
python3 sim/simulate_games.py solve cache
python3 sim/simulate_games.py run cache results/sim 10000 1
python3 sim/snap_examples.py cache results/sim/snap_examples.json
python3 sim/chart_tables.py cache results/sim/chart_tables.json
python3 sim/check_decided_calls.py cache results/sim/decided_calls.json
python3 sim/check_always_kick.py cache results/always_kick.json
python3 viz/build_cards.py results/no_blocks.json images
python3 viz/build_charts.py results images
python3 viz/make_video.py results/sim media
```

The download is about 480 MB and the game simulator keeps about 14 GB of working files in `cache/`. The full list of scripts and options is in the [method notes](docs/method.md).

## What is in the repo

| Folder | What it holds |
|---|---|
| `sim/` | The model: loading the data, solving the game, and playing games out |
| `viz/` | Scripts that draw the cards, charts and video |
| `results/` | Saved output of every run, including the 10,000 simulated games |
| `images/`, `media/` | The cards, charts, GIF and MP4 shown above |
| `docs/method.md` | The detailed method, all result tables, checks and limits |

## Data

Play-by-play and participation data come from [nflverse](https://github.com/nflverse/nflverse-data). The raw files are not stored in this repo.
