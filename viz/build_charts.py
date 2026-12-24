"""Build the README charts from the saved results.

Usage: python3 build_charts.py <results_dir> <out_dir>
Numbers are read from the result files; headlines that state a finding are checked against them where the
script can. Needs Google Chrome (macOS path) to turn each page into a PNG.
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
    head = (f"Both teams score about {round(a)} points." if round(a) == round(b) else
            f"The teams score about {round(a)} and {round(b)} points.")
    fg_share = 3 * rows[1][5] / b
    assert rows[0][4] > rows[1][4] and 0.4 < fg_share < 0.6, "the scoring chart's subtitle no longer matches the data"
    page(out_dir, "chart_scoring", title="How each team scores", eyebrow="How each team scores",
         headline=f"{head}<br>They get there in different ways.",
         sub="The back's team scores more touchdowns and makes most of them worth 8. The kicker's team gets half its points from field goals.",
         svg="".join(svg), foot=f"Averages across {n:,} simulated games, each counted up to the point it was decided. After touchdowns means extra points and two-point tries, plus the rare safety.")


def chart_margins(out_dir, sim, games):
    n = len(games)
    lim = 28                             # the model does not track leads past 28 points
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
    for t in range(-lim, lim + 1, 7):
        x = (t + lim + 0.5) * bw
        lab = "tie" if t == 0 else (f"{abs(t)}+" if abs(t) == lim else str(abs(t)))
        svg.append(f'<text x="{x:.1f}" y="{base + 34}" class="mut" text-anchor="middle">{lab}</text>')
    svg.append(f'<text x="0" y="{base + 70}" class="lab" font-size="20">KICKER\'S TEAM WINS BY</text>')
    svg.append(f'<text x="1424" y="{base + 70}" class="lab" font-size="20" text-anchor="end">BACK\'S TEAM WINS BY</text>')
    pb, pa, tie = sim["B_wins_in_regulation"], sim["A_wins_in_regulation"], sim["tied_after_regulation"]
    svg.append(chip(1090, 70, BACK) + f'<text x="1124" y="72" class="val" font-size="64">{100 * pb:.0f}%</text><text x="1126" y="104" class="mut">of games won by the back\'s team</text>')
    svg.append(chip(40, 70, KICK) + f'<text x="74" y="72" class="val" font-size="64">{100 * pa:.0f}%</text><text x="76" y="104" class="mut">won by the kicker\'s team</text>')
    svg.append(f'<text x="712" y="40" class="mut" text-anchor="middle">{100 * tie:.0f}% tied, go to overtime</text>')
    wb, wa = sim["when_B_wins"], sim["when_A_wins"]
    assert pb > pa and wa["median_margin"] > wb["median_margin"], "the margins chart's headline no longer matches the data"
    page(out_dir, "chart_margins", title="Winning margins across the simulated games", eyebrow="Winning margins",
         headline="The back wins more often.<br>The kicker wins bigger.",
         sub=(f"Half of the back's team's wins are by {wb['median_margin']:.0f} points or fewer. "
              f"For the kicker's team the halfway mark is {wa['median_margin']:.0f} points."),
         svg="".join(svg), foot=f"{n:,} simulated games, each scored up to the point it was decided. The model does not track leads past {lim} points, so bigger margins are grouped at the ends.")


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
         headline=f"Kicking on every snap costs the<br>kicker's team about {words.get(lost, str(lost))} wins a season.",
         eyebrow_r="The perfect kicker's team",
         sub="He can still kick on 4th down, so three tries at a touchdown first cost little. Kicking at once also hands the ball back.",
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
                svg.append(f'<text x="{xb + 16:.1f}" y="{y + 43}" class="mut">kicks right away inside his own {own_hi + 1}</text>')
        for t in range(90, 9, -10):
            xx = x0 + (99 - t) * px
            svg.append(f'<line x1="{xx:.1f}" x2="{xx:.1f}" y1="{y + 56}" y2="{y + 68}" stroke="{CHALK}" stroke-opacity=".4" stroke-width="2"/>')
    page(out_dir, "chart_kick_map", h=460, title="Where the perfect kicker kicks before fourth down", eyebrow="When the kicker takes the 3",
         eyebrow_r="Perfect kicker vs an average team",
         headline="Early in a game he kicks before 4th down<br>only when pinned near his own goal line.",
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


def chart_floor(out_dir, nb):
    FLOOR = "#00a888"
    f_avg = nb["floor-2 back vs average team [optimal]"]["win_prob_A"]
    f_k = 1 - nb["perfect kicker vs floor-2 back [optimal]"]["win_prob_A"]
    b_avg = nb["exactly-2 back vs average team [optimal]"]["win_prob_A"]
    k_avg = nb["perfect kicker vs average team [optimal]"]["win_prob_A"]
    b_k = 1 - nb["perfect kicker vs exactly-2 back [optimal]"]["win_prob_A"]
    x0, wpx = 330, 760
    svg = [f'<text x="0" y="22" class="lab">PROJECTED WINS IN A 17-GAME SEASON</text>']
    xa = x0 + wpx * 0.5
    svg.append(f'<text x="{xa:.1f}" y="22" class="mut" font-size="20" text-anchor="middle">average team, 8.5</text>')
    rows = [("EXACTLY-2 BACK", BACK, b_avg), ("PERFECT KICKER", KICK, k_avg), ("2-YARD-FLOOR BACK", FLOOR, f_avg)]
    for i, (name, col, p) in enumerate(rows):
        y = 42 + i * 66
        w = wpx * p
        svg.append(chip(0, y + 35, col) + f'<text x="34" y="{y + 35}" class="lab">{name}</text>')
        svg.append(f'<rect x="{x0}" y="{y}" width="{w:.1f}" height="50" rx="6" fill="{col}"/>')
        svg.append(f'<text x="{x0 + w + 18:.1f}" y="{y + 39}" class="val">{17 * p:.1f}</text>')
        svg.append(f'<text x="1424" y="{y + 35}" class="mut" text-anchor="end">beats an average team {100 * p:.0f}%</text>')
    svg.append(f'<line x1="{xa:.1f}" x2="{xa:.1f}" y1="34" y2="{42 + 2 * 66 + 58}" stroke="{INK}" stroke-opacity=".75" stroke-width="3" stroke-dasharray="3 7"/>')
    y1 = 292
    svg.append(f'<text x="0" y="{y1}" class="lab">HEAD TO HEAD AGAINST THE PERFECT KICKER</text>')
    for i, (name, col, p) in enumerate((("EXACTLY-2 BACK", BACK, b_k), ("2-YARD-FLOOR BACK", FLOOR, f_k))):
        y = y1 + 22 + i * 78
        full = 1094
        w = (full - 3) * p
        svg.append(chip(0, y + 40, col) + f'<text x="34" y="{y + 40}" class="lab">{name}</text>')
        svg.append(f'<rect x="{x0}" y="{y}" width="{w:.1f}" height="60" rx="6" fill="{col}"/>')
        svg.append(f'<rect x="{x0 + w + 3:.1f}" y="{y}" width="{full - 3 - w:.1f}" height="60" rx="6" fill="{KICK}"/>')
        svg.append(f'<text x="{x0 + 18}" y="{y + 44}" class="val ink">{100 * p:.0f}%</text>')
        svg.append(f'<text x="{x0 + full - 18}" y="{y + 44}" class="val ink" text-anchor="end">{100 * (1 - p):.0f}%</text>')
    svg.append(f'<text x="{x0 + 1094}" y="{y1}" class="mut" font-size="20" text-anchor="end">perfect kicker</text>')
    best = f_avg > max(b_avg, k_avg) and f_k > 0.5
    page(out_dir, "chart_floor", h=470, title="A back with a 2-yard floor compared with the two original players", eyebrow="What if the back could break long runs?",
         eyebrow_r="The 2-yard-floor back",
         headline=("Swap the cap for a floor and the back's<br>team wins the most games of the three." if best
                   else "A 2-yard floor makes the back<br>a different player."),
         sub="A third player: a league-average back whose carries can never gain less than 2 yards but can still break long runs.",
         svg="".join(svg), foot="Exact solve, no blocked kicks. The 2-yard-floor back's carries are real NFL carries with any gain under 2 raised to 2. He still fumbles at the real rate.")


def chart_no_two_point(out_dir, nb, n2):
    """The exactly-2 back kept off two-point tries, next to the headline version."""
    m, rates = n2["matchups"], n2["rates_after_a_touchdown"]
    b_avg = nb["exactly-2 back vs average team [optimal]"]["win_prob_A"]
    k_avg = nb["perfect kicker vs average team [optimal]"]["win_prob_A"]
    b_k = 1 - nb["perfect kicker vs exactly-2 back [optimal]"]["win_prob_A"]
    off = "exactly-2 back kept off two-point tries"
    n_avg = m[f"{off} vs average team [optimal, no blocked kicks]"]["win_prob_A"]
    n_k = 1 - m[f"perfect kicker vs {off} [optimal, no blocked kicks]"]["win_prob_A"]
    x0, wpx = 410, 700
    svg = [f'<text x="0" y="22" class="lab">PROJECTED WINS IN A 17-GAME SEASON</text>']
    xa = x0 + wpx * 0.5
    svg.append(f'<text x="{xa:.1f}" y="22" class="mut" font-size="20" text-anchor="middle">average team, 8.5</text>')
    rows = [("BACK TAKES THE TRIES", BACK, b_avg), ("BACK KEPT OFF THE TRIES", BACK, n_avg), ("PERFECT KICKER", KICK, k_avg)]
    for i, (name, col, p) in enumerate(rows):
        y = 42 + i * 66
        w = wpx * p
        svg.append(chip(0, y + 35, col) + f'<text x="34" y="{y + 35}" class="lab">{name}</text>')
        svg.append(f'<rect x="{x0}" y="{y}" width="{w:.1f}" height="50" rx="6" fill="{col}"/>')
        svg.append(f'<text x="{x0 + w + 18:.1f}" y="{y + 39}" class="val">{17 * p:.1f}</text>')
        svg.append(f'<text x="1424" y="{y + 35}" class="mut" text-anchor="end">beats an average team {100 * p:.0f}%</text>')
    svg.append(f'<line x1="{xa:.1f}" x2="{xa:.1f}" y1="34" y2="{42 + 2 * 66 + 58}" stroke="{INK}" stroke-opacity=".75" stroke-width="3" stroke-dasharray="3 7"/>')
    y1 = 292
    svg.append(f'<text x="0" y="{y1}" class="lab">THE BACK HEAD TO HEAD AGAINST THE PERFECT KICKER</text>')
    full = 1014
    for i, (name, p) in enumerate((("BACK TAKES THE TRIES", b_k), ("BACK KEPT OFF THE TRIES", n_k))):
        y = y1 + 22 + i * 78
        w = (full - 3) * p
        svg.append(chip(0, y + 40, BACK) + f'<text x="34" y="{y + 40}" class="lab">{name}</text>')
        svg.append(f'<rect x="{x0}" y="{y}" width="{w:.1f}" height="60" rx="6" fill="{BACK}"/>')
        svg.append(f'<rect x="{x0 + w + 3:.1f}" y="{y}" width="{full - 3 - w:.1f}" height="60" rx="6" fill="{KICK}"/>')
        svg.append(f'<text x="{x0 + 18}" y="{y + 44}" class="val ink">{100 * p:.0f}%</text>')
        svg.append(f'<text x="{x0 + full - 18}" y="{y + 44}" class="val ink" text-anchor="end">{100 * (1 - p):.0f}%</text>')
    svg.append(f'<text x="{x0 + full}" y="{y1}" class="mut" font-size="20" text-anchor="end">perfect kicker</text>')
    assert n_k < b_k and n_avg < b_avg, "losing the two-point try should not help the back"
    if n_k < 0.5:
        headline = "Keep the back off 2-point tries and<br>the kicker wins head to head."
    else:
        headline = "Kept off 2-point tries, the back<br>still wins head to head."
    page(out_dir, "chart_no_two_point", h=470, title="The exactly-2 back kept off two-point tries", eyebrow="What if the back could not take the 2-point try?",
         headline=headline,
         sub="Same model, except that after a touchdown the back's team must kick the extra point or go for 2 with its other players.",
         svg="".join(svg),
         foot=(f"Exact solve, no blocked kicks. Real NFL rates after a touchdown: extra point {100 * rates['extra_point_good']:.0f}%, "
               f"2-point try {100 * rates['two_point_try_ordinary_players']:.0f}%. With the back, the 2-point try works {100 * rates['two_point_try_exactly_2_back']:.0f}% of the time."))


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


GO, FGC, PUNT = "#00a888", "#d28e05", "#5d6d63"


def chart_fourth_down(out_dir, tables):
    grids = tables["fourth_down"]["choice"]
    edges = tables["fourth_down"]["edge_over_next_best_choice"]
    CLOSE = 0.5                          # a call within this many points of the next best is drawn lighter
    cols = {0: GO, 1: FGC, 2: PUNT}
    pw, rh, top = 672, 25, 74
    cw = pw / 99.0
    svg = []
    for pi, (team, key, tcol) in enumerate((("EXACTLY-2 BACK'S TEAM", "back's team", BACK), ("PERFECT KICKER'S TEAM", "kicker's team", KICK))):
        x0 = pi * 752
        svg.append(chip(x0 + 44, 30, tcol) + f'<text x="{x0 + 78}" y="30" class="lab">{team}</text>')
        for r, row in enumerate(grids[key]):
            y = top + r * rh
            c0, start = None, 0
            # left to right: own goal line to the opposing goal line; a cell is its choice and whether it is a close call
            cells = [(row[99 - 1 - k], edges[key][r][99 - 1 - k] < CLOSE) for k in range(99)]
            for k in range(100):
                c = cells[k] if k < 99 else None
                if c != c0:
                    if c0 is not None and c0[0] >= 0:
                        svg.append(f'<rect x="{x0 + 44 + start * cw:.1f}" y="{y}" width="{(k - start) * cw + 0.4:.1f}" height="{rh - 2}" '
                                   f'fill="{cols[c0[0]]}" fill-opacity="{0.42 if c0[1] else 1}"/>')
                    c0, start = c, k
            if r in (0, 4, 9, 14):
                svg.append(f'<text x="{x0 + 34}" y="{y + 18}" class="mut" font-size="18" text-anchor="end">{r + 1}</text>')
        yb = top + 15 * rh + 22
        for t, lab, anchor in ((0, "own goal line", "start"), (49.5, "midfield", "middle"), (99, "opposing goal line", "end")):
            svg.append(f'<text x="{x0 + 44 + t * cw:.1f}" y="{yb}" class="mut" font-size="18" text-anchor="{anchor}">{lab}</text>')
        svg.append(f'<text x="{x0}" y="{top - 14}" class="mut" font-size="16">YARDS TO GO</text>')
    ly = top + 15 * rh + 70
    lx = 44
    for col, lab in ((GO, "GO FOR IT"), (FGC, "KICK A FIELD GOAL"), (PUNT, "PUNT")):
        svg.append(f'<rect x="{lx}" y="{ly - 20}" width="22" height="22" rx="5" fill="{col}"/><text x="{lx + 34}" y="{ly}" class="lab" font-size="20">{lab}</text>')
        lx += 80 + 13.5 * len(lab)
    svg.append(f'<rect x="{lx}" y="{ly - 20}" width="22" height="22" rx="5" fill="{GO}" fill-opacity=".42"/>'
               f'<rect x="{lx + 26}" y="{ly - 20}" width="22" height="22" rx="5" fill="{FGC}" fill-opacity=".42"/>'
               f'<text x="{lx + 60}" y="{ly}" class="lab" font-size="20">DIMMED: A CLOSE CALL</text>')
    page(out_dir, "chart_fourth_down", h=ly + 16, title="Fourth-down choices for both teams", eyebrow="Fourth down",
         headline="On fourth down the back's team goes for it<br>and the kicker's team takes the points.",
         sub="The best fourth-down choice from every spot on the field, at the opening kickoff of a tied game.",
         svg="".join(svg), foot="Solved strategies, no blocked kicks. A close call is one where the next best choice is within half a point of win probability.")


def chart_wp_game(out_dir, results):
    g = json.load(open(f"{results}/sim/typical_game.json"))
    tick = g["tick_seconds"]
    x0, x1, y0, y1 = 70, 1424, 20, 420
    X = lambda sec: x0 + (x1 - x0) * sec / 3600.0
    Y = lambda wp_back: y1 - (y1 - y0) * wp_back
    pts, marks = [], []
    final = None
    for p in g["plays"]:
        if p["row_type"] == 3:
            final = (p["points_A"], p["points_B"])
            continue
        sec = (p["half"] - 1) * 1800 + (360 * tick - max(p["ticks_left"], 0) * tick)
        pts.append((sec, 1 - p["win_prob_A"]))
        if p["row_type"] == 0 and p["event"] in (3, 4, 5):
            scorer = p["offense"] if p["event"] in (3, 4) else 1 - p["offense"]
            marks.append((sec, "fg" if p["event"] == 4 else "td", scorer))
    pts.append((3600, 1.0 if final[1] > final[0] else 0.0))
    svg = []
    for q in range(5):
        svg.append(f'<line x1="{X(q * 900):.1f}" x2="{X(q * 900):.1f}" y1="{y0}" y2="{y1}" stroke="{CHALK}" stroke-opacity=".12" stroke-width="2"/>')
        if q < 4:
            svg.append(f'<text x="{X(q * 900 + 450):.1f}" y="{y1 + 34}" class="mut" text-anchor="middle">{["1st", "2nd", "3rd", "4th"][q]} quarter</text>')
    for v in (0, 0.5, 1):
        svg.append(f'<line x1="{x0}" x2="{x1}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" stroke="{CHALK}" stroke-opacity="{0.45 if v == 0.5 else 0.12}" stroke-width="2"/>')
        svg.append(f'<text x="{x0 - 12}" y="{Y(v) + 7:.1f}" class="mut" font-size="20" text-anchor="end">{100 * v:.0f}%</text>')
    mid = Y(0.5)
    path = " ".join(f"{X(t):.1f},{Y(w):.1f}" for t, w in pts)
    svg.append(f'<clipPath id="up"><rect x="{x0}" y="{y0}" width="{x1 - x0}" height="{mid - y0}"/></clipPath><clipPath id="dn"><rect x="{x0}" y="{mid}" width="{x1 - x0}" height="{y1 - mid}"/></clipPath>')
    area = f"{X(0):.1f},{mid:.1f} {path} {X(3600):.1f},{mid:.1f}"
    svg.append(f'<polygon points="{area}" fill="{BACK}" fill-opacity=".45" clip-path="url(#up)"/><polygon points="{area}" fill="{KICK}" fill-opacity=".45" clip-path="url(#dn)"/>')
    svg.append(f'<polyline points="{path}" fill="none" stroke="{CHALK}" stroke-width="3" stroke-linejoin="round"/>')
    wp_at = dict(pts)
    for sec, kind, team in marks:
        col = BACK if team == 1 else KICK
        later = [w for t, w in pts if t > sec]
        yv = Y(later[0] if later else pts[-1][1])
        if kind == "td":
            svg.append(f'<circle cx="{X(sec):.1f}" cy="{yv:.1f}" r="10" fill="{col}" stroke="{INK}" stroke-width="2.5"/>')
        else:
            svg.append(f'<rect x="{X(sec) - 7:.1f}" y="{yv - 7:.1f}" width="14" height="14" fill="{col}" stroke="{INK}" stroke-width="2.5"/>')
    svg.append(f'<text x="{x0 + 14}" y="{y0 + 26}" class="lab" font-size="18">BACK\'S TEAM FAVORED</text><text x="{x0 + 14}" y="{y1 - 12}" class="lab" font-size="18">KICKER\'S TEAM FAVORED</text>')
    lx = 880
    svg.append(f'<circle cx="{lx}" cy="{y1 + 62}" r="9" fill="{CHALK2}"/><text x="{lx + 18}" y="{y1 + 69}" class="mut" font-size="20">touchdown</text>'
               f'<rect x="{lx + 150}" y="{y1 + 55}" width="14" height="14" fill="{CHALK2}"/><text x="{lx + 174}" y="{y1 + 69}" class="mut" font-size="20">field goal</text>'
               + chip(lx + 300, y1 + 73, BACK) + f'<text x="{lx + 330}" y="{y1 + 69}" class="mut" font-size="20">back</text>'
               + chip(lx + 400, y1 + 73, KICK) + f'<text x="{lx + 430}" y="{y1 + 69}" class="mut" font-size="20">kicker</text>')
    lead = sum(1 for (t, w) in pts if w > 0.5) / len(pts)
    page(out_dir, "chart_wp_game", h=y1 + 84, title="Win probability through the typical simulated game", eyebrow="The typical game, play by play",
         headline=f"The typical game ended back {final[1]}, kicker {final[0]}.<br>Here is how the chance to win moved.",
         sub=f"Chance to win after every play of simulated game {g['sim_number']:,} of {g['of_games']:,}: the back's-team win closest to the median box score.",
         svg="".join(svg), foot="The line is the back's team's chance to win under the solved strategies. Each mark is a score by the team shown.")


def _binom(n, p):
    from math import comb
    return [comb(n, k) * p ** k * (1 - p) ** (n - k) for k in range(n + 1)]


def chart_season(out_dir, nb):
    pk = nb["perfect kicker vs average team [optimal]"]["win_prob_A"]
    pb = nb["exactly-2 back vs average team [optimal]"]["win_prob_A"]
    dk, db = _binom(17, pk), _binom(17, pb)
    lo = 8
    top = max(max(dk), max(db))
    x0, gw, base, hgt = 20, 104, 400, 330
    svg = [f'<line x1="0" x2="{x0 + (18 - lo) * gw}" y1="{base}" y2="{base}" stroke="{CHALK}" stroke-opacity=".35" stroke-width="2"/>']
    for k in range(lo, 18):
        x = x0 + (k - lo) * gw
        for j, (dist, col) in enumerate(((db, BACK), (dk, KICK))):
            h = hgt * dist[k] / top
            svg.append(f'<rect x="{x + j * 44}" y="{base - h:.1f}" width="40" height="{h:.1f}" rx="5" fill="{col}"/>')
            if dist[k] >= 0.10:
                svg.append(f'<text x="{x + j * 44 + 20}" y="{base - h - 10:.1f}" class="mut" font-size="19" text-anchor="middle">{100 * dist[k]:.0f}%</text>')
        svg.append(f'<text x="{x + 42}" y="{base + 34}" class="lab" font-size="22" text-anchor="middle">{k}</text>')
    svg.append(f'<text x="{x0 + (18 - lo) * gw / 2:.0f}" y="{base + 70}" class="mut" text-anchor="middle">wins in a 17-game season</text>')
    rx = x0 + (18 - lo) * gw + 40
    for i, (name, col, p, dist) in enumerate((("EXACTLY-2 BACK", BACK, pb, db), ("PERFECT KICKER", KICK, pk, dk))):
        y = 60 + i * 150
        svg.append(chip(rx, y, col) + f'<text x="{rx + 34}" y="{y}" class="lab">{name}</text>')
        svg.append(f'<text x="{rx}" y="{y + 52}" class="val" font-size="48">{17 * p:.1f} wins</text>')
        svg.append(f'<text x="{rx}" y="{y + 82}" class="mut" font-size="21">on average, {100 * sum(dist[14:]):.0f}% chance of 14 or more</text>')
    page(out_dir, "chart_season", h=base + 84, title="Chance of each win total over a 17-game season", eyebrow="A full season",
         headline=f"Both teams win about {17 * pb:.0f} or {17 * pk:.0f} games a season.<br>The kicker's team wins a little more.",
         sub="Chance of each win total against a schedule of average teams.",
         svg="".join(svg), foot="Each game is treated as an independent game against an average team, using the solved win chances with no blocked kicks.")


def chart_fg_distance(out_dir, tables):
    sim_d = tables["usage"]["kicker_field_goal_tries"]
    real = tables["real_field_goal_tries"]
    bins = list(range(15, 120, 5))
    def shares(by):
        tot = sum(by)
        return [sum(by[b:b + 5]) / tot for b in bins]
    a, r = shares(sim_d["by_distance"]), shares(real["by_distance"])
    top = max(max(a), max(r))
    x0, bw, base, hgt = 0, 1424 / len(bins), 400, 340
    svg = [f'<line x1="0" x2="1424" y1="{base}" y2="{base}" stroke="{CHALK}" stroke-opacity=".35" stroke-width="2"/>']
    for i, b in enumerate(bins):
        x = x0 + i * bw
        h = hgt * a[i] / top
        svg.append(f'<rect x="{x + 4:.1f}" y="{base - h:.1f}" width="{bw - 8:.1f}" height="{h:.1f}" rx="5" fill="{KICK}"/>')
        hr = hgt * r[i] / top
        if r[i] > 0.0005:
            svg.append(f'<rect x="{x + 12:.1f}" y="{base - hr:.1f}" width="{bw - 24:.1f}" height="{hr:.1f}" rx="3" fill="none" stroke="{CHALK}" stroke-width="2.5" stroke-dasharray="1 0"/>')
        if b % 10 == 0:
            svg.append(f'<text x="{x + bw / 2:.1f}" y="{base + 32}" class="mut" font-size="20" text-anchor="middle">{b}</text>')
    svg.append(f'<text x="712" y="{base + 68}" class="mut" text-anchor="middle">length of the field goal try, in yards</text>')
    lx = 880
    svg.append(f'<rect x="{lx}" y="26" width="26" height="22" rx="5" fill="{KICK}"/><text x="{lx + 38}" y="45" class="mut">the perfect kicker, simulated</text>'
               f'<rect x="{lx + 2}" y="64" width="22" height="20" rx="3" fill="none" stroke="{CHALK}" stroke-width="2.5"/><text x="{lx + 38}" y="82" class="mut">real NFL kicks, 2016 to 2025</text>')
    page(out_dir, "chart_fg_distance", h=base + 84, title="Length of the perfect kicker's field goal tries", eyebrow="How the kicker gets used",
         headline=f"His typical field goal is from {sim_d['median_distance']:.0f} yards.<br>The longest real one made is {real['longest_made']}.",
         sub=f"He tries {sim_d['per_game']:.1f} a game and {100 * sim_d['share_60_or_longer']:.0f}% are from 60 yards or longer. For real NFL kickers that share is {100 * real['share_60_or_longer']:.0f}%.",
         svg="".join(svg), foot=f"{tables['usage']['games']:,} simulated games, each counted up to the point it was decided, and {real['tries']:,} real field goal tries. Bars are the share of tries in each 5-yard range, labeled by where the range starts.")


def chart_back_usage(out_dir, tables):
    u = tables["usage"]                      # each game is counted only up to the point it was decided
    snaps = u["back_team_snaps_by_down_and_to_go"]
    carries = u["back_carries_by_down_and_to_go"]
    x0, cw, y0, rh = 150, 124, 64, 96
    svg = [f'<text x="{x0}" y="16" class="mut" font-size="18">YARDS TO GO</text>']
    for c in range(10):
        svg.append(f'<text x="{x0 + c * cw + (cw - 8) / 2:.0f}" y="{y0 - 2}" class="lab" font-size="20" text-anchor="middle" dy="-6">{c + 1}</text>')
    for d in range(4):
        y = y0 + 18 + d * rh
        svg.append(f'<text x="0" y="{y + 54}" class="lab">{["1ST", "2ND", "3RD", "4TH"][d]} DOWN</text>')
        for c in range(10):
            share = carries[d][c] / max(snaps[d][c], 1)
            x = x0 + c * cw
            svg.append(f'<rect x="{x}" y="{y}" width="{cw - 8}" height="{rh - 8}" rx="7" fill="{CHALK}" fill-opacity=".07"/>')
            svg.append(f'<rect x="{x}" y="{y}" width="{cw - 8}" height="{rh - 8}" rx="7" fill="{BACK}" fill-opacity="{share:.3f}"/>')
            tc = INK if share > 0.6 else CHALK
            svg.append(f'<text x="{x + (cw - 8) / 2:.0f}" y="{y + 56}" font-size="34" font-weight="900" fill="{tc}" text-anchor="middle">{100 * share:.0f}%</text>')
    page(out_dir, "chart_back_usage", h=y0 + 18 + 4 * rh + 6, title="How often the exactly-2 back carries, by down and distance", eyebrow="How the back gets used",
         headline="The back gets the ball when 2 yards a carry<br>is sure to reach the line to gain.",
         sub=f"Share of his team's snaps where he carries, by down and yards to go. That is about {u['calls_per_game']["back's team"]['exactly-2 back carry']:.0f} carries a game.",
         svg="".join(svg), foot=f"{u['games']:,} simulated games against the perfect kicker's team, each counted up to the point it was decided. The small shares beyond his reach come at the end of a half or late with a big lead.")


def main(results, out_dir):
    out_dir = os.path.abspath(out_dir)
    os.makedirs(out_dir, exist_ok=True)
    sim, games, nb, wb, rm, ak = load(results)
    chart_scoring(out_dir, sim, games)
    chart_margins(out_dir, sim, games)
    chart_always_kick(out_dir, nb, ak)
    chart_kick_map(out_dir, ak)
    chart_versions(out_dir, nb, wb, rm)
    if "floor-2 back vs average team [optimal]" in nb:
        chart_floor(out_dir, nb)
    if os.path.exists(f"{results}/no_two_point_back.json"):
        chart_no_two_point(out_dir, nb, json.load(open(f"{results}/no_two_point_back.json")))
    chart_assumptions(out_dir)
    chart_decisions(out_dir)
    if os.path.exists(f"{results}/sim/snap_examples.json"):
        chart_snap_game(out_dir, results)
    chart_wp_game(out_dir, results)
    chart_season(out_dir, nb)
    if os.path.exists(f"{results}/sim/chart_tables.json"):
        tables = json.load(open(f"{results}/sim/chart_tables.json"))
        chart_fourth_down(out_dir, tables)
        chart_fg_distance(out_dir, tables)
        chart_back_usage(out_dir, tables)
    print("charts written to", out_dir)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
