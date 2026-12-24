"""Draw the typical simulated game as video frames, then build a GIF and (on macOS) an MP4.

Usage: python3 make_video.py <results/sim dir> <out_dir> [frames_dir]
Needs Pillow. The MP4 step uses the Swift script next to this file and is skipped if Swift is missing.
"""
import os
import sys
import copy
import json
import math
import shutil
import subprocess
from multiprocessing import Pool

from PIL import Image, ImageDraw, ImageFont

W, H, SS, FPS = 1280, 720, 2, 20
TURF, CHALK, CHALK2, INK = (13, 31, 23), (244, 241, 230), (159, 176, 164), (13, 31, 23)
BACK, KICK, GOLD = (231, 102, 36), (51, 140, 237), (242, 201, 76)
COND = "/System/Library/Fonts/Avenir Next Condensed.ttc"
FACE = {"bold": 0, "demi": 2, "medium": 5, "heavy": 8}
NAME = {0: "PERFECT KICKER", 1: "EXACTLY-2 BACK"}
SHORT = {0: "Kicker team", 1: "Back team"}
COL = {0: KICK, 1: BACK}

# field geometry: a trapezoid, far sideline on top. u = yards from the left goal line (-10 to 110), v = 0 far to 1 near
YF, YN = 204, 540
XF0, XF1, XN0, XN1 = 318, 962, 110, 1170

_fonts = {}


def font(size, weight="bold"):
    k = (size, weight)
    if k not in _fonts:
        _fonts[k] = ImageFont.truetype(COND, int(round(size * SS)), index=FACE[weight])
    return _fonts[k]


def proj(u, v):
    f = (u + 10) / 120.0
    xf = XF0 + f * (XF1 - XF0)
    xn = XN0 + f * (XN1 - XN0)
    return (xf + (xn - xf) * v, YF + (YN - YF) * v)


def S(p):
    return (p[0] * SS, p[1] * SS)


def spot_u(o, x):
    """Left-to-right position of a ball that is x yards from the goal the offense attacks.
    The back's team (1) attacks the right end zone, the kicker's team (0) the left one."""
    return 100 - x if o == 1 else x


def text(d, xy, s, size, weight="bold", fill=CHALK, anchor="la", track=0.0):
    f = font(size, weight)
    if not track:
        d.text(S(xy), s, font=f, fill=fill, anchor=anchor)
        return f.getlength(s) / SS
    total = sum(f.getlength(c) for c in s) / SS + track * (len(s) - 1)
    x = xy[0]
    if anchor[0] == "m":
        x -= total / 2
    elif anchor[0] == "r":
        x -= total
    for c in s:
        d.text(S((x, xy[1])), c, font=f, fill=fill, anchor="l" + anchor[1])
        x += f.getlength(c) / SS + track
    return total


def width(s, size, weight="bold", track=0.0):
    f = font(size, weight)
    return sum(f.getlength(c) for c in s) / SS + track * (len(s) - 1) if track else f.getlength(s) / SS


def rrect(d, box, r, fill=None, outline=None, w=1):
    d.rounded_rectangle([box[0] * SS, box[1] * SS, box[2] * SS, box[3] * SS], radius=r * SS, fill=fill,
                        outline=outline, width=int(w * SS))


def mix(c1, c2, t):
    return tuple(int(round(a + (b - a) * t)) for a, b in zip(c1, c2))


# ---------------------------------------------------------------- static background

def background():
    img = Image.new("RGB", (W * SS, H * SS), TURF)
    px = img.load()
    for y in range(H * SS):
        t = y / (H * SS)
        base = mix((15, 35, 26), (9, 23, 17), t)
        for x in range(0, W * SS):
            px[x, y] = base
    glow = Image.new("L", (W * SS, H * SS), 0)
    gd = ImageDraw.Draw(glow)
    for i in range(60):
        r = (60 - i) / 60.0
        gd.ellipse([W * SS * 0.5 - 900 * SS * r, -340 * SS * r, W * SS * 0.5 + 900 * SS * r, 420 * SS * r],
                   fill=int(26 * (i / 60.0)))
    img = Image.composite(Image.new("RGB", img.size, (40, 66, 52)), img, glow)
    d = ImageDraw.Draw(img, "RGBA")
    # end zones and turf stripes
    d.polygon([S(proj(-10, 0)), S(proj(0, 0)), S(proj(0, 1)), S(proj(-10, 1))], fill=BACK)
    d.polygon([S(proj(100, 0)), S(proj(110, 0)), S(proj(110, 1)), S(proj(100, 1))], fill=KICK)
    for k in range(20):
        g = (24, 68, 46) if k % 2 == 0 else (28, 77, 52)
        d.polygon([S(proj(k * 5, 0)), S(proj(k * 5 + 5, 0)), S(proj(k * 5 + 5, 1)), S(proj(k * 5, 1))], fill=g)
    for yd in range(0, 101, 5):
        a = 150 if yd % 10 == 0 else 70
        d.line([S(proj(yd, 0)), S(proj(yd, 1))], fill=CHALK + (a,), width=int((2.2 if yd % 10 == 0 else 1.4) * SS))
    for yd in range(1, 100):
        for v0 in (0.36, 0.64):
            d.line([S(proj(yd, v0 - 0.012)), S(proj(yd, v0 + 0.012))], fill=CHALK + (90,), width=SS)
    d.line([S(proj(-10, 0)), S(proj(110, 0)), S(proj(110, 1)), S(proj(-10, 1)), S(proj(-10, 0))], fill=CHALK + (190,),
           width=int(2.5 * SS))
    yardfont = ImageFont.truetype("/System/Library/Fonts/Supplemental/DIN Condensed Bold.ttf", 25 * SS)
    for yd in range(10, 100, 10):
        n = str(yd if yd <= 50 else 100 - yd)
        x, y = proj(yd, 0.87)
        d.text(S((x - 4, y)), n[0], font=yardfont, fill=CHALK + (170,), anchor="rm")
        d.text(S((x + 4, y)), n[1], font=yardfont, fill=CHALK + (170,), anchor="lm")
    for u, c, nm in ((-5, INK, "BACK"), (105, INK, "KICKER")):
        x, y = proj(u, 0.5)
        lab = Image.new("RGBA", (int(220 * SS), int(34 * SS)), (0, 0, 0, 0))
        ld = ImageDraw.Draw(lab)
        f = font(22, "heavy")
        ld.text((lab.width / 2, lab.height / 2), nm, font=f, fill=c + (190,), anchor="mm")
        lab = lab.rotate(90 if u < 0 else -90, expand=True, resample=Image.BICUBIC)
        img.paste(lab, (int(x * SS - lab.width / 2), int(y * SS - lab.height / 2)), lab)
    # goalposts stand at the back of each end zone
    for u in (-10, 110):
        x, y = proj(u, 0.5)
        d.line([S((x, y)), S((x, y - 26))], fill=GOLD, width=3 * SS)
        d.line([S((x - 13, y - 26)), S((x + 13, y - 26))], fill=GOLD, width=3 * SS)
        d.line([S((x - 13, y - 26)), S((x - 13, y - 56))], fill=GOLD, width=3 * SS)
        d.line([S((x + 13, y - 26)), S((x + 13, y - 56))], fill=GOLD, width=3 * SS)
    return img


# ---------------------------------------------------------------- the game as a list of beats

def clock_label(half, ticks, tick_s):
    secs = max(ticks, 0) * tick_s
    if secs > 900:
        q, secs = (1 if half == 1 else 3), secs - 900
    else:
        q = 2 if half == 1 else 4
    return f"Q{q}", f"{secs // 60}:{secs % 60:02d}"


def spot_label(x):
    return "MIDFIELD" if x == 50 else (f"OWN {100 - x}" if x > 50 else f"OPP {x}")


def down_label(d, y, x):
    return ["1ST", "2ND", "3RD", "4TH"][d - 1] + " & " + ("GOAL" if y >= x else str(y))


def describe(p):
    """Caption and tags for one snap, using what the real play behind the outcome was."""
    act, et, net, fl, o, x = p["action"], p["event"], p["net"], p["flags"], p["offense"], p["yards_to_goal"]
    det = p.get("detail", 0)
    tags = []
    gain = (f"gain of {net}" if net > 0 else ("no gain" if net == 0 else f"loss of {-net}"))
    turnover = bool(fl & 16) or et == 5
    if act == 3:
        cap = f"Field goal from {x + 18} yards is " + ("good" if et == 4 else "no good")
        if et == 4:
            tags.append(("FIELD GOAL", o))
    elif act == 4:
        cap = "Punt returned for a touchdown" if et == 5 else f"Punt, {x - (100 - p['aux'])} yards net"
    elif act == 5:
        cap = "Kneel down"
    elif act == 2 and not (fl & 1):
        cap = f"Exactly-2 back carries for {net}"          # 2, or 1 when the goal line is a yard away
    elif det == 8 or fl & 1:
        cap = f"Penalty, {abs(net)} yards " + ("on the defense" if net > 0 else "on the offense")
    elif det == 5:
        cap = "Pass intercepted" + (" and returned for a touchdown" if et == 5 else "")
        tags.append(("INTERCEPTION", 1 - o))
    elif det == 6:
        cap = "Fumble lost" + (" and returned for a touchdown" if et == 5 else "")
        tags.append(("FUMBLE", 1 - o))
    elif turnover:
        cap = "Turnover"
        tags.append(("TURNOVER", 1 - o))
    elif det == 3:
        cap = "Sack, " + gain
    elif det == 4:
        cap = "Quarterback scramble, " + gain
    elif det == 1:
        cap = "Pass complete, " + gain
    elif det == 2:
        cap = "Pass incomplete" if net == 0 else f"Pass incomplete, penalty yards make it a {gain}"
    else:
        cap = ("Run, " if act == 1 else "Pass play, ") + gain
    if et == 3:
        tags.insert(0, ("TOUCHDOWN", o))
    if et == 5:
        tags.insert(0, ("TOUCHDOWN", 1 - o))
    if et == 6:
        tags.append(("SAFETY", 1 - o))
    if et in (3, 5):
        tags.append(({10: "EXTRA POINT MISSED", 11: "EXTRA POINT GOOD", 20: "TWO-POINT TRY FAILED",
                      21: "TWO-POINT TRY GOOD"}.get(p["aux"], ""), None))
    if et == 2 and act <= 2 and not turnover:
        tags.append(("TURNOVER ON DOWNS", 1 - o))
    if et in (0, 1) and act <= 2 and (net >= p["to_go"] or fl & 2):
        tags.append(("FIRST DOWN", None))
    if fl & 4:
        tags.append(("TIMEOUT, DEFENSE", None))
    if fl & 8:
        tags.append(("TIMEOUT, OFFENSE", None))
    return cap, [t for t in tags if t[0]]


def build_beats(game, n_games):
    tick_s = game["tick_seconds"]
    plays = game["plays"]
    stats = {0: {"td": 0, "fgm": 0, "fga": 0, "long": 0, "to": 0, "two_m": 0, "two_a": 0, "carries": 0},
             1: {"td": 0, "fgm": 0, "fga": 0, "long": 0, "to": 0, "two_m": 0, "two_a": 0, "carries": 0}}
    beats, wp_pts = [], []
    if "win_prob_A_before_kickoff" in game:
        wp_pts.append((0, game["win_prob_A_before_kickoff"]))      # the opening card shows the chance before the kickoff
    score = [0, 0]
    to_left = [3, 3]
    winner = "back's team" if plays[-1]["points_B"] > plays[-1]["points_A"] else "kicker's team"
    footer = (f"Simulated game {game['sim_number']:,} of {n_games:,}: the {winner} win whose box score is closest "
              f"to the median game. Not a prediction.")

    def elapsed(half, ticks):
        return (half - 1) * 1800 + (360 * tick_s - max(ticks, 0) * tick_s)

    def base(p, **kw):
        q, c = clock_label(p["half"], p["ticks_left"], tick_s)
        b = {"q": q, "clock": c, "score": list(score), "poss": p["offense"], "to": list(to_left), "los": None, "fd": None,
             "ball": None, "h": 0.0, "trail": None, "arc": None, "chip": None, "cap": "", "tags": [], "big": None,
             "stats": copy.deepcopy(stats), "nwp": len(wp_pts), "frames": 6, "footer": footer}
        b.update(kw)
        return b

    beats.append(base(plays[0], poss=None, big=(f"{n_games:,} SIMULATED GAMES", "Here is a typical one"), frames=44))
    drive_start = None
    for i, p in enumerate(plays):
        o = p["offense"]
        if p["row_type"] == 3:
            last = p["half"] == 2
            if last:
                wp_pts.append((3600, 1.0 if p["points_A"] > p["points_B"] else 0.0))
                win = NAME[0] if p["points_A"] > p["points_B"] else NAME[1]
                big = ("FINAL", f"The {win.lower()}'s team wins {max(score)} to {min(score)}")
            else:
                big = ("HALFTIME", "")
            b = base(plays[i - 1], big=big, frames=70 if last else 26, poss=None)
            b["q"], b["clock"] = ("FINAL", "") if last else ("HALF", "")
            beats.append(b)
            to_left = [3, 3]                                           # each team gets its timeouts back at halftime
            continue
        if p["row_type"] == 1:
            if p["ticks_left"] <= 0:
                continue
            if p["aux"] == 1:
                score[0], score[1] = p["points_A"], p["points_B"]
                stats[1 - o]["td"] += 1
                beats.append(base(p, poss=1 - o, cap="Kickoff returned all the way", tags=[("TOUCHDOWN", 1 - o)], frames=26))
            u1 = spot_u(o, p["yards_to_goal"])
            u0 = 65 if o == 1 else 35
            cap = f"Kickoff. {SHORT[o]} starts at its own {100 - p['yards_to_goal']}" if p["yards_to_goal"] > 50 else \
                f"Kickoff. {SHORT[o]} starts at the opposing {p['yards_to_goal']}"
            wp_pts.append((elapsed(p["half"], p["ticks_left"]), p["win_prob_A"]))
            beats.append(base(p, arc=(u0, u1, 46), cap=cap, frames=8, nwp=len(wp_pts)))
            drive_start = u1
            continue
        # a snap
        x, y, d = p["yards_to_goal"], p["to_go"], p["down"]
        los = spot_u(o, x)
        sgn = 1 if o == 1 else -1
        fd = None if y >= x else los + sgn * y
        if drive_start is None or (i > 0 and plays[i - 1]["row_type"] == 0 and plays[i - 1]["offense"] != o):
            drive_start = los
        wp_pts.append((elapsed(p["half"], p["ticks_left"]), p["win_prob_A"]))
        act, et, net = p["action"], p["event"], p["net"]
        cap, tags = describe(p)
        arc, u_end = None, los
        if act == 3:
            arc = (los - sgn * 7, 110 if o == 1 else -10, 74)
            u_end = arc[1]
        elif act == 4:
            u_end = spot_u(1 - o, p["aux"]) if et == 2 else (-5 if o == 1 else 105)
            arc = (los - sgn * 12, u_end, 60)
        elif et in (0, 1):
            u_end = spot_u(o, x - net)
        elif et == 2:
            u_end = spot_u(1 - o, p["aux"])
        elif et == 3:
            u_end = 105 if o == 1 else -5
        elif et in (5, 6):
            u_end = -5 if o == 1 else 105
        pre = base(p, los=los, fd=fd, ball=los, trail=(drive_start, los, o),
                   chip=(down_label(d, y, x), spot_label(x), o), cap=cap, tags=[], nwp=len(wp_pts))
        scoring = et in (3, 4, 5, 6)
        pre["move"] = (los, u_end, arc)
        pre["frames"] = 5 if not scoring else 8
        beats.append(pre)
        # numbers on the scoreboard and panels change once the play is over
        st = stats[o]
        if act == 2:
            st["carries"] += 1
        if act == 3:
            st["fga"] += 1
            if et == 4:
                st["fgm"] += 1
                st["long"] = max(st["long"], x + 18)
        scorer = o if et == 3 else (1 - o if et == 5 else None)
        if scorer is not None:
            stats[scorer]["td"] += 1
            if p["aux"] >= 20:
                stats[scorer]["two_a"] += 1
                stats[scorer]["two_m"] += p["aux"] % 10
        if (p["flags"] & 16) or et == 5:
            st["to"] += 1
        score[0], score[1] = p["points_A"], p["points_B"]
        to_left = [p["timeouts_after"] // 4, p["timeouts_after"] % 4]
        post = base(p, los=None, fd=None, ball=u_end if arc is None else None, trail=(drive_start, u_end, o) if arc is None and et in (0, 1, 3) else None,
                    chip=(down_label(d, y, x), spot_label(x), o), cap=cap, tags=tags, nwp=len(wp_pts))
        post["score"], post["to"], post["stats"] = list(score), list(to_left), copy.deepcopy(stats)
        big_tag = any(t[0].startswith(("TURNOVER", "TIMEOUT", "INTERCEPTION", "FUMBLE")) for t in tags)
        post["frames"] = 22 if et in (3, 5) else (14 if et in (4, 6) else (10 if big_tag else (4 if tags else 2)))
        beats.append(post)
        if et == 2 or et == 6:
            drive_start = None
    return beats, wp_pts


def expand(beats):
    """One entry per video frame: (beat index, progress 0 to 1 within the beat)."""
    out = []
    for bi, b in enumerate(beats):
        for k in range(b["frames"]):
            out.append((bi, (k + 1) / b["frames"]))
    return out


# ---------------------------------------------------------------- drawing one frame

_bg = None
_beats = None
_wp = None


def draw_frame(job):
    global _bg
    idx, bi, prog, path = job
    if _bg is None:
        _bg = background()
    b = _beats[bi]
    img = _bg.copy()
    d = ImageDraw.Draw(img, "RGBA")

    # scoreboard: back on the left, kicker on the right
    sx0, sx1, sy0, sy1 = 250, 1030, 20, 92
    rrect(d, (sx0, sy0, sx1, sy1), 10, fill=(8, 20, 15, 235))
    rrect(d, (sx0, sy0, sx0 + 300, sy1), 10, fill=mix(BACK, INK, 0.72) + (255,))
    rrect(d, (sx1 - 300, sy0, sx1, sy1), 10, fill=mix(KICK, INK, 0.72) + (255,))
    d.rectangle([sx0 * SS, (sy1 - 4) * SS, (sx0 + 300) * SS, sy1 * SS], fill=BACK)
    d.rectangle([(sx1 - 300) * SS, (sy1 - 4) * SS, sx1 * SS, sy1 * SS], fill=KICK)
    text(d, (sx0 + 18, 47), NAME[1], 21, "bold", CHALK, "lm", 1.6)
    text(d, (sx1 - 18, 47), NAME[0], 21, "bold", CHALK, "rm", 1.6)
    text(d, (sx0 + 282, 54), str(b["score"][1]), 54, "heavy", CHALK, "rm")
    text(d, (sx1 - 282, 54), str(b["score"][0]), 54, "heavy", CHALK, "lm")
    for team, x0, sgn in ((1, sx0 + 18, 1), (0, sx1 - 18, -1)):
        for k in range(3):
            on = k < b["to"][team]
            xa = x0 + sgn * k * 22
            d.rectangle([min(xa, xa + sgn * 16) * SS, 68 * SS, max(xa, xa + sgn * 16) * SS, 72 * SS],
                        fill=GOLD + (255 if on else 60,))
    if b["poss"] is not None:
        px = sx0 + 18 + width(NAME[1], 21, "bold", 1.6) + 16 if b["poss"] == 1 else sx1 - 18 - width(NAME[0], 21, "bold", 1.6) - 16
        d.ellipse([(px - 5) * SS, (47 - 5) * SS, (px + 5) * SS, (47 + 5) * SS], fill=GOLD)
    if b["clock"]:
        text(d, (640, 41), b["q"], 20, "bold", CHALK2, "mm", 2)
        text(d, (640, 66), b["clock"], 30, "heavy", CHALK, "mm")
    else:
        text(d, (640, 56), b["q"], 28, "heavy", CHALK, "mm", 2)

    # win probability strip: the back's chance, with the kicker's as the remainder
    wx0, wx1, wy0, wy1 = 344, 936, 104, 164
    rrect(d, (sx0, 98, sx1, 170), 10, fill=(8, 20, 15, 215))
    pts = _wp[:max(b["nwp"], 1)]
    cur = 1.0 - pts[-1][1]
    text(d, (sx0 + 16, 134), f"{round(100 * cur)}%", 30, "heavy", CHALK, "lm")
    text(d, (sx1 - 16, 134), f"{round(100 * (1 - cur))}%", 30, "heavy", CHALK, "rm")
    text(d, (640, wy0 + 1), "WIN PROBABILITY", 11, "demi", CHALK2, "mt", 2.2)
    for qx in range(5):
        xq = wx0 + (wx1 - wx0) * qx / 4
        d.line([S((xq, wy0 + 16)), S((xq, wy1))], fill=CHALK + (40,), width=SS)
    ymid = (wy0 + 16 + wy1) / 2
    d.line([S((wx0, ymid)), S((wx1, ymid))], fill=CHALK + (70,), width=SS)

    def wxy(tsec, wp_a):
        return (wx0 + (wx1 - wx0) * tsec / 3600.0, wy1 - (wy1 - wy0 - 16) * (1.0 - wp_a))
    if len(pts) > 1:
        line = [wxy(t, w) for t, w in pts]
        for (xa, ya), (xb, yb) in zip(line[:-1], line[1:]):
            c = BACK if (ya + yb) / 2 < ymid else KICK
            d.polygon([S((xa, ymid)), S((xa, ya)), S((xb, yb)), S((xb, ymid))], fill=c + (120,))
        d.line([S(q) for q in line], fill=CHALK, width=int(2 * SS), joint="curve")
    hx, hy = wxy(*pts[-1])
    d.ellipse([(hx - 4) * SS, (hy - 4) * SS, (hx + 4) * SS, (hy + 4) * SS], fill=CHALK)

    # side panels
    def panel(team, x0):
        st = b["stats"][team]
        rrect(d, (x0, 186, x0 + 190, 310), 10, fill=(8, 20, 15, 225))
        d.rectangle([x0 * SS, 186 * SS, (x0 + 190) * SS, 190 * SS], fill=COL[team])
        text(d, (x0 + 14, 210), NAME[team], 17, "bold", CHALK, "lm", 1.4)
        rows = ([("TOUCHDOWNS", str(st["td"])), ("TWO-POINT TRIES", f"{st['two_m']}/{st['two_a']}"),
                 ("2-YARD CARRIES", str(st["carries"]))] if team == 1 else
                [("FIELD GOALS", f"{st['fgm']}/{st['fga']}"), ("LONGEST KICK", f"{st['long']} yd" if st["long"] else "0"),
                 ("TOUCHDOWNS", str(st["td"]))])
        for k, (lab, val) in enumerate(rows):
            yy = 240 + k * 26
            text(d, (x0 + 14, yy), lab, 13, "demi", CHALK2, "lm", 1.2)
            text(d, (x0 + 176, yy), val, 21, "heavy", CHALK, "rm")
    panel(1, 22)
    panel(0, W - 22 - 190)

    # field: line of scrimmage, line to gain, drive so far, ball
    mv = b.get("move")
    ball_u, ball_h = b["ball"], 0.0
    arc_pts = None
    if mv is not None:
        u0, u1, arc = mv
        e = prog * prog * (3 - 2 * prog)
        if arc is None:
            ball_u = u0 + (u1 - u0) * e
        else:
            ball_u = arc[0] + (arc[1] - arc[0]) * prog
            ball_h = arc[2] * 4 * prog * (1 - prog)
            arc_pts = [(arc[0] + (arc[1] - arc[0]) * q / 24.0, arc[2] * 4 * (q / 24.0) * (1 - q / 24.0)) for q in range(int(prog * 24) + 1)]
    elif b["arc"] is not None:
        a0, a1, ah = b["arc"]
        ball_u = a0 + (a1 - a0) * prog
        ball_h = ah * 4 * prog * (1 - prog)
        arc_pts = [(a0 + (a1 - a0) * q / 24.0, ah * 4 * (q / 24.0) * (1 - q / 24.0)) for q in range(int(prog * 24) + 1)]
    if b["trail"] is not None:
        t0, t1, team = b["trail"]
        if mv is not None and mv[2] is None:
            t1 = ball_u
        lo, hi = min(t0, t1), max(t0, t1)
        if hi - lo > 0.2:
            d.polygon([S(proj(lo, 0.47)), S(proj(hi, 0.47)), S(proj(hi, 0.53)), S(proj(lo, 0.53))], fill=COL[team] + (215,))
    if b["los"] is not None:
        d.line([S(proj(b["los"], 0.02)), S(proj(b["los"], 0.98))], fill=CHALK + (235,), width=int(2.5 * SS))
    if b["fd"] is not None and -1 < b["fd"] < 101:
        d.line([S(proj(b["fd"], 0.02)), S(proj(b["fd"], 0.98))], fill=GOLD + (235,), width=int(2.5 * SS))
    if arc_pts and len(arc_pts) > 1:
        ap = []
        for u, hgt in arc_pts:
            x, y = proj(u, 0.5)
            ap.append(S((x, y - hgt)))
        d.line(ap, fill=CHALK + (150,), width=int(2 * SS))
    if ball_u is not None:
        x, y = proj(max(-9, min(109, ball_u)), 0.5)
        if ball_h > 1:
            d.ellipse([(x - 7) * SS, (y - 2.5) * SS, (x + 7) * SS, (y + 2.5) * SS], fill=(0, 0, 0, 90))
        y -= ball_h
        d.ellipse([(x - 10) * SS, (y - 7) * SS, (x + 10) * SS, (y + 7) * SS], fill=(0, 0, 0, 110))
        d.ellipse([(x - 8) * SS, (y - 5.5) * SS, (x + 8) * SS, (y + 5.5) * SS], fill=(150, 84, 44), outline=CHALK, width=int(1.5 * SS))
        d.line([S((x - 3.5, y)), S((x + 3.5, y))], fill=CHALK, width=SS)

    # caption row
    cy = 604
    x = 110
    if b["chip"] is not None:
        dl, sl, team = b["chip"]
        w1 = width(dl, 30, "heavy") + width(sl, 17, "demi", 1.2) + 46
        rrect(d, (x, cy - 26, x + w1, cy + 26), 8, fill=(8, 20, 15, 235))
        d.rectangle([x * SS, (cy - 26) * SS, (x + 5) * SS, (cy + 26) * SS], fill=COL[team])
        text(d, (x + 18, cy + 1), dl, 30, "heavy", CHALK, "lm")
        text(d, (x + 18 + width(dl, 30, "heavy") + 12, cy + 2), sl, 17, "demi", CHALK2, "lm", 1.2)
        x += w1 + 20
    if b["cap"]:
        x += text(d, (x, cy), b["cap"], 30, "bold", CHALK, "lm") + 18
    for lab, team in b["tags"]:
        tw = width(lab, 15, "bold", 1.4) + 24
        if x + tw > W - 100:
            break
        if team is None:
            rrect(d, (x, cy - 15, x + tw, cy + 15), 15, outline=GOLD + (255,), w=1.5)
            text(d, (x + 12, cy), lab, 15, "bold", GOLD, "lm", 1.4)
        else:
            rrect(d, (x, cy - 15, x + tw, cy + 15), 15, fill=COL[team] + (255,))
            text(d, (x + 12, cy), lab, 15, "bold", INK, "lm", 1.4)
        x += tw + 10
    if b["big"] is not None:
        top, sub = b["big"]
        rrect(d, (330, 300, 950, 300 + (120 if sub else 84)), 14, fill=(8, 20, 15, 238), outline=CHALK + (70,), w=1.5)
        text(d, (640, 342), top, 46, "heavy", CHALK, "mm", 2)
        if sub:
            text(d, (640, 390), sub, 24, "medium", CHALK2, "mm")
    text(d, (110, 668), b["footer"], 14, "medium", CHALK2, "lm", 0.3)
    text(d, (W - 110, 668), "Both teams play the solved optimal strategy", 14, "medium", CHALK2, "rm", 0.3)
    img.resize((W, H), Image.LANCZOS).save(path)
    return idx


def _init(beats, wp):
    global _beats, _wp
    _beats, _wp = beats, wp


def main(sim_dir, out_dir, frames_dir=None):
    game = json.load(open(f"{sim_dir}/typical_game.json"))
    summ = json.load(open(f"{sim_dir}/sim_summary.json"))
    beats, wp = build_beats(game, summ["games"])
    frames = expand(beats)
    frames_dir = frames_dir or f"{out_dir}/_frames"
    shutil.rmtree(frames_dir, ignore_errors=True)
    os.makedirs(frames_dir)
    os.makedirs(out_dir, exist_ok=True)
    jobs = [(i, bi, pr, f"{frames_dir}/f{i:05d}.png") for i, (bi, pr) in enumerate(frames)]
    with Pool(8, initializer=_init, initargs=(beats, wp)) as pool:
        for k, _ in enumerate(pool.imap_unordered(draw_frame, jobs, chunksize=16)):
            pass
    print(f"{len(frames)} frames, {len(frames) / FPS:.0f} seconds at {FPS} fps")
    # GIF for the README: every third frame, smaller, one shared palette
    gif = [Image.open(j[3]).resize((800, 450), Image.LANCZOS) for j in jobs[::3]]
    pal = gif[len(gif) // 2].quantize(colors=96, method=Image.MEDIANCUT, dither=Image.NONE)
    gif = [g.quantize(palette=pal, dither=Image.NONE) for g in gif]
    gif[0].save(f"{out_dir}/typical_game.gif", save_all=True, append_images=gif[1:], duration=int(3000 / FPS), loop=0,
                optimize=False, disposal=1)
    print("gif", os.path.getsize(f"{out_dir}/typical_game.gif") // 1024, "KB")
    Image.open(jobs[len(jobs) // 3][3]).save(f"{out_dir}/typical_game_still.png")
    swift = shutil.which("swift")
    enc = os.path.join(os.path.dirname(os.path.abspath(__file__)), "encode_mp4.swift")
    if swift and os.path.exists(enc):
        r = subprocess.run([swift, enc, frames_dir, str(FPS), f"{out_dir}/typical_game.mp4"], capture_output=True, text=True)
        print((r.stdout + r.stderr).strip()[-400:])
    else:
        print("Swift not found, MP4 step skipped")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
