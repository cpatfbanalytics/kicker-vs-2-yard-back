"""Side check: what if the perfect kicker's team kicks a field goal on every snap?

Compares that rule with the solved optimal strategy, no blocked kicks.
Usage: python3 check_always_kick.py <cache_dir> <out_json>
"""
import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
import solve
from game import sidx
from run_optimal import get_model, log

ALWAYS = {"on": False}
_orig = solve.team_arrays


def patched(Mdl, types, C):
    TA = _orig(Mdl, types, C)
    if ALWAYS["on"]:
        # every "play" by team A is a field goal try from that yard line; kneels and punts stay available
        TA["rowpool"][0, :, :, :] = TA["fgpool"][0][Mdl["sx"]]
    return TA


solve.team_arrays = patched


def ranges(xs):
    out, xs = [], sorted(xs)
    for x in xs:
        if out and x == out[-1][1] + 1:
            out[-1][1] = x
        else:
            out.append([x, x])
    return out


def main(cache, out_path):
    cfg = solve.Cfg(tick=5, smax=28)
    M = get_model(cache, "none")
    out = {}
    r, pol, TA = solve.solve_matchup(M, ("kicker", "plain"), cfg, C=1, mode=0)
    act = pol[0]
    out["optimal_vs_average"] = r["win_prob_A"]
    kick = {}
    for d in (1, 2, 3, 4):
        xs = [x for x in range(10, 100) if act[0, sidx(d, 10, x), cfg.SC0] == 1]
        kick[f"down {d} and 10"] = ranges(xs)
    out["kicks_at_kickoff_tied_by_yards_from_goal"] = kick
    log("optimal vs average", round(r["win_prob_A"], 4), json.dumps(kick))
    ALWAYS["on"] = True
    for opp in ("plain", "rbx"):
        r, _, _ = solve.solve_matchup(M, ("kicker", opp), cfg, C=1, mode=0)
        out[f"always_kick_vs_{opp}"] = r["win_prob_A"]
        log("always kick vs", opp, round(r["win_prob_A"], 4))
        with open(out_path, "w") as f:
            json.dump(out, f, indent=1)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
