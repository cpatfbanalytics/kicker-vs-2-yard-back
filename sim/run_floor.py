"""Variant: the back gains at least 2 yards per carry, with a normal RB's upside.

Each carry is a real running back run from the same seasons, with any gain
under 2 yards raised to 2. Everything else matches run.py.

Usage: python3 run_floor.py <pbp_pickle> <out_json> [n_games] [n_drives]
"""
import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
import pandas as pd

import prep
import engine as en
from run import drive_summary, game_summary, log


def main(pbp_path, out_path, n_games, n_drives):
    out = {}
    pbp = pd.read_pickle(pbp_path)
    s = prep.scrimmage_table(pbp)
    rows = prep.play_pool_rows(s)
    p_xp, p_2pt, pat_mean, _, _ = prep.pat_rates(pbp)
    top, bot, _ = prep.offense_tiers(pbp)
    key = list(zip(rows.season, rows.posteam))
    rows["top"] = [k in top for k in key]
    rows["bot"] = [k in bot for k in key]

    store = prep.Store()
    fine = {
        "avg": prep.build_fine_pools(rows, store, 150)[0],
        "top5": prep.build_fine_pools(rows[rows.top], store, 100)[0],
        "bot5": prep.build_fine_pools(rows[rows.bot], store, 100)[0],
    }
    rb_rows = prep.rb_carry_rows(pbp, s)
    rb_norm, rb_stack, n_short = prep.rb_poolmaps(rb_rows, store)
    A = store.arrays()

    yg = rb_rows.yards_gained
    short = rb_rows[(rb_rows.d >= 3) & (rb_rows.y <= 2)]
    out["rb_carries"] = {
        "n_carries_in_pool": int(len(rb_rows)),
        "mean_yards_real": round(float(yg.mean()), 2),
        "mean_yards_floored_at_2": round(float(np.maximum(yg, 2).mean()), 2),
        "share_of_real_carries_under_2_pct": round(100 * float((yg < 2).mean()), 1),
        "share_10_plus_pct": round(100 * float((yg >= 10).mean()), 1),
        "fumble_lost_pct": round(100 * float(rb_rows.kind.isin([2, 3]).mean()), 2),
        "n_short_yardage_carries": int(n_short),
        "short_yardage_mean_real": round(float(short.yards_gained.mean()), 2),
        "short_yardage_mean_floored": round(float(np.maximum(short.yards_gained, 2).mean()), 2),
    }
    log(json.dumps(out["rb_carries"]))

    punt, _ = prep.punt_pool(s)
    fgp, _, _ = prep.fg_curve(s)
    kick_z = prep.kickoff_starts(pbp, s)
    E, _ = prep.ep_curve(rows)
    coach_go, coach_fg, _ = prep.coach_fourth_down(s)
    runs = rows[(rows.play_type == "run") & (rows.kind == 0) & (rows.offtd == 0)
                & (rows.out_of_bounds.fillna(0) == 0)]
    rb_dt = int(round(runs.dt.median()))
    K = float(E[kick_z].mean())
    td_base = 6 + pat_mean

    base = (A["start"], A["size"], A["net"], A["pen"], A["adv"], A["kind"], A["to"], A["dt"],
            A["np_flag"], punt["start"], punt["size"], punt["to"], punt["kind"], punt["dt"],
            fgp, rb_dt)
    zero_pm = np.zeros((5, en.YMAX + 1, 100), dtype=np.int32)
    GS = {
        "exact": base + (0, zero_pm, 0),
        "norm": base + (1, rb_norm, 1),
        "stack": base + (1, rb_stack, 1),
        "norm_nofum": base + (1, rb_norm, 0),
        "stack_nofum": base + (1, rb_stack, 0),
    }

    pm = {t: prep.poolmaps(fine[t])[0] for t in fine}

    def solve(pmap, has_rb, perfect, td_val, gkey, Eopp=E, K_opp=K):
        return en.solve(pmap, has_rb, perfect, td_val, Eopp, K_opp, K, td_base,
                        GS[gkey], 3000, 1e-4, 400)

    teams, values = {}, {}
    for t in ["avg", "top5", "bot5"]:
        specs = [("plain", False, False, 0, td_base, "exact"),
                 ("kicker", False, True, 1, 7.0, "exact"),
                 ("rb_exact2", True, False, 2, 8.0, "exact")]
        specs += [(f"rb_floor2_{v}", True, False, 2, 8.0, v) for v in GS if v != "exact"]
        for name, has_rb, perfect, mode, tdv, gkey in specs:
            V, pol, sweeps = solve(pm[t], has_rb, perfect, tdv, gkey)
            teams[f"{name}_{t}"] = (pm[t], pol, mode, perfect, tdv, gkey)
            values[f"{name}_{t}"] = V
            log("solved", f"{name}_{t}", "sweeps", sweeps, "V(1st&10 own 25)=", round(float(V[1, 10, 75]), 3))
    for name in [n for n in teams if n.startswith("rb_floor2")]:
        V = values[name]
        Eh = np.zeros(100)
        for z in range(1, 100):
            Eh[z] = V[1, min(10, z), z]
        Kh = float(np.mean([V[1, 10, z] for z in kick_z]))
        _, polo, _ = solve(pm["avg"], False, False, td_base, "exact", Eopp=Eh, K_opp=Kh)
        teams["opp_vs_" + name] = (pm["avg"], polo, 0, False, td_base, "exact")

    names = ["PLAY", "RB", "FG", "PUNT"]
    out["policy_notes"] = {}
    for name in ["rb_floor2_norm_avg", "rb_floor2_stack_avg"]:
        pol = teams[name][1]
        share = np.mean([pol[d, y, x] == en.RB for d in (1, 2, 3, 4) for y in range(1, 21)
                         for x in range(max(y, 1), 100)])
        out["policy_notes"][name] = {
            "share_of_states_where_he_carries_pct": round(100 * float(share), 1),
            "1st&10": {str(x): names[pol[1, 10, x]] for x in (95, 75, 50, 25)},
            "2nd&8": {str(x): names[pol[2, 8, x]] for x in (75, 50, 25)},
            "3rd&6": {str(x): names[pol[3, 6, x]] for x in (75, 50, 25)},
            "3rd&10": {str(x): names[pol[3, 10, x]] for x in (75, 50, 25)},
            "4th&2": {str(x): names[pol[4, 2, x]] for x in (95, 75, 50, 25)},
            "4th&4": {str(x): names[pol[4, 4, x]] for x in (75, 50, 25)},
            "4th&8": {str(x): names[pol[4, 8, x]] for x in (75, 50, 25)},
        }
    log(json.dumps(out["policy_notes"]))

    drives = prep.real_drives(s, pat_mean)
    starts_all = drives.x0.values.astype(np.int32)
    out["drives"] = {}
    for i, name in enumerate(n for n in teams if not n.startswith("opp_")):
        pmap, pol, mode, perfect, tdv, gkey = teams[name]
        res = en.sim_drives(n_drives, 300 + i, starts_all, pmap, pol, perfect, GS[gkey], coach_go, coach_fg)
        out["drives"][name] = drive_summary(res, n_drives, tdv)
        log("drives", name, json.dumps(out["drives"][name]))

    def run_games(a, b, seed, gkey):
        ta, tb = teams[a], teams[b]
        res = en.sim_games(n_games, seed, np.stack([ta[0], tb[0]]), np.stack([ta[1], tb[1]]),
                           np.array([ta[2], tb[2]], dtype=np.int64), np.array([ta[3], tb[3]]),
                           GS[gkey], coach_go, coach_fg, kick_z, p_xp, p_2pt)
        return game_summary(*res)

    out["games"] = {}
    matchups = [("kicker_avg", "plain_avg", "exact"), ("rb_exact2_avg", "plain_avg", "exact")]
    for t in ["avg", "top5", "bot5"]:
        for v in ["norm", "stack", "norm_nofum", "stack_nofum"]:
            h = f"rb_floor2_{v}_{t}"
            matchups.append((h, "opp_vs_" + h, v))
            matchups.append((f"kicker_{t}", h, v))
    for i, (a, b, gkey) in enumerate(matchups):
        r = run_games(a, b, 7000 + i, gkey)
        out["games"][f"{a} vs {b}"] = r
        log("games", a, "vs", b, json.dumps(r))

    with open(out_path, "w") as f:
        json.dump(out, f, indent=1)
    log("wrote", out_path)


if __name__ == "__main__":
    n_games = int(sys.argv[3]) if len(sys.argv) > 3 else 400000
    n_drives = int(sys.argv[4]) if len(sys.argv) > 4 else 1000000
    main(sys.argv[1], sys.argv[2], n_games, n_drives)
