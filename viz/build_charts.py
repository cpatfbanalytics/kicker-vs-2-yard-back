"""Build the README charts from the saved results.

Usage: python3 build_charts.py <results_dir> <out_dir> [--versions]
--versions also draws the chart that compares the blocked-kick runs.
Every number is read from the result files. Needs Google Chrome (macOS path) to turn each page into a PNG.
"""
import os
import sys
import csv
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_cards import CSS, shot

BACK, KICK, CHALK, CHALK2, INK = "#e76624", "#338ced", "#f4f1e6", "#9fb0a4", "#0d1f17"

EXTRA = r"""
.c h1{font-size:58px;line-height:1.06;margin-top:12px;}
.sub{margin-top:14px;font-size:28px;font-weight:500;line-height:1.25;color:var(--chalk-2);max-width:1300px;}
.plot{display:block;margin-top:30px;overflow:visible;}
svg text{font-family:"Cond","Avenir Next Condensed","Arial Narrow",sans-serif;}
.lab{font-size:22px;font-weight:700;letter-spacing:2.6px;fill:#f4f1e6;}
.mut{font-size:22px;font-weight:500;fill:#9fb0a4;}
.val{font-size:40px;font-weight:900;fill:#f4f1e6;}
.ink{fill:#0d1f17;}
"""

PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>{title}</title><style>{css}</style></head>
<body><div class="card c"><div class="in">
<div class="eyebrow"><span>{eyebrow}</span><span>{eyebrow_r}</span></div>
<h1>{headline}</h1>
<div class="sub">{sub}</div>
<svg class="plot" width="1424" height="{h}" viewBox="0 0 1424 {h}" role="img" aria-label="{title}">{svg}</svg>
</div><div class="foot">{foot}</div></div></body></html>
"""


def page(out_dir, name, **kw):
    kw.setdefault("h", 470)
    kw.setdefault("eyebrow_r", "Exactly-2 back vs perfect kicker")
    html = PAGE.format(css=CSS + EXTRA, **kw)
    path = f"{out_dir}/{name}.html"
    open(path, "w").write(html)
    shot(path, f"{out_dir}/{name}.png", f"{out_dir}/.chrome")
    os.remove(path)


def chip(x, y, col):
    return f'<rect x="{x}" y="{y - 20}" width="22" height="22" rx="5" fill="{col}"/>'


def load(results):
    sim = json.load(open(f"{results}/sim/sim_summary.json"))
    games = list(csv.DictReader(open(f"{results}/sim/sim_games.csv")))
    nb = json.load(open(f"{results}/no_blocks.json"))["matchups"]
    wb = json.load(open(f"{results}/optimal_with_blocks.json"))["matchups"]
    rm = json.load(open(f"{results}/real_mix_with_blocks.json"))["matchups"]
    ak = json.load(open(f"{results}/always_kick.json"))
    return sim, games, nb, wb, rm, ak


def chart_scoring(out_dir, sim, games):
    n = len(games)
    avg = lambda k: sum(int(g[k]) for g in games) / n
    rows = []
    for team, key, col in (("EXACTLY-2 BACK", "B", BACK), ("PERFECT KICKER", "A", KICK)):
        pts, td, fg = avg(f"points_{key}"), avg(f"td_{key}"), avg(f"fg_made_{key}")
        rows.append((team, col, pts, [("Touchdowns", 6 * td), ("After touchdowns", pts - 6 * td - 3 * fg), ("Field goals", 3 * fg)],
                     td, fg, avg(f"two_point_tries_{key}")))
    scale = 1150 / max(r[2] for r in rows)
    svg = []
    for i, (team, col, pts, segs, td, fg, two) in enumerate(rows):
        y = 60 + i * 215
        svg.append(chip(0, y - 16, col) + f'<text x="34" y="{y - 16}" class="lab">{team}</text>')
        detail = (f"{td:.1f} touchdowns, {two:.1f} two-point tries and {fg:.1f} field goals a game" if two >= 1 else
                  f"{td:.1f} touchdowns and {fg:.1f} field goals a game")
        svg.append(f'<text x="{34 + 15.2 * len(team) + 24}" y="{y - 16}" class="mut">{detail}</text>')
        x = 0.0
        for j, (name, v) in enumerate(segs):
            w = v * scale
            op = (1.0, 0.72, 0.46)[j]
            svg.append(f'<rect x="{x:.1f}" y="{y}" width="{max(w - 3, 1):.1f}" height="104" rx="6" fill="{col}" fill-opacity="{op}"/>')
            tc = INK if j == 0 else CHALK
            if w > 230:
                svg.append(f'<text x="{x + 18:.1f}" y="{y + 40}" fill="{tc}" font-size="23" font-weight="700" letter-spacing="1">{name.upper()}</text>')
                svg.append(f'<text x="{x + 18:.1f}" y="{y + 86}" fill="{tc}" font-size="42" font-weight="900">{v:.1f} points</text>')
            else:
                svg.append(f'<text x="{x + 12:.1f}" y="{y + 64}" fill="{tc}" font-size="36" font-weight="900">{v:.1f}</text>')
                svg.append(f'<text x="{x:.1f}" y="{y + 132}" class="mut" font-size="20">{name}</text>')
            x += w
        svg.append(f'<text x="{x + 22:.1f}" y="{y + 68}" class="val">{pts:.1f}</text>')
        svg.append(f'<text x="{x + 24:.1f}" y="{y + 96}" class="mut" font-size="20">points a game</text>')
    a, b = rows[0][2], rows[1][2]
    page(out_dir, "chart_scoring", title="How each team scores", eyebrow="How each team scores",
         headline=f"Both teams average about {round((a + b) / 2)} points.<br>They get there in different ways.",
         sub="The back's team scores more touchdowns and turns most of them into 8 points. The kicker's team gets half its points from field goals.",
         svg="".join(svg), foot=f"Averages across {n:,} simulated games with no blocked kicks. After touchdowns means extra points and two-point tries, plus the rare safety.")


def chart_margins(out_dir, sim, games):
    n = len(games)
    lim = 42
    counts = {}
    for g in games:
        m = max(-lim, min(lim, int(g["points_B"]) - int(g["points_A"])))
        counts[m] = counts.get(m, 0) + 1
    top = max(counts.values())
    bw = 1424 / (2 * lim + 1)
    base, hgt = 400, 330
    svg = [f'<line x1="0" x2="1424" y1="{base}" y2="{base}" stroke="{CHALK}" stroke-opacity=".35" stroke-width="2"/>']
    for m in range(-lim, lim + 1):
        c = counts.get(m, 0)
        if not c:
            continue
        col = BACK if m > 0 else (KICK if m < 0 else CHALK)
        h = hgt * c / top
        svg.append(f'<rect x="{(m + lim) * bw + 1:.1f}" y="{base - h:.1f}" width="{bw - 2:.1f}" height="{h:.1f}" rx="3" fill="{col}"/>')
    for t in range(-40, 41, 10):
        x = (t + lim + 0.5) * bw
        lab = "tie" if t == 0 else (f"{abs(t)}+" if abs(t) == 40 else str(abs(t)))
        svg.append(f'<text x="{x:.1f}" y="{base + 34}" class="mut" text-anchor="middle">{lab}</text>')
    svg.append(f'<text x="0" y="{base + 70}" class="lab" font-size="20">KICKER\'S TEAM WINS BY</text>')
    svg.append(f'<text x="1424" y="{base + 70}" class="lab" font-size="20" text-anchor="end">BACK\'S TEAM WINS BY</text>')
    pb, pa, tie = sim["B_wins_in_regulation"], sim["A_wins_in_regulation"], sim["tied_after_regulation"]
    svg.append(chip(1090, 70, BACK) + f'<text x="1124" y="72" class="val" font-size="64">{100 * pb:.0f}%</text><text x="1126" y="104" class="mut">of games won by the back\'s team</text>')
    svg.append(chip(40, 70, KICK) + f'<text x="74" y="72" class="val" font-size="64">{100 * pa:.0f}%</text><text x="76" y="104" class="mut">won by the kicker\'s team</text>')
    svg.append(f'<text x="712" y="40" class="mut" text-anchor="middle">{100 * tie:.0f}% tied, go to overtime</text>')
    page(out_dir, "chart_margins", title="Final margins across the simulated games", eyebrow="Final margins",
         headline="The back wins more often.<br>The kicker wins bigger.",
         sub="Each bar is the share of simulated games that ended with that margin. The back's wins cluster in close games.",
         svg="".join(svg), foot=f"{n:,} simulated games, no blocked kicks, both teams playing the solved strategy. Margins beyond 40 are grouped at the ends.")


def chart_always_kick(out_dir, nb, ak):
    opt_avg = nb["perfect kicker vs average team [optimal]"]["win_prob_A"]
    opt_back = nb["perfect kicker vs exactly-2 back [optimal]"]["win_prob_A"]
    groups = [("AGAINST AN AVERAGE TEAM", opt_avg, ak["always_kick_vs_plain"]), ("AGAINST THE EXACTLY-2 BACK", opt_back, ak["always_kick_vs_rbx"])]
    lost = round(17 * (opt_avg - ak["always_kick_vs_plain"]))
    words = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six"}
    base, hgt = 400, 340
    svg = [f'<line x1="0" x2="1000" y1="{base}" y2="{base}" stroke="{CHALK}" stroke-opacity=".35" stroke-width="2"/>']
    for t in (25, 50, 75, 100):
        y = base - hgt * t / 100
        svg.append(f'<line x1="0" x2="1000" y1="{y}" y2="{y}" stroke="{CHALK}" stroke-opacity=".10" stroke-width="2"/>')
        svg.append(f'<text x="1012" y="{y + 7}" class="mut" font-size="20">{t}%</text>')
    for i, (name, a, b) in enumerate(groups):
        x0 = 70 + i * 480
        for j, (v, op, lab) in enumerate(((a, 1.0, "Solved strategy"), (b, 0.45, "Kick every snap"))):
            x = x0 + j * 180
            h = hgt * v
            svg.append(f'<rect x="{x}" y="{base - h:.1f}" width="150" height="{h:.1f}" rx="6" fill="{KICK}" fill-opacity="{op}"/>')
            svg.append(f'<text x="{x + 75}" y="{base - h - 16:.1f}" class="val" text-anchor="middle">{100 * v:.1f}%</text>')
            svg.append(f'<text x="{x + 75}" y="{base + 32}" class="mut" font-size="20" text-anchor="middle">{lab}</text>')
        svg.append(f'<text x="{x0 + 165}" y="{base + 70}" class="lab" font-size="20" text-anchor="middle">{name}</text>')
    svg.append(f'<text x="1110" y="150" class="val" font-size="72">{17 * opt_avg:.1f}</text><text x="1112" y="186" class="mut">wins a season with the solved strategy</text>')
    svg.append(f'<text x="1110" y="290" class="val" font-size="72">{17 * ak["always_kick_vs_plain"]:.1f}</text><text x="1112" y="326" class="mut">wins a season kicking every snap</text>')
    page(out_dir, "chart_always_kick", title="Why the kicker should not kick on every snap", eyebrow="Why not just take the 3 every time?",
         headline=f"Kicking on every snap costs the<br>kicker's team {words.get(lost, str(lost))} wins a season.",
         sub="The 3 points are still there on 4th down, so three tries at a touchdown first are close to free. Kicking right away also hands the ball straight back.",
         svg="".join(svg), foot="Kicker's chance to win a game, no blocked kicks. Season wins are 17 times the chance to beat an average team.")


def chart_kick_map(out_dir, ak):
    rng = ak["kicks_at_kickoff_tied_by_yards_from_goal"]
    x0, wpx = 250, 1010
    px = wpx / 90.0                      # 90 yard lines: own 1 on the left to the opposing 10 on the right
    svg = []
    for t, lab in ((99, "own goal line"), (50, "midfield"), (10, "opposing 10")):
        xx = x0 + (99 - t) * px
        anchor = "start" if t == 99 else ("end" if t == 10 else "middle")
        svg.append(f'<text x="{xx:.1f}" y="24" class="mut" font-size="20" text-anchor="{anchor}">{lab}</text>')
    for i, d in enumerate((1, 2, 3, 4)):
        y = 50 + i * 100
        svg.append(f'<text x="0" y="{y + 44}" class="lab">{["1ST", "2ND", "3RD", "4TH"][i]} AND 10</text>')
        svg.append(f'<rect x="{x0}" y="{y}" width="{wpx}" height="68" rx="6" fill="{CHALK}" fill-opacity=".09"/>')
        txt = "runs the offense everywhere else"
        for lo, hi in rng[f"down {d} and 10"]:
            xa, xb = x0 + (99 - hi) * px, x0 + (99 - lo + 1) * px
            svg.append(f'<rect x="{xa:.1f}" y="{y}" width="{xb - xa:.1f}" height="68" rx="6" fill="{KICK}"/>')
            own_hi = 100 - lo
            if hi - lo >= 88:
                svg.append(f'<text x="{(xa + xb) / 2:.1f}" y="{y + 44}" class="ink" font-size="24" font-weight="700" text-anchor="middle" letter-spacing="1.5">KICKS FROM ANYWHERE</text>')
                txt = ""
            else:
                svg.append(f'<text x="{xb + 16:.1f}" y="{y + 43}" class="mut">kicks right away from his own 1 to his own {own_hi}, {txt}</text>')
        for t in range(90, 9, -10):
            xx = x0 + (99 - t) * px
            svg.append(f'<line x1="{xx:.1f}" x2="{xx:.1f}" y1="{y + 56}" y2="{y + 68}" stroke="{CHALK}" stroke-opacity=".4" stroke-width="2"/>')
    page(out_dir, "chart_kick_map", h=460, title="Where the perfect kicker kicks before fourth down", eyebrow="When the kicker takes the 3",
         headline="He kicks early only when pinned<br>near his own goal line.",
         sub="Blue is where the solved strategy kicks a field goal right away, with 10 yards to go, at the opening kickoff of a tied game.",
         svg="".join(svg), foot="No blocked kicks, against an average team. Deep in his own end a turnover or safety costs the most, so the sure 3 wins out.")


def chart_versions(out_dir, nb, wb, rm):
    k = "perfect kicker vs exactly-2 back"
    rows = [("KICKS CAN'T BE BLOCKED", "the headline version", 1 - nb[f"{k} [optimal]"]["win_prob_A"], 1 - nb[f"{k} [real mix]"]["win_prob_A"]),
            ("KICKS CAN BE BLOCKED", "block risk flat beyond 70 yards", 1 - wb[f"{k} [held]"]["win_prob_A"], 1 - rm[f"{k} [held]"]["win_prob_A"]),
            ("KICKS CAN BE BLOCKED", "block risk keeps rising with distance", 1 - wb[f"{k} [trend]"]["win_prob_A"], 1 - rm[f"{k} [trend]"]["win_prob_A"])]
    x0, wpx, lo, hi = 470, 880, 0.40, 0.70
    X = lambda v: x0 + wpx * (v - lo) / (hi - lo)
    svg = []
    for t in (0.40, 0.50, 0.60, 0.70):
        svg.append(f'<line x1="{X(t):.1f}" x2="{X(t):.1f}" y1="60" y2="400" stroke="{CHALK}" stroke-opacity="{0.5 if t == 0.5 else 0.12}" stroke-width="2"/>')
        svg.append(f'<text x="{X(t):.1f}" y="434" class="mut" text-anchor="middle">{100 * t:.0f}%</text>')
    svg.append(f'<text x="{X(0.5) - 12:.1f}" y="50" class="mut" font-size="20" text-anchor="end">kicker favored</text>')
    svg.append(f'<text x="{X(0.5) + 12:.1f}" y="50" class="mut" font-size="20">back favored</text>')
    for i, (a, b, opt, real) in enumerate(rows):
        y = 118 + i * 110
        svg.append(f'<text x="0" y="{y - 4}" class="lab">{a}</text><text x="0" y="{y + 26}" class="mut">{b}</text>')
        svg.append(f'<line x1="{X(real):.1f}" x2="{X(opt):.1f}" y1="{y}" y2="{y}" stroke="{BACK}" stroke-width="6" stroke-opacity=".5"/>')
        svg.append(f'<circle cx="{X(real):.1f}" cy="{y}" r="13" fill="{INK}" stroke="{BACK}" stroke-width="5"/>')
        svg.append(f'<circle cx="{X(opt):.1f}" cy="{y}" r="15" fill="{BACK}"/>')
        svg.append(f'<text x="{X(opt) + 26:.1f}" y="{y + 13}" class="val">{100 * opt:.0f}%</text>')
        svg.append(f'<text x="{X(real) - 26:.1f}" y="{y + 11}" class="mut" font-size="28" text-anchor="end">{100 * real:.0f}%</text>')
    svg.append(f'<circle cx="1150" cy="10" r="11" fill="{BACK}"/><text x="1170" y="18" class="mut" font-size="20">optimal play-calling</text>')
    svg.append(f'<circle cx="1150" cy="-22" r="9" fill="{INK}" stroke="{BACK}" stroke-width="4"/><text x="1170" y="-14" class="mut" font-size="20">real NFL pass and run rates</text>')
    page(out_dir, "chart_versions", h=450, title="The back's head-to-head win chance in every version", eyebrow="Does the answer hold up?",
         headline="The back wins head to head in<br>every version tested.",
         sub="The back's chance to beat the kicker under three assumptions about blocked kicks and two about play-calling.",
         svg="".join(svg), foot="Head-to-head win probability from the exact solve. Every other player on both rosters is league average.")


def chart_assumptions(out_dir):
    cols = [("IN THE MODEL", True, [
                ("Real play outcomes", "ten NFL seasons, 2016 to 2025"),
                ("Penalties, sacks and turnovers", "at their real rates"),
                ("The game clock", "tempo, timeouts, two-minute warning"),
                ("Coaching decisions", "fourth downs, two-point tries, when to kick"),
                ("Kickoffs, punts and overtime", ""),
                ("League-average everything else", "both rosters, both defenses")]),
            ("LEFT OUT ON PURPOSE", False, [
                ("Injuries and fatigue", "both players can go on every snap"),
                ("Suspensions and career length", "one season, every game"),
                ("Blocked kicks", "a separate version adds them"),
                ("New defensive schemes", "the defense can only crowd or clear the line"),
                ("Weather, home field, specific opponents", ""),
                ("Onside kicks, fakes and trick plays", "")])]
    svg = []
    for ci, (head, ok, items) in enumerate(cols):
        x = ci * 732
        svg.append(f'<text x="{x}" y="26" class="lab">{head}</text>')
        svg.append(f'<line x1="{x}" x2="{x + 660}" y1="44" y2="44" stroke="{CHALK}" stroke-opacity=".25" stroke-width="2"/>')
        for k, (a, b) in enumerate(items):
            y = 92 + k * 66
            if ok:
                svg.append(f'<circle cx="{x + 18}" cy="{y - 9}" r="18" fill="{CHALK}"/>'
                           f'<path d="M{x + 9} {y - 9} l7 7 l12 -14" fill="none" stroke="{INK}" stroke-width="4.5" stroke-linecap="round" stroke-linejoin="round"/>')
            else:
                svg.append(f'<circle cx="{x + 18}" cy="{y - 9}" r="16.5" fill="none" stroke="{CHALK2}" stroke-width="3"/>'
                           f'<path d="M{x + 11} {y - 16} l14 14 M{x + 25} {y - 16} l-14 14" fill="none" stroke="{CHALK2}" stroke-width="3.5" stroke-linecap="round"/>')
            svg.append(f'<text x="{x + 52}" y="{y}" font-size="29" font-weight="700" fill="{CHALK}">{a}</text>')
            if b:
                svg.append(f'<text x="{x + 52}" y="{y + 26}" class="mut" font-size="21">{b}</text>')
    page(out_dir, "chart_assumptions", h=480, title="What the model includes and what it leaves out", eyebrow="The rules of the thought experiment",
         headline="Both players never tire, never get hurt<br>and are available on every snap.",
         sub="The question is about one season with the superpower always on. Everything else on the field behaves like the real NFL.",
         svg="".join(svg), foot="Workload is unlimited for both players. Every other player on both rosters is league average.")


def chart_snap_game(out_dir, results):
    ex = json.load(open(f"{results}/sim/snap_examples.json"))["examples"]
    mixed = [e for e in ex if sum(v > 0.02 for v in e["offense_best_mix"].values()) > 1
             and sum(v > 0.02 for v in e["defense_best_mix"].values()) > 1]
    e = mixed[0] if mixed else ex[0]
    off_kicker = e["offense"].startswith("kicker")
    ocol, dcol = (KICK, BACK) if off_kicker else (BACK, KICK)
    table = e["offense_win_prob_by_play_and_box"]
    plays = [p for p in table]
    boxes = [b for b in next(iter(table.values())) if next(iter(table.values()))[b] is not None]
    short = {"light box (6 or fewer)": ("LIGHT BOX", "6 or fewer defenders near the line"),
             "standard box (7)": ("STANDARD BOX", "7 defenders near the line"),
             "stacked box (8 or more)": ("STACKED BOX", "8 or more defenders near the line")}
    x0, cw, y0, rh = 330, 364, 150, 118
    svg = [f'<text x="0" y="26" class="mut" font-size="20">THE OFFENSE CALLS</text>',
           f'<text x="{x0}" y="26" class="mut" font-size="20">THE DEFENSE SHOWS</text>']
    for j, b in enumerate(boxes):
        x = x0 + j * cw
        share = e["defense_best_mix"][b]
        svg.append(f'<text x="{x}" y="62" class="lab">{short[b][0]}</text><text x="{x}" y="88" class="mut" font-size="18">{short[b][1]}</text>')
        svg.append(f'<rect x="{x}" y="102" width="{cw - 24}" height="14" rx="4" fill="{CHALK}" fill-opacity=".10"/>')
        svg.append(f'<rect x="{x}" y="102" width="{(cw - 24) * share:.1f}" height="14" rx="4" fill="{dcol}"/>')
        svg.append(f'<text x="{x}" y="140" class="mut" font-size="19">shown {100 * share:.0f}% of the time</text>')
    for i, pl in enumerate(plays):
        y = y0 + 18 + i * rh
        share = e["offense_best_mix"][pl]
        svg.append(f'<text x="0" y="{y + 30}" class="lab">{pl.upper()}</text>')
        svg.append(f'<rect x="0" y="{y + 44}" width="250" height="14" rx="4" fill="{CHALK}" fill-opacity=".10"/>')
        svg.append(f'<rect x="0" y="{y + 44}" width="{250 * share:.1f}" height="14" rx="4" fill="{ocol}"/>')
        svg.append(f'<text x="0" y="{y + 82}" class="mut" font-size="19">called {100 * share:.0f}% of the time</text>')
        for j, b in enumerate(boxes):
            x = x0 + j * cw
            v = table[pl][b]
            svg.append(f'<rect x="{x}" y="{y}" width="{cw - 24}" height="{rh - 16}" rx="8" fill="{CHALK}" fill-opacity=".08"/>')
            svg.append(f'<text x="{x + (cw - 24) / 2}" y="{y + 68}" class="val" font-size="52" text-anchor="middle">{100 * v:.1f}%</text>')
    val = e["offense_win_prob_by_choice"]["run a play"]
    yr = y0 + 18 + len(plays) * rh + 44
    svg.append(f'<text x="0" y="{yr}" class="val" font-size="46">{100 * val:.1f}%</text>')
    svg.append(f'<text x="150" y="{yr - 2}" class="mut" font-size="24">is the offense\'s chance to win the game when both sides use their best mix. Neither can gain by changing it.</text>')
    dn = ["1st", "2nd", "3rd", "4th"][e["down"] - 1]
    where = "midfield" if e["yards_to_goal"] == 50 else (f"its own {100 - e['yards_to_goal']}" if e["yards_to_goal"] > 50 else f"the opposing {e['yards_to_goal']}")
    h = yr + 20
    page(out_dir, "chart_snap_game", h=max(h, 400), title="How one snap is decided", eyebrow="How the best strategy is found",
         headline="Every snap is a guessing game, and<br>both sides guess as well as possible.",
         sub=f"Example: the {e['offense']} has {dn} and {e['to_go']} at {where}, opening drive, score tied. Each box is the offense's chance to win the game if that call meets that defense.",
         svg="".join(svg), foot="Play outcomes against each box come from real NFL plays. The same calculation is made for every situation in the game.")


def chart_decisions(out_dir):
    """What each coach chooses on a snap. A diagram of the three defensive looks; no data."""
    looks = [("LIGHT BOX", "6 or fewer defenders near the line", 6, "More help against the pass"),
             ("STANDARD BOX", "7 defenders near the line", 7, "The balanced look"),
             ("STACKED BOX", "8 or more defenders near the line", 8, "More help against the run")]
    svg = [f'<text x="0" y="22" class="mut" font-size="20">THE DEFENSE PICKS ONE OF THREE LOOKS</text>']
    for i, (name, gloss, n, note) in enumerate(looks):
        x = i * 488
        w = 430
        svg.append(f'<rect x="{x}" y="84" width="{w}" height="118" rx="10" fill="{CHALK}" fill-opacity=".07"/>')
        svg.append(f'<text x="{x + w - 12}" y="106" class="mut" font-size="16" text-anchor="end">the box</text>')
        svg.append(f'<line x1="{x}" x2="{x + w}" y1="202" y2="202" stroke="{CHALK}" stroke-opacity=".6" stroke-width="2" stroke-dasharray="2 8" stroke-linecap="round"/>')
        front = min(n, 4)
        for k in range(front):
            cx = x + w / 2 + (k - (front - 1) / 2) * 62
            svg.append(f'<circle cx="{cx:.1f}" cy="174" r="15" fill="{CHALK}"/>')
        back = n - front
        for k in range(back):
            cx = x + w / 2 + (k - (back - 1) / 2) * 74
            svg.append(f'<circle cx="{cx:.1f}" cy="126" r="15" fill="{CHALK}"/>')
        for k in range(11 - n):
            cx = x + w / 2 + (k - (11 - n - 1) / 2) * 78
            svg.append(f'<circle cx="{cx:.1f}" cy="58" r="11" fill="none" stroke="{CHALK2}" stroke-width="2.5"/>')
        for k in range(5):
            cx = x + w / 2 + (k - 2) * 46
            svg.append(f'<rect x="{cx - 14:.1f}" y="216" width="28" height="28" rx="6" fill="none" stroke="{CHALK2}" stroke-width="2.5"/>')
        svg.append(f'<text x="{x}" y="286" class="lab">{name}</text>')
        svg.append(f'<text x="{x}" y="314" class="mut" font-size="20">{gloss}</text>')
        svg.append(f'<text x="{x}" y="342" font-size="22" font-weight="700" fill="{CHALK}">{note}</text>')
    svg.append(f'<line x1="0" x2="1424" y1="372" y2="372" stroke="{CHALK}" stroke-opacity=".2" stroke-width="2"/>')
    cols = [("THE OFFENSE PICKS ITS PLAY", "Pass, run, or hand it to the special back"),
            ("OR SKIPS THE PLAY", "Kick a field goal, punt or kneel"),
            ("BETWEEN SNAPS", "How fast to play, when to call timeout, kick or go for two")]
    for i, (a, b) in enumerate(cols):
        x = i * 488
        svg.append(f'<text x="{x}" y="410" class="lab" font-size="20">{a}</text>')
        svg.append(f'<text x="{x}" y="440" class="mut" font-size="21">{b}</text>')
    page(out_dir, "chart_decisions", h=460, title="What each coach decides on every snap", eyebrow="How the best strategy is found",
         headline="Both coaches choose at the same time,<br>and neither sees the other's call.",
         sub="Real NFL plays show how each call fares against each defensive look. The model finds the mix of choices that neither side can beat.",
         svg="".join(svg), foot="Filled circles are defenders in the box, open circles the rest of the defense, squares the offensive line. Every choice is made to maximize the chance of winning the game.")


def main(results, out_dir, with_versions=False):
    out_dir = os.path.abspath(out_dir)
    os.makedirs(out_dir, exist_ok=True)
    sim, games, nb, wb, rm, ak = load(results)
    chart_scoring(out_dir, sim, games)
    chart_margins(out_dir, sim, games)
    chart_always_kick(out_dir, nb, ak)
    chart_kick_map(out_dir, ak)
    if with_versions:
        chart_versions(out_dir, nb, wb, rm)
    chart_assumptions(out_dir)
    chart_decisions(out_dir)
    if os.path.exists(f"{results}/sim/snap_examples.json"):
        chart_snap_game(out_dir, results)
    print("charts written to", out_dir)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], "--versions" in sys.argv)
