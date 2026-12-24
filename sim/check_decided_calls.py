"""What do the simulator's calls look like after a game is decided, and is anything like that left in what is counted?

Once one team is certain to win, every call is worth the same and the simulator's pick is arbitrary. The clearest sign
is the exactly-2 back carrying on 4th and 3 or more, where 2 yards turns the ball over. This script replays the
recorded games behind the usage chart and reports:

1. every such carry: whether it came before or after the point the game was decided, and how it compared with the
   best other call (pass, other run, field goal, punt);
2. for the first few hundred games, how many snaps had every available call exactly tied, before and after that point.

Usage: python3 check_decided_calls.py <cache_dir> <out_json> [n_games] [seed] [n_games_for_tie_count]
"""
import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np

from game import sidx
from simulate_games import load_context, record_game, NF, DECIDED
from snap_examples import snap_table


def main(cache, out_path, n, seed0, n_tie):
    C, cfg, meta = load_context(cache)
    rows = []                                         # one per carry: counted, half, ended the half, back's win prob, edge
    chain = np.zeros(2, dtype=np.int64)               # carries on 4th and 4: all, and those after three carries from 1st and 10
    tied = np.zeros((2, 2), dtype=np.int64)           # counted or not: snaps checked, snaps with every call tied
    outside = 0                                       # counted snaps where one team was under the threshold at the snap
    snaps_counted = snaps_after = 0
    vals, p, q, alt = np.zeros((3, 3)), np.zeros(3), np.zeros(3), np.zeros(4)
    for g in range(n):
        rec, wps, out = record_game(C, seed0 + g)
        counted = int(out[2 * NF + 1])
        first = int(out[NF + 26])
        a, b, half_prev = 3, 3, 0
        snaps = np.nonzero(rec[:, 0] == 0)[0]
        for pos, k in enumerate(snaps):
            r = rec[k]
            half, t, o, d, yt, x, act = (int(v) for v in r[1:8])
            if half != half_prev:
                a, b, half_prev = 3, 3, half
            is_counted = k < counted
            snaps_counted += is_counted
            snaps_after += not is_counted
            w = float(wps[k])
            if is_counted and not (DECIDED <= w <= 1 - DECIDED):
                outside += 1
            long_carry = o == 1 and d == 4 and yt >= 3 and act == 2
            if long_carry or g < n_tie:
                hv = (1 if first == 0 else 2) if half == 1 else 0
                before = rec[k - 1, 12:14] if k > 0 else (0, 0)       # score before the snap
                s = min(max(int(before[0]) - int(before[1]) + cfg.SC0, 0), cfg.NSC - 1)
                snap_table(C, hv, t, a, b, o, int(sidx(d, yt, x)), s, vals, p, q, alt)
                if g < n_tie:
                    opts = [vals[i, j] for i in range(3) for j in range(3) if vals[i, j] >= 0] + [alt[i] for i in (1, 2, 3) if alt[i] >= 0]
                    tied[int(is_counted), 0] += 1
                    tied[int(is_counted), 1] += int(max(opts) - min(opts) <= 1e-9)
                if long_carry:
                    # the back's team's win probability for each call, with the defense in its best box
                    best = [1 - max(vals[row, j] for j in range(3) if vals[row, j] >= 0) for row in range(3)]
                    others = best[:2] + [1 - alt[k2] for k2 in (1, 2) if alt[k2] >= 0]
                    rows.append((int(is_counted), half, int(r[15] <= 0), 1 - w, best[2] - max(others)))
                    if yt == 4:
                        chain[0] += 1
                        prev = rec[snaps[max(pos - 3, 0):pos]]
                        want = [(1, 10), (2, 8), (3, 6)]
                        if len(prev) == 3 and all(int(pr[3]) == 1 and int(pr[7]) == 2 and (int(pr[4]), int(pr[5])) == wt
                                                  for pr, wt in zip(prev, want)):
                            chain[1] += 1
            a, b = int(r[16]) // 4, int(r[16]) % 4
    rows = np.array(rows)
    cnt, edge = rows[:, 0] == 1, rows[:, 4]
    out = {
        "games": n,
        "decided_rule": f"a game is decided after the last snap at which both teams had at least a {DECIDED:.1%} chance to win",
        "snaps_per_game_counted": round(snaps_counted / n, 2),
        "snaps_per_game_after_decided": round(snaps_after / n, 2),
        "counted_snaps_where_one_team_was_under_the_threshold": int(outside),
        "back_carries_on_4th_and_3_or_more": int(len(rows)),
        "of_those_after_the_game_was_decided": int((~cnt).sum()),
        "of_those_counted": int(cnt.sum()),
        "counted_ones_on_last_snap_of_first_half": int((cnt & (rows[:, 1] == 1) & (rows[:, 2] == 1)).sum()),
        "counted_ones_in_second_half": int((cnt & (rows[:, 1] == 2)).sum()),
        "lowest_win_prob_of_back_team_on_counted_second_half_ones": (round(float(rows[cnt & (rows[:, 1] == 2), 3].min()), 4)
                                                                     if (cnt & (rows[:, 1] == 2)).any() else None),
        "carries_exactly_tied_with_best_other_call": int((np.abs(edge) <= 1e-9).sum()),
        "counted_carries_exactly_tied_with_best_other_call": int((cnt & (np.abs(edge) <= 1e-9)).sum()),
        "largest_edge_over_best_other_call": round(float(edge.max()), 5),
        "carries_worse_than_another_call": int((edge < -1e-9).sum()),
        "carries_on_4th_and_4": int(chain[0]),
        "of_those_after_carries_on_1st_and_10_2nd_and_8_3rd_and_6": int(chain[1]),
        "games_checked_for_tied_calls": min(n, n_tie),
        "counted_snaps_checked": int(tied[1, 0]),
        "counted_snaps_with_every_call_tied": int(tied[1, 1]),
        "snaps_after_decided_checked": int(tied[0, 0]),
        "snaps_after_decided_with_every_call_tied": int(tied[0, 1]),
    }
    json.dump(out, open(out_path, "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 3000, int(sys.argv[4]) if len(sys.argv) > 4 else 1,
         int(sys.argv[5]) if len(sys.argv) > 5 else 500)
