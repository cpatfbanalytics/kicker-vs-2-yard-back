"""Why does the exactly-2 back ever carry on 4th and 3 or more, where 2 yards turns the ball over?

Replays the recorded games behind the usage chart and looks at every such carry: how settled the
game was, and how the carry compared with the best other call (pass, other run, field goal, punt).

Usage: python3 check_decided_calls.py <cache_dir> <out_json> [n_games] [seed]
"""
import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np

from game import sidx
from simulate_games import load_context, record_game
from snap_examples import snap_table

SETTLED = 0.001                     # a game counts as settled when one team's win probability is below this


def main(cache, out_path, n, seed0):
    C, cfg, meta = load_context(cache)
    calls = np.zeros(6, dtype=np.int64)               # the back's team's calls on 4th and 3 or more
    rows = []                                         # one per carry: half, ended the half, back's win prob, edge over best other call
    chain = np.zeros(2, dtype=np.int64)               # carries on 4th and 4: all, and those that followed three carries from 1st and 10
    vals, p, q, alt = np.zeros((3, 3)), np.zeros(3), np.zeros(3), np.zeros(4)
    for g in range(n):
        rec, wps, out = record_game(C, seed0 + g)
        first = int(out[26])
        a, b, half_prev = 3, 3, 0
        snaps = np.nonzero(rec[:, 0] == 0)[0]
        for pos, k in enumerate(snaps):
            r = rec[k]
            half, t, o, d, yt, x, act = (int(v) for v in r[1:8])
            if half != half_prev:
                a, b, half_prev = 3, 3, half
            if o == 1 and d == 4 and yt >= 3:
                calls[act] += 1
                if act == 2:
                    hv = (1 if first == 0 else 2) if half == 1 else 0
                    s = min(max(int(r[12] - r[13]) + cfg.SC0, 0), cfg.NSC - 1)    # a carry short of the line cannot score
                    snap_table(C, hv, t, a, b, 1, int(sidx(4, yt, x)), s, vals, p, q, alt)
                    # the back's team's win probability for each call, with the defense in its best box
                    best = [1 - max(vals[row, j] for j in range(3) if vals[row, j] >= 0) for row in range(3)]
                    others = best[:2] + [1 - alt[k2] for k2 in (1, 2) if alt[k2] >= 0]
                    rows.append((half, int(r[15] <= 0), 1 - float(wps[k]), best[2] - max(others)))
                    if yt == 4:
                        chain[0] += 1
                        prev = rec[snaps[max(pos - 3, 0):pos]]
                        want = [(1, 10), (2, 8), (3, 6)]
                        if len(prev) == 3 and all(int(pr[3]) == 1 and int(pr[7]) == 2 and (int(pr[4]), int(pr[5])) == w
                                                  for pr, w in zip(prev, want)):
                            chain[1] += 1
            a, b = int(r[16]) // 4, int(r[16]) % 4
    rows = np.array(rows)
    wp, edge = rows[:, 2], rows[:, 3]
    settled = (wp <= SETTLED) | (wp >= 1 - SETTLED)
    names = ["pass", "run", "exactly-2 back carry", "field goal try", "punt", "kneel"]
    out = {
        "games": n,
        "back_team_calls_on_4th_and_3_or_more": {names[i]: int(calls[i]) for i in range(6)},
        "carries": int(len(rows)),
        "carries_in_settled_games": int(settled.sum()),
        "settled_rule": f"one team's win probability under {SETTLED:.1%}",
        "of_those_already_won": int((wp >= 1 - SETTLED).sum()),
        "of_those_already_lost": int((wp <= SETTLED).sum()),
        "carries_tied_with_best_other_call": int((np.abs(edge) <= 1e-9).sum()),
        "largest_edge_over_best_other_call": round(float(edge.max()), 5),
        "carries_worse_than_another_call": int((edge < -1e-9).sum()),
        "carries_in_games_not_settled": int((~settled).sum()),
        "of_those_last_snap_of_first_half": int(((~settled) & (rows[:, 0] == 1) & (rows[:, 1] == 1)).sum()),
        "carries_on_4th_and_4": int(chain[0]),
        "of_those_after_carries_on_1st_and_10_2nd_and_8_3rd_and_6": int(chain[1]),
    }
    json.dump(out, open(out_path, "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 3000, int(sys.argv[4]) if len(sys.argv) > 4 else 1)
