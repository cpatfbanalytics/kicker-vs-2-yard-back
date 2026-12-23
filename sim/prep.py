"""Turn play-by-play into the arrays the simulator samples from.

Everything here is a plain transformation of real plays: each sampled "play"
is a real snap, stored as its net field-position change (penalties included),
whether it produced a first down by penalty, and how it ended.
"""
import numpy as np
import pandas as pd

YMAX = 30
ZONE_EDGES = np.array([2, 5, 9, 14, 20, 30, 45, 60, 75, 90, 99])
N_ZONE, N_YB, N_DG = 11, 13, 3
YC_OF_YB = np.array([0, 0, 1, 1, 1, 2, 2, 2, 2, 3, 4, 4, 4])
BZ_OF_ZONE = np.array([0, 0, 0, 1, 1, 2, 2, 2, 2, 2, 2])

SCRIM_TYPES = ["pass", "run", "no_play", "punt", "field_goal", "qb_kneel", "qb_spike"]


def zone_of(x):
    return np.searchsorted(ZONE_EDGES, x)


def yb_of(y):
    y = np.asarray(y)
    return np.where(y <= 10, y - 1, np.where(y <= 13, 10, np.where(y <= 17, 11, 12)))


def dg_of(d):
    d = np.asarray(d)
    return np.where(d >= 3, 2, d - 1)


def scrimmage_table(pbp):
    """One row per snap, with what the next snap of the same game looked like."""
    s = pbp[pbp.down.notna() & pbp.posteam.notna() & pbp.yardline_100.notna()
            & pbp.play_type.isin(SCRIM_TYPES)].copy()
    for c in ["interception", "fumble_lost", "touchdown", "safety", "first_down",
              "first_down_penalty", "penalty", "yards_gained", "qb_kneel", "qb_spike"]:
        s[c] = s[c].fillna(0)
    g = s.groupby("game_id", sort=False)
    for c in ["posteam", "down", "yardline_100", "fixed_drive",
              "game_seconds_remaining", "game_half"]:
        s["n_" + c] = g[c].shift(-1)
    s["x"] = s.yardline_100.astype(int)
    s["d"] = s.down.astype(int)
    s["y"] = s.ydstogo.astype(int).clip(1, None)
    same_half = s.n_game_half == s.game_half
    same_drive = (s.n_posteam == s.posteam) & (s.n_fixed_drive == s.fixed_drive) & same_half
    deftd = (s.touchdown == 1) & (s.td_team == s.defteam)
    offtd = (s.touchdown == 1) & (s.td_team == s.posteam)
    turnover = ((s.interception == 1) | (s.fumble_lost == 1)) & ~deftd & ~offtd
    safety = (s.safety == 1) & ~deftd & ~offtd

    kind = np.zeros(len(s), dtype=np.int8)
    kind[turnover.values] = 2
    kind[safety.values] = 4
    kind[deftd.values] = 3
    s["kind"] = kind

    net = np.where(offtd, s.x, np.where(same_drive, s.x - s.n_yardline_100, s.yards_gained))
    s["net"] = pd.Series(net, index=s.index).fillna(0).astype(int)
    # a first down the yardage did not earn (penalty or a spot the rounding hides);
    # a replayed 1st down after a penalty is NOT a fresh first down
    got_first = (s.first_down == 1) | (s.first_down_penalty == 1)
    pen_first = got_first & (s.net < s.y)
    s["pen"] = (pen_first & (kind == 0) & ~offtd.values).astype(np.int8)
    adv = np.where(same_drive & ~got_first, (s.n_down - s.down).clip(0, 1), 1)
    s["adv"] = pd.Series(adv, index=s.index).fillna(1).astype(np.int8)
    to_ok = (s.n_posteam == s.defteam) & same_half
    s["to"] = np.where(to_ok, s.x - (100 - s.n_yardline_100), np.nan)
    dt = np.where(same_half, s.game_seconds_remaining - s.n_game_seconds_remaining,
                  s.half_seconds_remaining)
    s["dt"] = pd.Series(dt, index=s.index).fillna(0).clip(0, 45).astype(int)
    s["np_flag"] = (s.play_type == "no_play").astype(np.int8)
    s["offtd"] = offtd.astype(np.int8)
    s["same_drive"] = same_drive
    s["neutral"] = (s.half_seconds_remaining > 120) & (s.wp.isna() | s.wp.between(0.05, 0.95))
    return s


def play_pool_rows(s):
    """Snaps the simulator may sample as a normal offensive play."""
    is_play = s.play_type.isin(["pass", "run"]) | (
        (s.play_type == "no_play") & (s.penalty == 1) & (s.d <= 3))
    ok = is_play & s.neutral & ~((s.kind == 2) & s.to.isna())
    r = s[ok].copy()
    r["to"] = r.to.fillna(0).astype(int)
    r["dg"] = dg_of(r.d.values)
    r["yb"] = yb_of(r.y.values)
    r["zone"] = zone_of(r.x.values)
    return r


class Store:
    """Global outcome arrays shared by every pool."""

    def __init__(self):
        self.cols = {k: [] for k in ["net", "pen", "adv", "kind", "to", "dt", "np_flag"]}
        self.start, self.size, self.n = [], [], 0

    def add(self, df):
        for k in self.cols:
            self.cols[k].append(df[k].values.astype(np.int32))
        self.start.append(self.n)
        self.size.append(len(df))
        self.n += len(df)
        return len(self.start) - 1

    def arrays(self):
        out = {k: np.concatenate(v) for k, v in self.cols.items()}
        out["start"] = np.array(self.start, dtype=np.int64)
        out["size"] = np.array(self.size, dtype=np.int64)
        return out


def build_fine_pools(rows, store, min_n):
    """Map each (down group, distance bin, field zone) to a pool of real plays.

    Thin cells fall back to wider field zones, then wider distance bins.
    """
    rows = rows.reset_index(drop=True)
    rows["yc"] = YC_OF_YB[rows.yb.values]
    rows["bz"] = BZ_OF_ZONE[rows.zone.values]
    groups = []
    for cols in [["dg", "yb", "zone"], ["dg", "yb", "bz"], ["dg", "yc", "bz"], ["dg", "bz"]]:
        groups.append({tuple(int(v) for v in k): idx
                       for k, idx in rows.groupby(cols).indices.items()})
    groups.append({(int(k),): idx for k, idx in rows.groupby("dg").indices.items()})
    fine = np.zeros((N_DG, N_YB, N_ZONE), dtype=np.int32)
    made, level_used = {}, np.zeros(5, dtype=int)
    for a in range(N_DG):
        for b in range(N_YB):
            for c in range(N_ZONE):
                proj = [(a, b, c), (a, b, BZ_OF_ZONE[c]), (a, YC_OF_YB[b], BZ_OF_ZONE[c]),
                        (a, BZ_OF_ZONE[c]), (a,)]
                for lv, key in enumerate(proj):
                    idx = groups[lv].get(key)
                    if idx is not None and (len(idx) >= min_n or lv == 4):
                        if (lv, key) not in made:
                            made[(lv, key)] = store.add(rows.iloc[idx])
                        fine[a, b, c] = made[(lv, key)]
                        level_used[lv] += 1
                        break
    return fine, level_used


def poolmaps(fine):
    """Per-state pool lookup. 'std' samples plays from the same down and distance.

    'pess' treats every non-RB snap as a 3rd down whose distance is the yardage
    the offense must gain on this snap to stay on schedule with the 2-yard back.
    """
    std = np.zeros((5, YMAX + 1, 100), dtype=np.int32)
    pess = np.zeros((5, YMAX + 1, 100), dtype=np.int32)
    for d in range(1, 5):
        for y in range(1, YMAX + 1):
            need = y - 2 * (4 - d)
            yy = need if need >= 1 else y
            for x in range(1, 100):
                z = int(zone_of(x))
                std[d, y, x] = fine[int(dg_of(d)), int(yb_of(y)), z]
                pess[d, y, x] = fine[2, int(yb_of(yy)), z]
    return std, pess


def punt_pool(s):
    p = s[s.play_type == "punt"].copy()
    deftd = p.kind == 3
    ok = deftd | p.to.notna()
    p = p[ok].copy()
    p["to"] = p.to.fillna(0).astype(int)
    p["pz"] = ((p.x - 30) // 10).clip(0, 6)
    p = p.sort_values("pz", kind="stable")
    start = np.zeros(7, dtype=np.int64)
    size = np.zeros(7, dtype=np.int64)
    for z in range(7):
        m = (p.pz == z).values
        size[z] = m.sum()
        start[z] = np.argmax(m) if m.any() else 0
    for z in range(7):
        if size[z] < 30:
            src = z + 1 if z < 6 else z - 1
            start[z], size[z] = start[src], size[src]
    return {"start": start, "size": size,
            "to": p.to.values.astype(np.int32),
            "kind": p.kind.values.astype(np.int32),
            "dt": p.dt.values.clip(0, 20).astype(np.int32)}, len(p)


def fg_curve(s):
    f = s[(s.play_type == "field_goal") & s.field_goal_result.notna()]
    x = f.x.values.astype(float)
    made = (f.field_goal_result == "made").values.astype(float)
    X = np.column_stack([np.ones_like(x), x / 50.0, (x / 50.0) ** 2])
    w = np.zeros(3)
    for _ in range(50):
        p = 1 / (1 + np.exp(-X @ w))
        grad = X.T @ (made - p)
        H = (X * (p * (1 - p))[:, None]).T @ X
        w += np.linalg.solve(H + 1e-9 * np.eye(3), grad)
    xs = np.arange(100, dtype=float)
    Xs = np.column_stack([np.ones_like(xs), xs / 50.0, (xs / 50.0) ** 2])
    p = 1 / (1 + np.exp(-Xs @ w))
    emp = f.assign(made=made, bin=(f.x // 5) * 5).groupby("bin").made.agg(["mean", "size"])
    # beyond a 62-yard attempt the fitted curve runs above the few real kicks, so use those directly
    p[45:50] = emp.loc[45, "mean"] if 45 in emp.index else 0.0
    p[50:53] = emp.loc[50, "mean"] if 50 in emp.index else 0.0
    p[xs > 52] = 0.0
    return p, emp, len(f)


def kickoff_starts(pbp, s):
    k = pbp[(pbp.play_type == "kickoff") & pbp.posteam.notna()][
        ["game_id", "posteam", "game_half", "touchdown"]].copy()
    k["is_kick"] = 1
    t = s[["game_id", "posteam", "game_half", "x"]].copy()
    t["is_kick"] = 0
    both = pd.concat([k, t]).sort_index()
    g = both.groupby("game_id", sort=False)
    for c in ["posteam", "game_half", "x", "is_kick"]:
        both["n_" + c] = g[c].shift(-1)
    kk = both[(both.is_kick == 1) & (both.n_is_kick == 0) & (both.n_posteam == both.posteam)
              & (both.n_game_half == both.game_half) & (both.touchdown.fillna(0) == 0)]
    return kk.n_x.values.astype(np.int32)


def ep_curve(rows):
    f = rows[(rows.d == 1) & ((rows.y == 10) | (rows.y == rows.x)) & rows.ep.notna()
             & (rows.np_flag == 0)]
    m = f.groupby("x").ep.agg(["mean", "size"])
    coef = np.polyfit(m.index.values, m["mean"].values, 3, w=np.sqrt(m["size"].values))
    E = np.zeros(100)
    E[1:] = np.polyval(coef, np.arange(1, 100))
    return E, m


def coach_fourth_down(s):
    """How often real coaches go, kick or punt on 4th down, by distance and spot."""
    f = s[(s.d == 4) & s.neutral & s.play_type.isin(["pass", "run", "punt", "field_goal"])].copy()
    f["yb4"] = np.select([f.y == 1, f.y == 2, f.y == 3, f.y <= 5, f.y <= 9], [0, 1, 2, 3, 4], 5)
    f["xb"] = (f.x - 1) // 5
    f["go"] = f.play_type.isin(["pass", "run"]).astype(float)
    f["fg"] = (f.play_type == "field_goal").astype(float)
    cell = f.groupby(["yb4", "xb"])[["go", "fg"]].agg(["mean", "size"])
    col = f.groupby("xb")[["go", "fg"]].mean()
    go = np.zeros((6, 100))
    fg = np.zeros((6, 100))
    for yb4 in range(6):
        for x in range(1, 100):
            xb = (x - 1) // 5
            if (yb4, xb) in cell.index and cell.loc[(yb4, xb), ("go", "size")] >= 20:
                go[yb4, x] = cell.loc[(yb4, xb), ("go", "mean")]
                fg[yb4, x] = cell.loc[(yb4, xb), ("fg", "mean")]
            elif xb in col.index:
                go[yb4, x], fg[yb4, x] = col.loc[xb, "go"], col.loc[xb, "fg"]
    return go, fg, len(f)


def pat_rates(pbp):
    xp = pbp[pbp.extra_point_result.notna()]
    tp = pbp[pbp.two_point_conv_result.notna()]
    p_xp = float((xp.extra_point_result == "good").mean())
    p_2 = float((tp.two_point_conv_result == "success").mean())
    pat_mean = ((xp.extra_point_result == "good").sum() + 2 * (tp.two_point_conv_result == "success").sum()) / (len(xp) + len(tp))
    return p_xp, p_2, float(pat_mean), len(xp), len(tp)


def offense_tiers(pbp, n=5):
    f = pbp[pbp.play_type.isin(["pass", "run"]) & pbp.epa.notna() & pbp.posteam.notna()]
    t = f.groupby(["season", "posteam"]).epa.mean().reset_index()
    t["rk"] = t.groupby("season").epa.rank(ascending=False, method="first")
    t["nteams"] = t.groupby("season").posteam.transform("size")
    top = set(map(tuple, t[t.rk <= n][["season", "posteam"]].values))
    bot = set(map(tuple, t[t.rk > t.nteams - n][["season", "posteam"]].values))
    return top, bot, t


def real_drives(s, pat_mean):
    g = s.groupby(["game_id", "fixed_drive"], sort=False)
    d = g.agg(result=("fixed_drive_result", "first"), qtr=("qtr", "first"),
              x0=("x", "first"), hsr0=("half_seconds_remaining", "first"),
              season=("season", "first"), posteam=("posteam", "first")).reset_index()
    d = d[d.result.notna()].copy()
    d["pts"] = np.select([d.result == "Touchdown", d.result == "Field goal"], [6 + pat_mean, 3.0], 0.0)
    return d


def rb_carry_rows(pbp, s):
    """Real carries by running backs, to be floored at 2 yards by the simulator.

    A player-season counts as a running back with at least 20 non-scramble
    carries, fewer than 10 pass attempts, and more carries than targets.
    """
    runs = pbp[(pbp.play_type == "run") & (pbp.qb_scramble.fillna(0) == 0)
               & pbp.rusher_player_id.notna()]
    car = runs.groupby(["season", "rusher_player_id"]).size().rename("car")
    pa = pbp[pbp.play_type == "pass"].groupby(["season", "passer_player_id"]).size().rename("pa")
    tg = pbp[(pbp.play_type == "pass") & pbp.receiver_player_id.notna()].groupby(
        ["season", "receiver_player_id"]).size().rename("tg")
    pa.index.names = tg.index.names = ["season", "rusher_player_id"]
    t = pd.concat([car, pa, tg], axis=1).fillna(0)
    t["is_rb"] = (t.car >= 20) & (t.pa < 10) & (t.car > t.tg)
    r = s[(s.play_type == "run") & (s.qb_scramble.fillna(0) == 0) & s.rusher_player_id.notna()
          & s.neutral & ~((s.kind == 2) & s.to.isna())]
    r = r.join(t.is_rb, on=["season", "rusher_player_id"])
    r = r[r.is_rb.fillna(False).astype(bool)].copy()
    r["net"] = np.where(r.offtd == 1, r.x, r.yards_gained).astype(int)
    r["pen"] = 0
    r["adv"] = 1
    r["np_flag"] = 0
    r["to"] = r.to.fillna(0).astype(int)
    r["dg"] = dg_of(r.d.values)
    r["yb"] = yb_of(r.y.values)
    r["zone"] = zone_of(r.x.values)
    return r


def rb_poolmaps(rb_rows, store, min_n=100):
    """'norm' draws his carry from RB runs at the same down and distance.

    'stack' draws every carry from 3rd/4th and 1-2, where defenses load up to stop the run.
    """
    fine_norm, _ = build_fine_pools(rb_rows, store, min_n)
    norm, _ = poolmaps(fine_norm)
    short = rb_rows[(rb_rows.d >= 3) & (rb_rows.y <= 2)].copy()
    short["yb"] = 0
    fine_stack, _ = build_fine_pools(short, store, min_n)
    stack = np.zeros((5, YMAX + 1, 100), dtype=np.int32)
    for x in range(1, 100):
        stack[1:, 1:, x] = fine_stack[2, 0, int(zone_of(x))]
    return norm, stack, len(short)
