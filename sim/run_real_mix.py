"""Sensitivity run: ordinary snaps follow real play-call and box rates, every other choice is optimal.

Fourth downs, field goals, punts, kneels, tempo, timeouts, two-point tries and
when to hand the ball to the special back are all still chosen to maximise win
probability. On a special-back carry the defense answers with its best box.

Usage: python3 run_real_mix.py <cache_dir> <out_json> <tick_seconds> <max_score_gap> <channels>
"""
import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import solve
from run_optimal import NAMES, log, get_model, policy_notes


def main(cache, out_path, tick, smax, C):
    cfg = solve.Cfg(tick=tick, smax=smax)
    out = {"config": {"tick_seconds": tick, "max_score_gap": smax, "channels": C,
                      "timeout_window_seconds": cfg.WIN * tick, "play_calling": "real mix on ordinary snaps"}}
    M = {m: get_model(cache, m) for m in ("held", "trend")}
    prior = json.load(open(out_path)) if os.path.exists(out_path) else {}
    if prior.get("config") != out["config"]:
        prior = {}
    jobs = [("plain", "plain", "held", C), ("kicker", "rbx", "held", 1), ("kicker", "plain", "held", 1),
            ("rbx", "plain", "held", 1), ("kicker", "rbx", "trend", 1), ("kicker", "plain", "trend", 1),
            ("rbf", "plain", "held", 1), ("kicker", "rbf", "held", 1), ("kicker", "rbf", "trend", 1)]
    out["matchups"] = dict(prior.get("matchups", {}))
    for a, b, mode, c in jobs:
        key = f"{NAMES[a]} vs {NAMES[b]} [{mode}]"
        if key in out["matchups"]:
            continue
        r, pol, TA = solve.solve_matchup(M[mode], (a, b), cfg, C=c, mode=0, log=log, kmode=2)
        r["block_mode"] = mode
        r["policy_at_kickoff_tied"] = policy_notes(pol, TA, cfg)
        out["matchups"][key] = r
        log(key, json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()
                             if k != "policy_at_kickoff_tied"}))
        with open(out_path, "w") as f:
            json.dump(out, f, indent=1)
    log("wrote", out_path)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]))
