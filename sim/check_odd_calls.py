"""Calls that look strange on film but are deliberate: kneel-downs while the game is live, field goals before 4th down,
carries by the exactly-2 back when 2 yards a carry cannot reach the line to gain, and punts by the kicker's team.
It also records how much clock the offense runs off after an in-bounds play, by whether it leads.

For each one this script records the situation, so the README can say when and why it happens. Only snaps up to the
point each game was decided are counted (see simulate_games.py).

Usage: python3 check_odd_calls.py <cache_dir> <out_json> [n_games] [seed]
"""
import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np

from simulate_games import load_context, record_game, NF

LATE = 200                          # seconds: three kneel-downs at 45 seconds each fit inside this much clock


def main(cache, out_path, n, seed0):
    C, cfg, meta = load_context(cache)
    tick = meta["tick_seconds"]
    kneels = {0: [], 1: []}         # per kneel: half, seconds left in half, offense lead, down, to go, yards from goal, next call
    early_fg = []                   # kicker's field goal tries before 4th down: half, seconds left, down, yards from goal
    fg_all = 0
    short_carry = []                # back carries that cannot reach the line by carries alone: half, seconds left, lead, win prob
    carries_all = 0
    kick_punts = []                 # the kicker's team's punts: its lead
    tempo = np.zeros((3, 12), dtype=np.int64)     # offense behind, tied, ahead: clock steps run off after an in-bounds play
    for g in range(n):
        rec, wps, out = record_game(C, seed0 + g)
        rec = rec[:int(out[2 * NF + 1])]
        pts = rec[:, 12:14].astype(np.int64)
        gap = np.concatenate([[0], pts[:-1, 0] - pts[:-1, 1]])
        sn = np.nonzero(rec[:, 0] == 0)[0]
        for j, k in enumerate(sn):
            half, t, o, d, yt, x, act = (int(v) for v in rec[k, 1:8])
            if o == 0 and act == 3:
                fg_all += 1
                if d < 4:
                    early_fg.append((half, t * tick, d, x))
            if o == 0 and act == 4:
                kick_punts.append(int(gap[k]))
            # in-bounds play, no timeout called, outside the last 5 minutes of the half
            if rec[k, 9] == 1 and not (rec[k, 14] & 12) and t * tick > 300:
                lead = int(gap[k]) * (1 if o == 0 else -1)
                tempo[int(np.sign(lead)) + 1, min(int(rec[k, 2] - rec[k, 15]), 11)] += 1
            if o == 1 and act == 2:
                carries_all += 1
                if yt > 2 * (5 - d):
                    short_carry.append((half, t * tick, int(gap[k]) * -1, 1 - float(wps[k])))
            if act == 5:
                nxt = -1                                    # the same offense's next call in this series that is not a kneel
                for m in sn[j + 1:]:
                    if rec[m, 3] != o or rec[m, 1] != half:
                        break
                    if rec[m, 7] != 5:
                        nxt = int(rec[m, 7])
                        break
                kneels[o].append((half, t * tick, int(gap[k]) * (1 if o == 0 else -1), d, yt, x, nxt))
    out = {"games": n}
    K, B = np.array(kneels[0]), np.array(kneels[1])
    late = K[:, 1] <= LATE
    out["kicker_team_kneels"] = {
        "per_game": round(len(K) / n, 2),
        "share_followed_by_a_field_goal": round(float((K[:, 6] == 3).mean()), 3),
        f"share_in_last_{LATE}_seconds_of_a_half": round(float(late.mean()), 3),
        "late_ones_per_game_first_half": round(float((late & (K[:, 0] == 1)).sum() / n), 2),
        "late_ones_per_game_second_half": round(float((late & (K[:, 0] == 2)).sum() / n), 2),
        "earlier_ones_per_game": round(float((~late).sum() / n), 2),
        "earlier_ones_first_half": {"per_game": round(float(((~late) & (K[:, 0] == 1)).sum() / n), 2),
                                    "median_to_go": float(np.median(K[(~late) & (K[:, 0] == 1), 4])),
                                    "median_yards_from_goal": float(np.median(K[(~late) & (K[:, 0] == 1), 5])),
                                    "share_with_more_than_10_to_go": round(float((K[(~late) & (K[:, 0] == 1), 4] > 10).mean()), 3),
                                    "share_inside_own_25": round(float((K[(~late) & (K[:, 0] == 1), 5] >= 75).mean()), 3)},
        "earlier_ones_second_half": {"per_game": round(float(((~late) & (K[:, 0] == 2)).sum() / n), 2),
                                     "share_while_ahead": round(float((K[(~late) & (K[:, 0] == 2), 2] > 0).mean()), 3),
                                     "median_lead": float(np.median(K[(~late) & (K[:, 0] == 2), 2]))},
    }
    short = B[:, 4] <= 2
    goal = B[:, 5] <= 3
    out["back_team_kneels"] = {
        "per_game": round(len(B) / n, 2),
        "share_with_2_or_fewer_to_go": round(float(short.mean()), 3),
        "share_followed_by_a_back_carry": round(float((B[:, 6] == 2).mean()), 3),
        "share_followed_by_the_end_of_the_half": round(float((B[:, 6] == -1).mean()), 3),
        "share_inside_the_opponent_3": round(float(goal.mean()), 3),
        "inside_the_opponent_3": {"per_game": round(float(goal.sum() / n), 2),
                                  "share_while_ahead_or_tied": round(float((B[goal, 2] >= 0).mean()), 3),
                                  "share_in_last_60_seconds_of_first_half": round(float(((B[goal, 0] == 1) & (B[goal, 1] <= 60)).mean()), 3),
                                  "share_followed_by_a_back_carry": round(float((B[goal, 6] == 2).mean()), 3)},
        "with_2_or_fewer_to_go_elsewhere": {"per_game": round(float((short & ~goal).sum() / n), 2),
                                            "share_while_ahead": round(float((B[short & ~goal, 2] > 0).mean()), 3),
                                            "share_followed_by_a_back_carry": round(float((B[short & ~goal, 6] == 2).mean()), 3)},
        "other": {"per_game": round(float((~short).sum() / n), 2),
                  "share_in_last_60_seconds_of_first_half": round(float(((B[~short, 0] == 1) & (B[~short, 1] <= 60)).mean()), 3)},
    }
    E = np.array(early_fg)
    end = E[:, 1] <= 30
    pinned = E[:, 3] >= 75
    out["kicker_field_goals_before_4th_down"] = {
        "per_game": round(len(E) / n, 2), "share_of_all_his_tries": round(len(E) / fg_all, 4),
        "share_in_last_30_seconds_of_a_half": round(float(end.mean()), 3),
        "share_from_inside_own_25_not_in_last_30_seconds": round(float((pinned & ~end).mean()), 3),
        "share_other": round(float((~pinned & ~end).mean()), 3),
        "other_median_seconds_left_in_half": float(np.median(E[~pinned & ~end, 1])) if (~pinned & ~end).any() else None,
        "other_median_yards_from_goal": float(np.median(E[~pinned & ~end, 3])) if (~pinned & ~end).any() else None,
    }
    S = np.array(short_carry)
    end = S[:, 1] <= 120
    out["back_carries_that_cannot_reach_the_line"] = {
        "definition": "more yards to go than 2 times the downs left, so carries alone cannot convert",
        "per_game": round(len(S) / n, 2), "share_of_all_his_carries": round(len(S) / carries_all, 4),
        "share_in_last_2_minutes_of_a_half": round(float(end.mean()), 3),
        "share_earlier_while_ahead": round(float((~end & (S[:, 2] > 0)).mean()), 3),
        "share_earlier_not_ahead": round(float((~end & (S[:, 2] <= 0)).mean()), 3),
        "earlier_while_ahead_median_win_prob": round(float(np.median(S[~end & (S[:, 2] > 0), 3])), 3) if (~end & (S[:, 2] > 0)).any() else None,
        "earlier_while_ahead_median_seconds_left_in_half": float(np.median(S[~end & (S[:, 2] > 0), 1])) if (~end & (S[:, 2] > 0)).any() else None,
    }
    P = np.array(kick_punts)
    out["kicker_team_punts"] = {"per_game": round(len(P) / n, 4), "count": int(len(P)),
                                "share_with_a_lead_of_28_or_more": round(float((P >= cfg.SC0).mean()), 3) if len(P) else None,
                                "smallest_lead": int(P.min()) if len(P) else None}
    fast, slow = round(15 / tick), round(45 / tick)
    out["clock_run_off_after_an_in_bounds_play"] = {
        "note": "outside the last 5 minutes of a half, no timeout called",
        **{name: {"plays": int(tempo[i].sum()), "share_15_seconds": round(float(tempo[i, fast] / tempo[i].sum()), 3),
                  "share_45_seconds": round(float(tempo[i, slow] / tempo[i].sum()), 3)}
           for i, name in ((0, "offense behind"), (1, "tied"), (2, "offense ahead"))}}
    json.dump(out, open(out_path, "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 3000, int(sys.argv[4]) if len(sys.argv) > 4 else 1)
