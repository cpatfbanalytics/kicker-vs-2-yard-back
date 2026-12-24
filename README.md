# Perfect kicker or a back who always gains exactly 2 yards?

You are an NFL general manager. Every other player on your roster is league average, and you get one superpower:

- **The exactly-2 back.** A running back who gains exactly 2 yards on every carry. Never more, never less.
- **The perfect kicker.** A kicker who is good from anywhere on the field. Never misses, never blocked.

Which one wins you more games? This project answers it with ten seasons of real NFL plays and a computer model in which both coaches always make the call that gives the best chance to win.

![Question card](images/kicker_vs_back_question.png)

## The short answer

- **Head to head, take the back.** His team beats the kicker's team 54% of the time.
- **Over a season, the kicker is slightly ahead.** Against average teams the kicker's team projects to 13.8 wins in 17 games and the back's team to 13.0. That edge depends on his kicks never being blocked (see [Does the answer hold up?](#does-the-answer-hold-up)).

![Answer card](images/kicker_vs_back_answer.png)

Either player turns an average roster into a 13 or 14 win team:

![Season win totals](images/chart_season.png)

## The rules

![What the model includes and leaves out](images/chart_assumptions.png)

- **Unlimited workload.** Both players are available on every snap of every game. The back's 2 yards never wear down and the kicker's leg never tires.
- **No injuries, suspensions or career length.** The question is which player helps more over one full season, not which is the safer long-term investment.
- **Everything else is league average.** Both teams have the same average quarterback, line, receivers and defense, so the only difference is the superpower.
- **The rest of football stays real.** Penalties, sacks, turnovers, the clock and the scoreboard all work the way they do in real games.
- **Both coaches play to win.** Every call, on both sides of the ball, is the one that gives the best chance of winning the game from that score, time and spot. [How it works](#how-it-works) explains what that means.

## Watch a typical game

The matchup was played out 10,000 times, snap by snap. This is a typical win for the back's team, 35 to 33: of the 5,273 games his team won in regulation, it is the one whose box score is closest to the median game.

![The typical simulated game](media/typical_game.gif)

The line under the scoreboard is each team's chance to win as the game goes on. There is a smoother [MP4 version](media/typical_game.mp4) too.

The same game as a single chart, with every score marked:

![Win probability through the typical game](images/chart_wp_game.png)

## What 10,000 games look like

![Winning margins](images/chart_margins.png)

- The back's team won 53% of the games in regulation, the kicker's team won 44%, and 3% were tied and went to overtime.
- The back wins more often and the kicker wins bigger. Half of the back's wins are by 8 points or fewer. For the kicker's wins the halfway mark is 11.

![How each team scores](images/chart_scoring.png)

Both teams score about 36 points a game, but they get there differently:

- **The back's team scores touchdowns worth 8.** It scores 4.1 touchdowns a game to the kicker's 2.7, and its two-point tries work 97% of the time, because only a penalty can stop a guaranteed 2 yards.
- **The back's team keeps drives alive.** It goes for it on fourth down about 10 times a game. About 6 of those are 4th and 1 or 2, which the back converts unless a penalty gets in the way. It runs 97 plays a game to the kicker's 62.
- **The kicker's team scores on 85% of its drives.** It kicks about 6 field goals a game and makes all of them, including from its own side of the field. The other drives end in a turnover, a failed fourth down or the clock.

Each game is counted up to the point it was decided, meaning the last snap at which both teams still had at least a 1 in 1,000 chance to win. Three games in four are decided before the final snap, typically with about two and a half minutes left.

## How each superpower gets used

The back does not carry on every play. He averages about 24 carries a game, and he gets the ball when 2 yards a carry is sure to reach the line to gain with the downs that are left: 8 yards or less on first down, 6 or less on second, 4 or less on third, 2 or less on fourth.

![When the back carries](images/chart_back_usage.png)

The lower numbers inside that staircase are free plays. On 2nd and 1 or 3rd and 1 his team has a down to spare, so it often runs a normal play first and hands him the ball on the next down. He almost never carries on 1st and 10.

The kicker turns the whole field into scoring range. He tries about 6 field goals a game, and his typical kick is from 77 yards. The longest real field goal made in ten seasons of data is 68.

![Length of the kicker's field goals](images/chart_fg_distance.png)

Fourth down is where the two teams look most different. At the start of a tied game the back's team goes for it from anywhere in its own half with 10 yards or fewer to go. The kicker's team takes the points almost everywhere, and goes for it only on 4th and 6 or shorter inside the other team's 42.

![Fourth-down choices](images/chart_fourth_down.png)

## Calls that look wrong but are not

Some of what these teams do would get a real coach fired. Each of these is deliberate, and each follows from the superpower.

- **The back's team almost never punts.** It punts 0.6 times a game and goes for it about 10 times. Against a kicker who scores from anywhere, field position buys very little: a punt mostly changes how long his field goal is. At the start of a tied game, going for it on 4th and 10 from its own 25 is worth 1.7 more points of win probability than punting.
- **The kicker's team kneels with the game still live.** About 1.9 kneel-downs a game, and 94% of them are followed by a field goal on the same series. Distance means nothing to him, so a kneel costs nothing and runs up to 45 seconds off the clock. Most come late in a half: kneel, kneel, kick at the gun, and the other team never touches the ball again. The rest come when he is backed up on long yardage, where a pass risks the turnover that is the only way to lose the 3 points, or when he is protecting a second-half lead.
- **The back's team kneels at the goal line.** About 1 kneel-down a game, and 89% come with 2 yards or fewer to go. First and goal at the 1 is already a touchdown, because four downs of 2 yards cannot be stopped. So, usually with a lead, it kneels first to run the clock and then carries it in.
- **The kicker kicks before fourth down.** Only 6% of his tries. Half of those come in the last 30 seconds of a half and most of the rest when he is pinned inside his own 25.
- **The back carries when 2 yards cannot get the first down.** About 0.4 times a game. These come in the last two minutes of a half or late with a big lead, when a play that cannot be fumbled, intercepted or stopped for a loss is the safest way to run the clock.

What you will not find in these numbers is anything from after a game was decided. Once one team cannot lose, the model has no reason to prefer one call over another and its picks are arbitrary. Those snaps are played but not counted.

## Why not just kick every time?

If the kicker can't miss, why not take 3 points on every snap? Because the 3 points do not go away. He can still kick on fourth down from anywhere, so using the first three downs to chase a touchdown costs little. Kicking right away also hands the ball straight back to the other team.

![Kick every snap](images/chart_always_kick.png)

Against an average team, the smart version of the kicker's team kicks early in a game only when it is pinned near its own goal line, where a turnover would hurt the most:

![When the kicker kicks](images/chart_kick_map.png)

## Does the answer hold up?

The head-to-head matchup was solved again under different assumptions. The back wins in every one.

![Does the answer hold up](images/chart_versions.png)

- **Real play-calling.** Both teams call passes and runs at real NFL rates, instead of the pass-heavy mix the model prefers. The back still wins, 52 to 48.
- **Blocked kicks.** The kicker never misses, but his kicks can be blocked at the real rate for their distance. The back wins 59 to 41. No real kick in the data is longer than 70 yards, so nobody knows how often a 90-yard try would be blocked. If the risk keeps rising with distance, the back wins 63 to 37.

The season edge for the kicker is the fragile half of the answer. It holds with real play-calling (14.2 wins to 13.1), but not if his kicks can be blocked. At real block rates the two teams are level at 13.0 wins each, and if long kicks are blocked more often the back's team is a win ahead, 13.0 to 12.0. Those three figures are with fully optimal play-calling.

The head-to-head number itself is good to within a point or two. Tracking leads up to 35 points instead of 28 moved no headline number by more than 0.02 points. A cruder clock, with 10-second steps instead of 5, gave the back 53 to 47.

The full tables are in the [method notes](docs/method.md).

## What if the back could break long runs?

The exactly-2 back gives up every long run in exchange for certainty. A third player was tested too, the 2-yard-floor back: a league-average runner whose carries can never gain less than 2 yards but can still go the distance. His team projects to 14.8 wins a season, the most of the three, and beats the kicker's team 73% of the time. He was not solved against the exactly-2 back.

![The 2-yard-floor back](images/chart_floor.png)

## What if the back could not take the two-point try?

A reader asked how the answer changes if the back is kept off two-point tries. After a touchdown his team then has to kick the extra point or go for 2 with its other players, which works 48% of the time in real games. He can still carry on every other snap.

The head-to-head result flips: the kicker's team wins 57 to 43. The kicker's season edge grows from under one win to two, because the back's team drops from 13.0 wins to 11.8 while the kicker's team stays at 13.8.

![The back kept off two-point tries](images/chart_no_two_point.png)

- **The 8-point touchdown was his edge over the kicker.** With the back, a two-point try works 97% of the time, so his team's touchdowns are worth almost 8. Without him, the extra point (good 94% of the time) and the ordinary two-point try (2 points, 48% of the time) are each worth about 1 point. That costs his team about a point per touchdown. In 10,000 simulated games it scored 30.8 points to the kicker's 34.1. When he can take the tries, both teams score about 36.
- **The kicker's team scores a little less too.** These games have about half a possession fewer for each team. The kicker's team scores 3.6 points per drive either way.
- **His team still goes for 2 on most touchdowns.** The kick and the ordinary try are worth almost the same on average (0.94 and 0.95 points), so the score decides. It goes for 2 after 64% of its touchdowns and makes 1.2 of its 2.5 tries a game.
- **He is still worth more than 3 wins.** An average team wins 8.5 games and his team wins 11.8. The try accounts for 1.2 of the 4.5 wins he adds when he can take it. The fourth-down conversions are still there: his team goes for it 10 times a game.
- **Blocked kicks decide how far the flip goes.** The try is worth 10 to 11 points of head-to-head win probability in every version solved. With real play-calling and no blocks the kicker wins 59 to 41. If kicks can be blocked at real rates the kicker wins narrowly, 53 to 47 (54 to 46 with real play-calling), and his team projects to 13.0 wins to the back's 11.8. If block risk keeps rising on very long kicks, the back still wins narrowly, 52 to 48 (51 to 49 with real play-calling).

## Common objections

**"A back who only gains 2 yards is worse than an average runner."** Per carry, yes: an average running back carry gains a little over 4 yards. But certainty is the point. Second and 6, third and 4, and fourth and 2 all become first downs unless a penalty gets in the way, and every touchdown can be worth 8. The model only hands him the ball when a sure 2 yards beats a normal play.

**"What about penalties?"** They are in the model at real NFL rates, and they are the only thing that can stop him.

**"He's no help late in a half, when you need yards fast."** The clock is part of every decision, so his team is free to throw when time is short. Both coaches manage the clock as well as it can be managed.

**"The kicker scores on every drive."** Not quite: 85% of them. His offense can still turn the ball over before fourth down, and taking the 3 right away every time turns out to be a bad plan (see "Why not just kick every time?" above).

**"Running backs get hurt, get suspended and age faster than kickers."** True in real life, and left out on purpose. This is a one-season question with both players always available.

## How it works

1. **Start with real plays.** Ten NFL seasons (2016 to 2025, 2,639 games) show what actually happens on passes, runs, punts and kicks from every down, distance and spot on the field.
2. **Add the superpowers.** The back's carries always gain 2. The kicker's kicks always go in. Everything else stays league average.
3. **Solve the game backward.** Starting from the final whistle, the model works out the best decision in every possible situation: about 3.1 billion of them per matchup. The offense picks its play, the defense picks how to line up, and neither knows what the other chose.
4. **Play it out.** With the best decisions known, 10,000 full games are simulated. As a check, the kicker's side came out at 45.9% across those games once overtime is counted, the same as the 45.9% the solve predicted.

### What "both coaches play to win" means

![What each coach decides on every snap](images/chart_decisions.png)

Neither team gets to play against a predictable opponent.

- **On every snap both sides pick at once.** The offense picks a pass, a run or a handoff to the special back. The defense picks how many players to put in the box, which is the area near the line of scrimmage. More defenders there helps against the run and leaves more room to pass.
- **Real plays say how each matchup goes.** Ten seasons of data show what passes and runs actually gained against light, standard and stacked boxes, by down, distance and part of the field.
- **The model finds the mix neither side can beat.** If the defense always stacked the box, the offense would always pass. So the defense has to mix its looks and the offense has to mix its calls, like a game of rock paper scissors where some throws are stronger than others. The model works out the exact percentages for every situation.
- **The bigger calls are optimized too.** Whether to go for it, kick or punt on fourth down, how fast to play, when to call timeout, when to kneel, and whether to kick the extra point or go for two.
- **The goal is winning, not points.** Every choice is the one that gives the best chance to win the game from that exact score, time and spot on the field.

Here is one real example from the model. On third and 2 the kicker's offense runs a little more than it passes, and the defense mostly plays a light box but stacks it a quarter of the time. If either side leaned further one way, the other could take advantage.

![One snap as a guessing game](images/chart_snap_game.png)

One limit: the defense cannot invent a brand new scheme for these players. Its choices are the looks real defenses have used.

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
python3 sim/snap_examples.py cache results/sim/snap_examples.json
python3 sim/chart_tables.py cache results/sim/chart_tables.json
python3 sim/check_decided_calls.py cache results/sim/decided_calls.json
python3 sim/check_odd_calls.py cache results/sim/odd_calls.json
python3 sim/check_always_kick.py cache results/always_kick.json
python3 sim/check_sensitivity.py cache results/no_blocks.json results/sensitivity.json
python3 sim/run_no_two_point.py solve cache results/no_blocks.json results/optimal_with_blocks.json results/real_mix_with_blocks.json results/no_two_point_back.json
python3 sim/run_no_two_point.py games cache results/sim_no_two_point 10000 1
python3 viz/build_cards.py results/no_blocks.json images
python3 viz/build_charts.py results images
python3 viz/make_video.py results/sim media
```

The download is about 480 MB. The game simulator keeps about 15 GB of working files in `cache/` for each version it plays out, so about 30 GB with the two-point variant. The full list of scripts and options is in the [method notes](docs/method.md).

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
