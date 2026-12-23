# Perfect kicker or a back who always gains exactly 2 yards?

You are an NFL general manager. Every other player on your roster is league average, and you get one superpower:

- **The exactly-2 back.** A running back who gains exactly 2 yards on every carry. Never more, never less.
- **The perfect kicker.** A kicker who is good from anywhere on the field. Never misses, never blocked.

Which one wins you more games? This project answers it with ten seasons of real NFL plays and a computer model in which both coaches always make the smartest possible call.

![Question card](images/kicker_vs_back_question.png)

## The short answer

- **Head to head, take the back.** His team beats the kicker's team 57% of the time.
- **Over a season, the kicker is slightly ahead.** Against average teams the kicker's team projects to 13.5 wins in 17 games and the back's team to 13.1.

![Answer card](images/kicker_vs_back_answer.png)

## Watch a typical game

The matchup was played out 10,000 times, snap by snap. This is the game whose box score is closest to the middle of all of them: the back's team wins 34 to 32.

![The typical simulated game](media/typical_game.gif)

The line under the scoreboard is each team's chance to win as the game goes on. There is a smoother [MP4 version](media/typical_game.mp4) too.

## What 10,000 games look like

![Final margins](images/chart_margins.png)

- The back's team won 55% of the games in regulation, the kicker's team won 42%, and 3% were tied and went to overtime.
- The back's wins are mostly close. The kicker's wins are often comfortable.

![How each team scores](images/chart_scoring.png)

Both teams average about 39 points, but they get there differently:

- **The back's team scores touchdowns worth 8.** His two-point tries work 97% of the time, because only a penalty can stop a guaranteed 2 yards.
- **The back's team almost never gives the ball up.** Fourth and 2 or shorter is automatic, so it goes for it on fourth down about 12 times a game and runs 106 plays to the kicker's 68.
- **The kicker's team never comes away empty.** It kicks about 6 field goals a game and makes all of them, including from its own side of the field.

## Why not just kick every time?

If the kicker can't miss, why not take 3 points on every snap? Because the 3 points do not go away. He can still kick on fourth down from anywhere, so using the first three downs to chase a touchdown is close to a free roll. Kicking right away also hands the ball straight back to the other team.

![Kick every snap](images/chart_always_kick.png)

The smart version of the kicker's team only kicks early when it is pinned near its own goal line, where a turnover would hurt the most:

![When the kicker kicks](images/chart_kick_map.png)

## Does the answer hold up?

The head-to-head result was checked under different assumptions: letting kicks be blocked at real rates, and making both teams call passes and runs at real NFL rates. The back wins the matchup every time.

![Versions](images/chart_versions.png)

There is also a version with a back whose carries can never gain less than 2 yards but can still break long runs. He is much stronger than either player above. Details are in the [method notes](docs/method.md).

## How it works

1. **Start with real plays.** Ten NFL seasons (2016 to 2025, 2,639 games) show what actually happens on passes, runs, punts and kicks from every down, distance and spot on the field.
2. **Add the superpowers.** The back's carries always gain 2. The kicker's kicks always go in. Everything else stays league average.
3. **Solve the game backward.** Starting from the final whistle, the model works out the best decision in every possible situation: about 1.7 billion of them per matchup. The offense picks its play, the defense picks how to line up, and neither knows what the other chose.
4. **Play it out.** With the best decisions known, 10,000 full games are simulated. As a check, the kicker's side came out at 43.1% across those games once overtime is counted, the same as the 43.1% the solve predicted.

The [method notes](docs/method.md) cover the details, every result table, the checks against real NFL scoring, and the limits of the model.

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
python3 viz/build_cards.py results/no_blocks.json images
python3 viz/build_charts.py results images
python3 viz/make_video.py results/sim media
```

The download is about 480 MB and the game simulator keeps about 8 GB of working files in `cache/`. The full list of scripts and options is in the [method notes](docs/method.md).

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
