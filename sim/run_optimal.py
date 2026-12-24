"""Exact, both-sides-optimal version of kicker vs running back.

Usage: python3 run_optimal.py <cache_dir> <out_json> <tick_seconds> <max_score_gap> <channels> [quick]
"""
import os
import sys
import json
import time
import pickle

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
import pandas as pd

import prep2
import solve
from game import sidx

T0 = time.time()
NAMES = {"plain": "average team", "kicker": "perfect kicker", "rbx": "exactly-2 back", "rbf": "floor-2 back",
         "rbx_no2": "exactly-2 back kept off two-point tries"}


def log(*a):
    print(f"[{time.time() - T0:7.1f}s]", *a, flush=True)


def get_model(cache, mode, detail=False):
    path = f"{cache}/model_{mode}{'_detail' if detail else ''}.pkl"
    if os.path.exists(path):
        return pickle.load(open(path, "rb"))
    pbp = pd.read_pickle(f"{cache}/pbp.pkl")
    part = pd.read_pickle(f"{cache}/part.pkl")
    M = prep2.build(pbp, part, mode, detail=detail)
    M.pop("table")
    pickle.dump(M, open(path, "wb"))
    return M


def policy_notes(pol, TA, cfg):
    """What each offense and the defense facing it do at kickoff, score tied."""
    act, pp, pq = pol
    s0 = cfg.SC0
    spots = [("1st&10 own 25", 1, 10, 75), ("1st&10 midfield", 1, 10, 50), ("1st&10 opp 25", 1, 10, 25),
             ("2nd&5 midfield", 2, 5, 50), ("3rd&2 midfield", 3, 2, 50), ("3rd&8 midfield", 3, 8, 50),
             ("4th&1 own 30", 4, 1, 70), ("4th&1 midfield", 4, 1, 50), ("4th&5 opp 40", 4, 5, 40),
             ("4th&10 own 30", 4, 10, 70), ("4th&goal at 2", 4, 2, 2)]
    out = {}
    for o in range(2):
        rows = {}
        for name, d, y, x in spots:
            st = sidx(d, y, x)
            a = int(act[o, st, s0])
            if a == 0:
                p = pp[o, st, s0]
                q = pq[o, st, s0]
                rows[name] = {"offense": {"pass": round(float(p[0]), 2), "run": round(float(p[1]), 2),
                                          "special back": round(float(p[2]), 2)},
                              "defense box": {"light": round(float(q[0]), 2), "standard": round(float(q[1]), 2),
                                              "stacked": round(float(q[2]), 2)}}
            else:
                rows[name] = ["", "FIELD GOAL", "PUNT", "KNEEL"][a]
        kick = {}
        for d in range(1, 5):
            xs = [x for x in range(10, 100) if act[o, sidx(d, 10, x), s0] == 1]
            far = max(xs) if xs else 0                  # the kick taken farthest from the opposing goal line
            spot = f"own {100 - far}" if far > 50 else ("midfield" if far == 50 else f"the opposing {far}")
            kick[f"down {d}, 10 to go"] = (f"kicks from {len(xs)} of 90 yard lines; farthest is {spot}"
                                           if xs else "never kicks")
        rows["field goal use"] = kick
        out[f"{'A' if o == 0 else 'B'} offense ({NAMES[TA['types'][o]]})"] = rows
    return out


def main(cache, out_path, tick, smax, C, quick):
    cfg = solve.Cfg(tick=tick, smax=smax)
    out = {"config": {"tick_seconds": tick, "max_score_gap": smax, "channels": C,
                      "timeout_window_seconds": cfg.WIN * tick}}
    M = {m: get_model(cache, m) for m in ("held", "trend")}
    prior = json.load(open(out_path)) if os.path.exists(out_path) else {}
    if prior.get("config") != out["config"]:
        prior = {}
    out["inputs"] = M["held"]["info"]
    out["inputs_trend_block_prob"] = M["trend"]["info"]["kicks"]["block_prob_by_distance"]

    # model check: real play-calling tendencies should reproduce real scoring and snap counts
    if "check_real_tendencies" in prior:
        out["check_real_tendencies"] = prior["check_real_tendencies"]
    else:
        r, _, _ = solve.solve_matchup(M["held"], ("plain", "plain"), cfg, C=6, mode=1)
        out["check_real_tendencies"] = {"points_per_team": round(r["points_A"], 2),
                                        "snaps_per_team": round(r["snaps_total"] / 2, 1),
                                        "real_points_per_team": 22.79, "real_snaps_per_team": 72.8}
    rd_ = M["held"]["info"]["real_drives_q1_q3"]
    out["check_real_tendencies"]["drive_points_model"] = round(solve.drive_check(M["held"], 6 + rd_["points_after_td"], 3.0), 3)
    out["check_real_tendencies"]["drive_points_real"] = rd_["points_per_drive"]
    out["check_real_tendencies"]["drive_td_pct_model"] = round(100 * solve.drive_check(M["held"], 1.0, 0.0), 1)
    out["check_real_tendencies"]["drive_td_pct_real"] = rd_["td_pct"]
    log("check", json.dumps(out["check_real_tendencies"]))
    with open(out_path, "w") as f:
        json.dump(out, f, indent=1)

    jobs = [("plain", "plain", "held", C), ("kicker", "plain", "held", C), ("rbx", "plain", "held", C),
            ("rbf", "plain", "held", C), ("kicker", "rbx", "held", C), ("kicker", "rbf", "held", C),
            ("kicker", "plain", "trend", 1), ("kicker", "rbx", "trend", 1), ("kicker", "rbf", "trend", 1)]
    if quick:
        jobs = [(a, b, m, 1) for a, b, m, c in jobs]
    out["matchups"] = dict(prior.get("matchups", {}))
    for a, b, mode, c in jobs:
        if f"{NAMES[a]} vs {NAMES[b]} [{mode}]" in out["matchups"]:
            continue
        r, pol, TA = solve.solve_matchup(M[mode], (a, b), cfg, C=c, mode=0, log=None if quick else log)
        r["block_mode"] = mode
        r["policy_at_kickoff_tied"] = policy_notes(pol, TA, cfg)
        key = f"{NAMES[a]} vs {NAMES[b]} [{mode}]"
        out["matchups"][key] = r
        log(key, json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()
                             if k != "policy_at_kickoff_tied"}))
        with open(out_path, "w") as f:
            json.dump(out, f, indent=1)
    log("wrote", out_path)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]),
         len(sys.argv) > 6 and sys.argv[6] == "quick")
