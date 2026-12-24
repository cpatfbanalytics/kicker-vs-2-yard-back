"""What if the exactly-2 back may not be used on two-point tries?

Everything else is the headline setup. After a touchdown his team chooses between a normal extra point and a
two-point try run by its ordinary players, which succeeds at the real NFL rate. He can still carry on every
other snap.

Usage:
  python3 run_no_two_point.py solve <cache_dir> <no_blocks_json> <with_blocks_json> <real_mix_with_blocks_json> <out_json>
  python3 run_no_two_point.py games <cache_dir> <out_dir> [n_games] [seed]
  python3 run_no_two_point.py check <cache_dir> <out_json>

"solve" computes the win probabilities and compares each with the saved result where he may take the try
(the three saved result files of the headline and blocked-kick versions).
"games" solves the head-to-head matchup once more with every value kept, then plays whole games forward.
"check" reaches the head-to-head number a second way: the headline setup with the back's two-point rate
overwritten by the ordinary one. It must match the saved number exactly.
"""
import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import solve
from run_optimal import NAMES, log, get_model

BACK = "rbx_no2"
# block mode, team A, team B, play-calling (0 both coaches optimal, 2 real play-call rates on ordinary snaps)
JOBS = [("none", "kicker", BACK, 0), ("none", BACK, "plain", 0),
        ("none", "kicker", BACK, 2), ("none", BACK, "plain", 2),
        ("held", "kicker", BACK, 0), ("held", BACK, "plain", 0),
        ("trend", "kicker", BACK, 0), ("held", "kicker", BACK, 2), ("trend", "kicker", BACK, 2)]
BLOCK_LABEL = {"none": "no blocked kicks", "held": "block risk flat past 70 yards",
               "trend": "block risk rising past 70 yards"}


def base_name(t):
    return NAMES["rbx" if t == BACK else t]


def stage_solve(cache, no_blocks_path, blocks_path, real_mix_blocks_path, out_path, tick=5, smax=28):
    cfg = solve.Cfg(tick=tick, smax=smax)
    # saved results to compare with: no blocks (both kinds of play-calling), blocks with optimal calls, blocks with real rates
    base = {"none": json.load(open(no_blocks_path)), "blocks optimal": json.load(open(blocks_path)),
            "blocks real mix": json.load(open(real_mix_blocks_path))}
    for b in base.values():
        assert b["config"]["tick_seconds"] == tick and b["config"]["max_score_gap"] == smax, "grids differ"
    out = {"config": {"tick_seconds": tick, "max_score_gap": smax, "timeout_window_seconds": cfg.WIN * tick},
           "matchups": {}}
    if os.path.exists(out_path):
        prior = json.load(open(out_path))
        if prior.get("config") == out["config"]:
            out = prior
    models = {}
    for block, a, b, kmode in JOBS:
        calls = "optimal" if kmode == 0 else "real mix"
        key = f"{NAMES[a]} vs {NAMES[b]} [{calls}, {BLOCK_LABEL[block]}]"
        if key in out["matchups"]:
            continue
        if block not in models:
            models[block] = get_model(cache, block)
        M = models[block]
        r, _, _ = solve.solve_matchup(M, (a, b), cfg, C=1, mode=0, log=None, kmode=kmode)
        base_key = f"{base_name(a)} vs {base_name(b)} [{calls if block == 'none' else block}]"
        src = "none" if block == "none" else ("blocks optimal" if kmode == 0 else "blocks real mix")
        b0 = base[src]["matchups"][base_key]["win_prob_A"]
        row = {"types": [a, b], "play_calling": calls, "kicks": BLOCK_LABEL[block],
               "win_prob_A": r["win_prob_A"],
               "win_prob_A_if_A_receives_first": r["win_prob_A_if_A_receives_first"],
               "win_prob_A_if_B_receives_first": r["win_prob_A_if_B_receives_first"],
               "overtime_win_prob_A": r["overtime_win_prob_A"],
               "compared_with": base_key,
               "win_prob_A_when_he_may_take_the_try": b0,
               "change_in_points": round(100 * (r["win_prob_A"] - b0), 2)}
        if b == "plain":
            row["wins_in_17_games"] = round(17 * r["win_prob_A"], 2)
            row["wins_in_17_games_when_he_may_take_the_try"] = round(17 * b0, 2)
        out["matchups"][key] = row
        out["rates_after_a_touchdown"] = {"extra_point_good": round(float(M["p_xp_normal"]), 4),
                                          "two_point_try_ordinary_players": round(float(M["p_2pt"]), 4),
                                          "two_point_try_exactly_2_back": round(float(M["p2_rb"]), 4)}
        log(key, round(r["win_prob_A"], 4), "was", round(b0, 4))
        json.dump(out, open(out_path, "w"), indent=1)
    log("wrote", out_path)


def stage_games(cache, out_dir, n, seed):
    import simulate_games as sg
    sg.TYPES = ("kicker", BACK)                 # its values go to their own folder, next to the headline ones
    if not os.path.exists(f"{sg.values_dir(cache)}/meta.json"):
        sg.stage_solve(cache)
    sg.stage_run(cache, out_dir, n, seed)
    os.remove(f"{out_dir}/typical_game.json")   # no video is made for this version


def stage_check(cache, out_path, tick=5, smax=28):
    saved = json.load(open(out_path))
    assert saved["config"]["tick_seconds"] == tick and saved["config"]["max_score_gap"] == smax, "grids differ"
    key = f"{NAMES['kicker']} vs {NAMES[BACK]} [optimal, {BLOCK_LABEL['none']}]"
    M = dict(get_model(cache, "none"))
    M["p2_rb"] = M["p_2pt"]
    r, _, _ = solve.solve_matchup(M, ("kicker", "rbx"), solve.Cfg(tick=tick, smax=smax), C=1, mode=0, log=None, kmode=0)
    same = r["win_prob_A"] == saved["matchups"][key]["win_prob_A"]
    saved["check_headline_setup_with_the_ordinary_two_point_rate"] = {"matchup": key, "win_prob_A": r["win_prob_A"],
                                                                      "identical_to_saved": bool(same)}
    json.dump(saved, open(out_path, "w"), indent=1)
    log("second way", r["win_prob_A"], "saved", saved["matchups"][key]["win_prob_A"], "identical", same)
    assert same, "the two ways of barring him from two-point tries disagree"


if __name__ == "__main__":
    if sys.argv[1] == "solve":
        stage_solve(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5], sys.argv[6])
    elif sys.argv[1] == "check":
        stage_check(sys.argv[2], sys.argv[3])
    else:
        stage_games(sys.argv[2], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 10000,
                    int(sys.argv[5]) if len(sys.argv) > 5 else 1)
