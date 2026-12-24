"""How much do the headline numbers move with the two grid settings of the solver?

Solves the three headline matchups (no blocked kicks, fully optimal) on two other grids and compares them with the
saved headline results: a 10-second clock step instead of 5, and a score gap tracked to 35 points instead of 28.

A play uses one clock step, so the clock step also sets how long a play lasts. The 10-second run is therefore a
coarser model of the clock, not only a coarser grid.

Usage: python3 check_sensitivity.py <cache_dir> <headline_json> <out_json>
"""
import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import solve
from run_optimal import NAMES, log, get_model

JOBS = [("kicker", "rbx"), ("kicker", "plain"), ("rbx", "plain")]
GRIDS = [("10-second clock step", 10, 28), ("score gap tracked to 35", 5, 35)]


def main(cache, base_path, out_path):
    base = json.load(open(base_path))
    M = get_model(cache, "none")
    out = {"baseline": base["config"], "runs": {}}
    if os.path.exists(out_path):
        out["runs"] = json.load(open(out_path)).get("runs", {})
    for label, tick, smax in GRIDS:
        cfg = solve.Cfg(tick=tick, smax=smax)
        run = out["runs"].setdefault(label, {"tick_seconds": tick, "max_score_gap": smax, "matchups": {}})
        for a, b in JOBS:
            key = f"{NAMES[a]} vs {NAMES[b]} [optimal]"
            if key in run["matchups"]:
                continue
            r, _, _ = solve.solve_matchup(M, (a, b), cfg, C=1, mode=0, log=None, kmode=0)
            b0 = base["matchups"][key]["win_prob_A"]
            run["matchups"][key] = {"win_prob_A": r["win_prob_A"], "headline_win_prob_A": b0,
                                    "change_in_points": round(100 * (r["win_prob_A"] - b0), 2)}
            log(label, key, round(r["win_prob_A"], 4), "headline", round(b0, 4))
            json.dump(out, open(out_path, "w"), indent=1)
    worst = max(abs(m["change_in_points"]) for run in out["runs"].values() for m in run["matchups"].values())
    out["largest_change_in_points"] = worst
    json.dump(out, open(out_path, "w"), indent=1)
    log("largest change", worst)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3])
