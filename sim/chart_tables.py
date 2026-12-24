"""Tables behind some of the README charts, built from recorded simulated games and the saved values.

1. How the two special players get used: the kicker's field goal distances, and how often the
   exactly-2 back carries in each down and distance. The back's table is kept twice: over every
   snap, and over snaps where the game is still in doubt (each team has at least a 1% chance to
   win). Once a game is decided every call is worth the same, so the calls there carry no meaning.
2. The fourth-down choice (go for it, kick, punt) for both teams from every spot on the field.

Usage: python3 chart_tables.py <cache_dir> <out_json> [n_games] [seed]
"""
import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
import pandas as pd

from game import sidx
from simulate_games import load_context, record_game
from snap_examples import snap_table

MAX_Y = 15
IN_DOUBT = 0.01                     # a snap counts as in doubt when both teams' win probability is at least this


def usage(C, n, seed0):
    fg_dist = np.zeros(120, dtype=np.int64)
    snaps = np.zeros((2, 5, 12), dtype=np.int64)      # team, down, yards to go (11 = more than 10)
    special = np.zeros((5, 12), dtype=np.int64)
    live_snaps = np.zeros((5, 12), dtype=np.int64)    # the back's team, snaps where the game is in doubt
    live_special = np.zeros((5, 12), dtype=np.int64)
    calls = np.zeros((2, 6), dtype=np.int64)          # team, action
    for g in range(n):
        rec, wps, _ = record_game(C, seed0 + g)
        is_snap = rec[:, 0] == 0
        s = rec[is_snap]
        for o, d, y, x, act, wp in zip(s[:, 3], s[:, 4], s[:, 5], s[:, 6], s[:, 7], wps[is_snap]):
            yb = min(int(y), 11)
            snaps[o, d, yb] += 1
            calls[o, act] += 1
            if act == 2:
                special[d, yb] += 1
            if o == 1 and IN_DOUBT <= wp <= 1 - IN_DOUBT:
                live_snaps[d, yb] += 1
                if act == 2:
                    live_special[d, yb] += 1
            if act == 3 and o == 0:
                fg_dist[min(int(x) + 18, 119)] += 1
    names = ["pass", "run", "exactly-2 back carry", "field goal try", "punt", "kneel"]
    d = np.repeat(np.arange(120), fg_dist)
    return {
        "games": n,
        "kicker_field_goal_tries": {"per_game": round(float(fg_dist.sum() / n), 2), "by_distance": fg_dist.tolist(),
                                    "median_distance": float(np.median(d)), "share_60_or_longer": round(float((d >= 60).mean()), 4),
                                    "share_70_or_longer": round(float((d >= 70).mean()), 4), "longest": int(d.max())},
        "back_team_snaps_by_down_and_to_go": snaps[1, 1:, 1:].tolist(),
        "back_carries_by_down_and_to_go": special[1:, 1:].tolist(),
        "in_doubt": {"rule": f"snaps where each team's win probability is at least {IN_DOUBT:.0%}",
                     "back_team_snaps_by_down_and_to_go": live_snaps[1:, 1:].tolist(),
                     "back_carries_by_down_and_to_go": live_special[1:, 1:].tolist(),
                     "back_team_snaps_per_game": round(float(live_snaps.sum() / n), 2),
                     "back_carries_per_game": round(float(live_special.sum() / n), 2),
                     "back_carries_on_4th_and_3_or_more": int(live_special[4, 3:].sum()),
                     "back_carries_on_4th_and_3_or_more_all_snaps": int(special[4, 3:].sum())},
        "calls_per_game": {team: {names[a]: round(float(calls[o, a] / n), 2) for a in range(6)}
                           for o, team in ((0, "kicker's team"), (1, "back's team"))},
    }


def fourth_down(C, cfg):
    out = {}
    for o, team in ((0, "kicker's team"), (1, "back's team")):
        grid = []
        for y in range(1, MAX_Y + 1):
            row = []
            for x in range(1, 100):
                if y > x:
                    row.append(-1)
                    continue
                vals, p, q, alt = np.zeros((3, 3)), np.zeros(3), np.zeros(3), np.zeros(4)
                snap_table(C, 1, cfg.T, 3, 3, o, int(sidx(4, y, x)), cfg.SC0, vals, p, q, alt)
                sgn = 1.0 if o == 0 else -1.0
                best, bv = 0, sgn * alt[0]
                for k in (1, 2):
                    if alt[k] >= 0 and sgn * alt[k] > bv + 1e-13:
                        best, bv = k, sgn * alt[k]
                row.append(best)
            grid.append(row)
        out[team] = grid
    return {"legend": "rows are yards to go 1 to 15, columns are yards from the goal 1 to 99; "
                      "0 go for it, 1 field goal, 2 punt, -1 not possible", "situation": "opening kickoff, score tied",
            "choice": out}


def real_kicks(cache):
    """Distances of real NFL field goal tries in the data, for comparison."""
    pbp = pd.read_pickle(f"{cache}/pbp.pkl")
    fg = pbp[(pbp.play_type == "field_goal") & pbp.field_goal_result.notna()]
    dist = (fg.yardline_100 + 18).astype(int).values
    return {"tries": int(len(dist)), "by_distance": np.bincount(dist, minlength=120).tolist(),
            "median_distance": float(np.median(dist)), "longest_made": int(dist[(fg.field_goal_result == "made").values].max()),
            "share_60_or_longer": round(float((dist >= 60).mean()), 4)}


def main(cache, out_path, n, seed0):
    C, cfg, meta = load_context(cache)
    out = {"usage": usage(C, n, seed0), "real_field_goal_tries": real_kicks(cache), "fourth_down": fourth_down(C, cfg)}
    json.dump(out, open(out_path, "w"))
    u = out["usage"]
    print(json.dumps(u["kicker_field_goal_tries"] | {"by_distance": "..."}), json.dumps(u["calls_per_game"]))
    for team, grid in out["fourth_down"]["choice"].items():
        flat = [c for r in grid for c in r if c >= 0]
        print(team, {k: flat.count(k) for k in (0, 1, 2)})


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 3000, int(sys.argv[4]) if len(sys.argv) > 4 else 1)
