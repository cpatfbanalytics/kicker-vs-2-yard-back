"""No blocked kicks: perfect kicker vs exactly-2 back, head to head and each against an average team.

Runs the fully optimal version first, then the version with real play-call rates on ordinary snaps.
The last four jobs add the floor-2 back under the same rules.

Usage: python3 run_no_blocks.py <cache_dir> <out_json> <tick_seconds> <max_score_gap>
"""
import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import solve
from run_optimal import NAMES, log, get_model, policy_notes


def main(cache, out_path, tick, smax):
    cfg = solve.Cfg(tick=tick, smax=smax)
    out = {"config": {"tick_seconds": tick, "max_score_gap": smax, "block_mode": "none",
                      "timeout_window_seconds": cfg.WIN * tick}}
    M = get_model(cache, "none")
    out["inputs_kicks"] = M["info"]["kicks"]
    prior = json.load(open(out_path)) if os.path.exists(out_path) else {}
    if prior.get("config") != out["config"]:
        prior = {}
    jobs = [("kicker", "rbx", 0), ("kicker", "plain", 0), ("rbx", "plain", 0),
            ("kicker", "rbx", 2), ("kicker", "plain", 2), ("rbx", "plain", 2),
            ("rbf", "plain", 0), ("kicker", "rbf", 0), ("rbf", "plain", 2), ("kicker", "rbf", 2)]
    out["matchups"] = dict(prior.get("matchups", {}))
    for a, b, kmode in jobs:
        key = f"{NAMES[a]} vs {NAMES[b]} [{'optimal' if kmode == 0 else 'real mix'}]"
        if key in out["matchups"]:
            continue
        r, pol, TA = solve.solve_matchup(M, (a, b), cfg, C=1, mode=0, log=None, kmode=kmode)
        r["play_calling"] = "optimal" if kmode == 0 else "real mix"
        r["policy_at_kickoff_tied"] = policy_notes(pol, TA, cfg)
        out["matchups"][key] = r
        log(key, json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()
                             if k != "policy_at_kickoff_tied"}))
        with open(out_path, "w") as f:
            json.dump(out, f, indent=1)
    log("wrote", out_path)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]))
