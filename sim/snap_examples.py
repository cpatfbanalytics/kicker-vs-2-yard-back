"""Show the choice both sides face on a few example snaps.

For each example this writes every option's value (the offense's chance to win the game
if that play is called against that box), the best mix for each side, and how running a
play compares with kicking or punting. It reads the values saved by `simulate_games.py solve`.

Usage: python3 snap_examples.py <cache_dir> <out_json>
"""
import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
from numba import njit

from game import sidx, solve_game
from simulate_games import _kick_tables, _pool_value, load_context

PLAYS = ["pass", "run", "exactly-2 back carry"]
BOXES = ["light box (6 or fewer)", "standard box (7)", "stacked box (8 or more)"]


@njit
def snap_table(C, hv, t, a, b, o, st, s, vals, p, q, alt):
    """vals[row, box]: team A's win probability for each play against each box (-1 where the box is not offered)."""
    I = C[23]
    NSC = I[7]
    K0 = np.zeros((2, NSC))
    K = np.zeros((2, NSC))
    _kick_tables(C, hv, t - 1, a, b, K0, K)
    d, y, x = C[7][st], C[8][st], C[9][st]
    oob = t <= (I[4] if hv == 0 else I[3])
    sgn = 1.0 if o == 0 else -1.0
    nr = I[10 + o]
    nb = 0
    bl = np.zeros(3, dtype=np.int64)
    amat = np.zeros((3, 3))
    for bb in range(3):
        if C[6][bb, st] == 1:
            bl[nb] = bb
            nb += 1
    for r in range(3):
        for bb in range(3):
            vals[r, bb] = -1.0
    for r in range(nr):
        for j in range(nb):
            v = _pool_value(C, C[3][o, r, bl[j], st], o, d, y, x, s, hv, t, a, b, oob, K)
            vals[r, bl[j]] = v
            amat[r, j] = sgn * v
    pp = np.zeros(3)
    qq = np.zeros(3)
    v = solve_game(amat, nr, nb, pp, qq)
    for r in range(3):
        p[r] = pp[r]
        q[r] = 0.0
    for j in range(nb):
        q[bl[j]] = qq[j]
    alt[0] = sgn * v
    alt[1] = -1.0
    alt[2] = -1.0
    alt[3] = -1.0
    fgp = C[4][o, x]
    if fgp >= 0:
        alt[1] = _pool_value(C, fgp, o, d, y, x, s, hv, t, a, b, oob, K)
    if d == 4:
        alt[2] = _pool_value(C, C[5][x], o, d, y, x, s, hv, t, a, b, oob, K)
    if d < 4 and x < 99:
        alt[3] = _pool_value(C, I[9], o, d, y, x, s, hv, t, a, b, oob, K)
    return nr


def main(cache, out_path):
    C, cfg, meta = load_context(cache)
    examples = [("kicker", 0, 3, 2, 50), ("kicker", 0, 1, 10, 75), ("kicker", 0, 4, 1, 50), ("kicker", 0, 4, 2, 2),
                ("back", 1, 1, 10, 75), ("back", 1, 2, 5, 50), ("back", 1, 3, 2, 50), ("back", 1, 3, 8, 50),
                ("back", 1, 4, 10, 70)]
    out = []
    for team, o, d, y, x in examples:
        vals, p, q, alt = np.zeros((3, 3)), np.zeros(3), np.zeros(3), np.zeros(4)
        nr = snap_table(C, 1, cfg.T, 3, 3, o, int(sidx(d, y, x)), cfg.SC0, vals, p, q, alt)
        own = lambda v: None if v < 0 else round(float(v if o == 0 else 1.0 - v), 4)
        options = {"run a play": own(alt[0]), "field goal": own(alt[1]), "punt": own(alt[2]), "kneel": own(alt[3])}
        best = max((k for k in options if options[k] is not None), key=lambda k: options[k])
        out.append({
            "offense": f"{team}'s team", "down": d, "to_go": y, "yards_to_goal": x,
            "situation": "opening kickoff, score tied",
            "offense_win_prob_by_play_and_box": {PLAYS[r]: {BOXES[b]: own(vals[r, b]) for b in range(3)} for r in range(nr)},
            "offense_best_mix": {PLAYS[r]: round(float(p[r]), 3) for r in range(nr)},
            "defense_best_mix": {BOXES[b]: round(float(q[b]), 3) for b in range(3)},
            "offense_win_prob_by_choice": options, "best_choice": best})
    json.dump({"note": "Values are the offense's chance to win the game. A box shown as null is not offered to the "
                       "defense in that spot because real defenses rarely used it there.", "examples": out},
              open(out_path, "w"), indent=1)
    for e in out:
        print(e["offense"], e["down"], e["to_go"], e["yards_to_goal"], e["offense_best_mix"], e["defense_best_mix"], e["best_choice"])


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
