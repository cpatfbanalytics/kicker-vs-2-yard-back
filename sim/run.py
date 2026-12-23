"""Kicker vs 2-yard running back, tested on real NFL play-by-play.

Usage: python3 run.py <pbp_pickle> <out_json> [n_games] [n_drives]
"""
import os
import sys
import json
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
import pandas as pd

import prep
import engine as en

T0 = time.time()


def log(*a):
    print(f"[{time.time() - T0:6.1f}s]", *a, flush=True)


def drive_summary(res, n, td_pts):
    ev, fg_att, punts, downs, plays, series, series_ok, rb_plays = res
    return {
        "points_per_drive": round((ev[en.TD] * td_pts + ev[en.FGM] * 3) / n, 3),
        "td_pct": round(100 * ev[en.TD] / n, 1),
        "fg_pct": round(100 * ev[en.FGM] / n, 1),
        "missed_fg_pct": round(100 * (fg_att - ev[en.FGM]) / n, 1),
        "punt_pct": round(100 * punts / n, 1),
        "turnover_pct": round(100 * (ev[en.TOV] + ev[en.DEFTD]) / n, 1),
        "downs_pct": round(100 * downs / n, 1),
        "safety_pct": round(100 * ev[en.SAFETY] / n, 2),
        "plays_per_drive": round(plays / n, 2),
        "series_conversion_pct": round(100 * series_ok / series, 1),
        "rb_share_of_plays_pct": round(100 * rb_plays / plays, 1),
    }


def game_summary(scores, ot, drives, snaps):
    n = len(scores)
    a, b = scores[:, 0], scores[:, 1]
    win = (a > b).sum() + (ot == 0).sum() + 0.5 * (ot == 2).sum()
    p = win / n
    return {
        "win_pct": round(100 * p, 2),
        "se_pct": round(100 * np.sqrt(p * (1 - p) / n), 2),
        "wins_per_17": round(17 * p, 1),
        "points_for": round(float(a.mean()), 1),
        "points_against": round(float(b.mean()), 1),
        "overtime_pct": round(100 * float((ot >= 0).mean()), 1),
        "drives_per_game": round(drives[0] / n, 1),
        "opp_drives_per_game": round(drives[1] / n, 1),
        "snaps_per_game": round(snaps[0] / n, 1),
        "opp_snaps_per_game": round(snaps[1] / n, 1),
        "n_games": int(n),
    }


def main(pbp_path, out_path, n_games, n_drives):
    out = {}
    pbp = pd.read_pickle(pbp_path)
    s = prep.scrimmage_table(pbp)
    rows = prep.play_pool_rows(s)
    log("snaps", len(s), "sampled play pool", len(rows))

    p_xp, p_2pt, pat_mean, n_xp, n_2pt = prep.pat_rates(pbp)
    top, bot, tier_tbl = prep.offense_tiers(pbp)
    key = list(zip(rows.season, rows.posteam))
    rows["top"] = [k in top for k in key]
    rows["bot"] = [k in bot for k in key]

    store = prep.Store()
    fine = {}
    fine["avg"], lv_all = prep.build_fine_pools(rows, store, 150)
    fine["top5"], lv_top = prep.build_fine_pools(rows[rows.top], store, 100)
    fine["bot5"], lv_bot = prep.build_fine_pools(rows[rows.bot], store, 100)
    A = store.arrays()
    log("pool cells by fallback level avg/top5/bot5", lv_all.tolist(), lv_top.tolist(), lv_bot.tolist())

    punt, n_punt = prep.punt_pool(s)
    fgp, fg_emp, n_fg = prep.fg_curve(s)
    kick_z = prep.kickoff_starts(pbp, s)
    E, ep_tbl = prep.ep_curve(rows)
    coach_go, coach_fg, n_4th = prep.coach_fourth_down(s)
    runs = rows[(rows.play_type == "run") & (rows.kind == 0) & (rows.offtd == 0) & (rows.out_of_bounds.fillna(0) == 0)]
    rb_dt = int(round(runs.dt.median()))
    K = float(E[kick_z].mean())
    td_base = 6 + pat_mean

    G = (A["start"], A["size"], A["net"], A["pen"], A["adv"], A["kind"], A["to"], A["dt"],
         A["np_flag"], punt["start"], punt["size"], punt["to"], punt["kind"], punt["dt"],
         fgp, rb_dt, 0, np.zeros((5, en.YMAX + 1, 100), dtype=np.int32), 0)

    out["inputs"] = {
        "seasons": "2016-2025 regular season",
        "games": int(pbp.game_id.nunique()),
        "snaps": int(len(s)),
        "play_pool_rows": int(len(rows)),
        "play_pool_rows_top5": int(rows.top.sum()),
        "play_pool_rows_bot5": int(rows.bot.sum()),
        "punts": int(n_punt), "field_goals": int(n_fg), "kickoffs": int(len(kick_z)),
        "fourth_down_decisions": int(n_4th),
        "xp_rate": round(p_xp, 4), "xp_attempts": int(n_xp),
        "two_point_rate": round(p_2pt, 4), "two_point_attempts": int(n_2pt),
        "avg_points_after_td": round(pat_mean, 3),
        "kickoff_mean_start_own_yardline": round(100 - float(kick_z.mean()), 1),
        "rb_seconds_per_carry": rb_dt,
        "fg_make_prob_by_los": {str(x): round(float(fgp[x]), 3) for x in (5, 15, 25, 30, 35, 40, 45)},
        "ep_1st_and_10": {str(x): round(float(E[x]), 2) for x in (95, 75, 50, 25, 10, 3)},
        "kickoff_ep": round(K, 3),
    }
    log(json.dumps(out["inputs"]))

    # ---- real drives
    drives = prep.real_drives(s, pat_mean)
    val = drives[drives.qtr.isin([1, 3])]
    share = lambda d, r: round(100 * float((d.result == r).mean()), 1)
    def real_stats(d):
        return {
            "n_drives": int(len(d)),
            "points_per_drive": round(float(d.pts.mean()), 3),
            "td_pct": share(d, "Touchdown"), "fg_pct": share(d, "Field goal"),
            "missed_fg_pct": share(d, "Missed field goal"), "punt_pct": share(d, "Punt"),
            "turnover_pct": round(share(d, "Turnover") + share(d, "Opp touchdown"), 1),
            "downs_pct": share(d, "Turnover on downs"), "safety_pct": share(d, "Safety"),
            "end_of_half_pct": share(d, "End of half"),
        }
    ser = s[s.play_type.isin(["pass", "run", "no_play", "punt", "field_goal"])].groupby(
        ["game_id", "series"], sort=False).agg(ok=("series_success", "first"), qtr=("qtr", "first"))
    out["real"] = {
        "all_drives": real_stats(drives),
        "drives_starting_q1_q3": real_stats(val),
        "series_conversion_pct_q1_q3": round(100 * float(ser[ser.qtr.isin([1, 3])].ok.mean()), 1),
        "points_per_team_game": round(float(
            pbp.dropna(subset=["posteam_score_post"]).groupby("game_id")[
                ["posteam_score_post", "defteam_score_post"]].last().sum(axis=1).mean() / 2), 2),
    }

    # ---- step 1: re-score real drives for the kicker
    to3 = ["Punt", "Turnover on downs", "Missed field goal", "End of half"]
    def rescore(d):
        k = np.select([d.result == "Touchdown", d.result == "Field goal", d.result.isin(to3)],
                      [7.0, 3.0, 3.0], 0.0)
        return round(float(k.mean()), 3)
    no_eoh = drives[drives.result != "End of half"]
    tkey = list(zip(drives.season, drives.posteam))
    d_top = drives[[k in top for k in tkey]]
    d_bot = drives[[k in bot for k in tkey]]
    out["kicker_rescore"] = {
        "actual_ppd_all_drives": round(float(drives.pts.mean()), 3),
        "kicker_ppd_all_drives": rescore(drives),
        "actual_ppd_excl_end_of_half": round(float(no_eoh.pts.mean()), 3),
        "kicker_ppd_excl_end_of_half": rescore(no_eoh),
        "actual_ppd_top5_offenses": round(float(d_top.pts.mean()), 3),
        "kicker_ppd_top5_offenses": rescore(d_top),
        "actual_ppd_bot5_offenses": round(float(d_bot.pts.mean()), 3),
        "kicker_ppd_bot5_offenses": rescore(d_bot),
        "share_of_drives_changed_to_3_pct": round(100 * float(drives.result.isin(to3).mean()), 1),
        "kick_on_first_down_ppd": 3.0,
    }
    log("real", json.dumps(out["real"]))
    log("kicker rescore", json.dumps(out["kicker_rescore"]))

    # ---- teams
    pm = {}
    for t in fine:
        pm[t + "_std"], pm[t + "_pess"] = prep.poolmaps(fine[t])
    pol_coach = np.full((5, en.YMAX + 1, 100), en.PLAY, dtype=np.int8)
    pol_coach[4] = en.COACH

    def solve(pmap, has_rb, perfect, td_val, Eopp=E, K_opp=K, K_us=K):
        V, pol, sweeps = en.solve(pmap, has_rb, perfect, td_val, Eopp, K_opp, K_us, td_base,
                                  G, 3000, 1e-4, 400)
        return V, pol, sweeps

    teams, values = {}, {}
    teams["coach_avg"] = (pm["avg_std"], pol_coach, 0, False, td_base)
    for t in ["avg", "top5", "bot5"]:
        for name, pmk, has_rb, perfect, mode, tdv in [
            ("plain", "_std", False, False, 0, td_base),
            ("kicker", "_std", False, True, 1, 7.0),
            ("rb_opt", "_std", True, False, 2, 8.0),
            ("rb_pess", "_pess", True, False, 2, 8.0),
        ]:
            V, pol, sweeps = solve(pm[t + pmk], has_rb, perfect, tdv)
            teams[f"{name}_{t}"] = (pm[t + pmk], pol, mode, perfect, tdv)
            values[f"{name}_{t}"] = V
            log("solved", f"{name}_{t}", "sweeps", sweeps, "V(1st&10 own 25)=", round(float(V[1, 10, 75]), 3))
    out["ep_check"] = {"model_ep_own25": round(float(E[75]), 3),
                       "solved_plain_avg_own25": round(float(values["plain_avg"][1, 10, 75]), 3)}

    # opponents that adjust their 4th-down choices to the team they face
    zs = np.arange(100)
    for name in list(teams):
        if name.startswith(("kicker", "rb_")):
            V = values[name]
            Eh = np.zeros(100)
            for z in range(1, 100):
                Eh[z] = V[1, min(10, z), z]
            Kh = float(np.mean([V[1, 10, z] for z in kick_z]))
            Vo, polo, sweeps = solve(pm["avg_std"], False, False, td_base, Eopp=Eh, K_opp=Kh, K_us=K)
            teams["opp_vs_" + name] = (pm["avg_std"], polo, 0, False, td_base)
            log("solved opponent adjusted to", name, "sweeps", sweeps)

    # ---- policy notes
    def act_name(a):
        return ["PLAY", "RB", "FG", "PUNT", "COACH"][int(a)]
    notes = {}
    for name in ["plain_avg", "kicker_avg", "rb_opt_avg", "rb_pess_avg", "opp_vs_kicker_avg"]:
        pol = teams[name][1]
        notes[name] = {
            "1st&10": {str(x): act_name(pol[1, 10, x]) for x in (95, 75, 50, 25)},
            "2nd&6": {str(x): act_name(pol[2, 6, x]) for x in (75, 50, 25)},
            "2nd&4": {str(x): act_name(pol[2, 4, x]) for x in (75, 50, 25)},
            "3rd&10": {str(x): act_name(pol[3, 10, x]) for x in (95, 75, 50, 25)},
            "3rd&3": {str(x): act_name(pol[3, 3, x]) for x in (75, 50, 25)},
            "4th&1": {str(x): act_name(pol[4, 1, x]) for x in (95, 75, 50, 25, 5)},
            "4th&4": {str(x): act_name(pol[4, 4, x]) for x in (75, 50, 35, 25, 5)},
            "4th&10": {str(x): act_name(pol[4, 10, x]) for x in (75, 50, 35, 25)},
        }
    kp = teams["kicker_avg"][1]
    notes["kicker_avg"]["share_of_states_kicking_before_4th_down_pct"] = round(
        100 * float(np.mean([kp[d, y, x] == en.FG for d in (1, 2, 3) for y in range(1, 21) for x in range(max(y, 1), 100)])), 1)
    out["policy_notes"] = notes

    # ---- step 2: drives from real starting spots
    starts_val = val.x0.values.astype(np.int32)
    starts_all = drives.x0.values.astype(np.int32)
    def run_drives(name, starts, seed):
        pmap, pol, mode, perfect, tdv = teams[name]
        res = en.sim_drives(n_drives, seed, starts, pmap, pol, perfect, G, coach_go, coach_fg)
        return drive_summary(res, n_drives, tdv)
    out["validation_coach_policy_q1_q3_starts"] = run_drives("coach_avg", starts_val, 11)
    log("validation sim", json.dumps(out["validation_coach_policy_q1_q3_starts"]))
    out["drives"] = {}
    for i, name in enumerate(n for n in teams if not n.startswith("opp_")):
        out["drives"][name] = run_drives(name, starts_all, 100 + i)
        log("drives", name, json.dumps(out["drives"][name]))

    # ---- steps 4 and 5: full games
    G_fast = G[:15] + (25,) + G[16:]
    def run_games(a, b, seed, G=G):
        ta, tb = teams[a], teams[b]
        PM = np.stack([ta[0], tb[0]])
        POL = np.stack([ta[1], tb[1]])
        tdmode = np.array([ta[2], tb[2]], dtype=np.int64)
        perfect = np.array([ta[3], tb[3]])
        res = en.sim_games(n_games, seed, PM, POL, tdmode, perfect, G, coach_go, coach_fg,
                           kick_z, p_xp, p_2pt)
        return game_summary(*res)
    out["games"] = {}
    matchups = [("coach_avg", "coach_avg"), ("plain_avg", "coach_avg")]
    for t in ["avg", "top5", "bot5"]:
        matchups.append((f"plain_{t}", "plain_avg"))
        matchups.append((f"plain_{t}", "coach_avg"))
        for h in ["kicker", "rb_opt", "rb_pess"]:
            matchups.append((f"{h}_{t}", "plain_avg"))
            matchups.append((f"{h}_{t}", f"opp_vs_{h}_{t}"))
        matchups.append((f"kicker_{t}", f"rb_opt_{t}"))
        matchups.append((f"kicker_{t}", f"rb_pess_{t}"))
    for i, (a, b) in enumerate(matchups):
        r = run_games(a, b, 1000 + i)
        out["games"][f"{a} vs {b}"] = r
        log("games", a, "vs", b, json.dumps(r))
    # sensitivity: the RB team snaps its carries at an up-tempo 25 seconds instead of 39
    out["games_rb_uptempo"] = {}
    j = 0
    for t in ["avg", "top5", "bot5"]:
        for h in ["rb_opt", "rb_pess"]:
            for a, b in [(f"{h}_{t}", f"opp_vs_{h}_{t}"), (f"kicker_{t}", f"{h}_{t}")]:
                r = run_games(a, b, 5000 + j, G_fast)
                j += 1
                out["games_rb_uptempo"][f"{a} vs {b}"] = r
                log("uptempo", a, "vs", b, json.dumps(r))
    out["real"]["snaps_per_team_game_excl_kneel_spike"] = round(
        float((~s.play_type.isin(["qb_kneel", "qb_spike"])).sum()) / pbp.game_id.nunique() / 2, 1)
    out["real"]["drives_per_team_game"] = round(len(drives) / pbp.game_id.nunique() / 2, 2)

    with open(out_path, "w") as f:
        json.dump(out, f, indent=1)
    log("wrote", out_path)


if __name__ == "__main__":
    n_games = int(sys.argv[3]) if len(sys.argv) > 3 else 100000
    n_drives = int(sys.argv[4]) if len(sys.argv) > 4 else 400000
    main(sys.argv[1], sys.argv[2], n_games, n_drives)
