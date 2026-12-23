"""Inputs for the exact game solver.

Every action a team can take is stored as a probability distribution over
"atoms": distinct real outcomes (net yards, penalty first down, turnover spot,
clock behaviour) with the share of real plays that produced each one.

Offensive plays are split by what the defense showed: defenders in the box
(6 or fewer, 7, 8 or more), from the nflverse participation data.
"""
import numpy as np
import pandas as pd

import prep

YCAP = 30
NS = 4 * YCAP * 99
MIN_POOL = 100
MIN_AVAIL = 75
K_GOOD, K_MISS = 5, 6
# When True, outcomes also keep what the real play was, so simulated games can describe it:
# 1 complete pass, 2 incomplete pass, 3 sack, 4 scramble, 5 interception, 6 fumble lost, 7 run, 8 penalty.
DETAIL = False


def sidx(d, y, x):
    return ((d - 1) * YCAP + (min(y, YCAP) - 1)) * 99 + (x - 1)


class AtomStore:
    FIELDS = ["w", "net", "pen", "adv", "kind", "clock", "to", "npf", "det"]

    def __init__(self):
        self.parts, self.st, self.n, self.total = [], [], [], 0

    def add(self, atoms):
        assert abs(atoms["w"].sum() - 1.0) < 1e-9, atoms["w"].sum()
        self.parts.append(atoms)
        self.st.append(self.total)
        self.n.append(len(atoms["w"]))
        self.total += len(atoms["w"])
        return len(self.st) - 1

    def arrays(self):
        out = {}
        for f in self.FIELDS:
            dt = np.float64 if f == "w" else np.int32
            out[f] = np.concatenate([p[f] for p in self.parts]).astype(dt)
        out["st"] = np.array(self.st, dtype=np.int64)
        out["n"] = np.array(self.n, dtype=np.int64)
        return out


def hist(df, floor2=False):
    """Collapse real plays into weighted atoms."""
    kind = df.kind.values.astype(np.int64).copy()
    net = df.net.values.astype(np.int64).copy()
    pen = df.pen.values.astype(np.int64).copy()
    adv = df.adv.values.astype(np.int64).copy()
    clock = df.clock.values.astype(np.int64).copy()
    to = np.nan_to_num(df.to.values.astype(float)).astype(np.int64)
    npf = df.np_flag.values.astype(np.int64).copy()
    det = (df.det.values.astype(np.int64).copy() if (DETAIL and "det" in df.columns)
           else np.zeros(len(df), dtype=np.int64))
    if floor2:
        real = npf == 0
        kind[real & (kind == 4)] = 0
        low = real & (kind == 0) & (net < 2)
        net[low] = 2
        pen[low] = 0
    net = np.clip(net, -40, 99)
    to = np.clip(np.round(to / 3.0).astype(np.int64) * 3, -99, 99)
    t = kind == 2
    dead = (kind == 3) | (kind == 4)
    to[~t] = 0
    for arr, val in ((net, 0), (pen, 0), (adv, 1), (clock, 0), (npf, 0)):
        arr[t | dead] = val
    key = ((((((kind * 200 + (net + 50)) * 2 + pen) * 2 + adv) * 3 + clock) * 300 + (to + 150)) * 2 + npf) * 9 + det
    uniq, cnt = np.unique(key, return_counts=True)
    det_u = uniq % 9
    uniq = uniq // 9
    npf_u = uniq % 2
    r = uniq // 2
    to_u = r % 300 - 150
    r //= 300
    clock_u = r % 3
    r //= 3
    adv_u = r % 2
    r //= 2
    pen_u = r % 2
    r //= 2
    net_u = r % 200 - 50
    kind_u = r // 200
    return {"w": cnt / cnt.sum(), "net": net_u, "pen": pen_u, "adv": adv_u, "kind": kind_u,
            "clock": clock_u, "to": to_u, "npf": npf_u, "det": det_u}


def mix(parts):
    """Weighted mixture of atom sets: [(weight, atoms), ...]."""
    out = {}
    for f in AtomStore.FIELDS:
        if f == "w":
            out[f] = np.concatenate([wt * a["w"] for wt, a in parts])
        else:
            out[f] = np.concatenate([a[f] for wt, a in parts])
    return out


def single(net=0, pen=0, adv=1, kind=0, clock=1, to=0, npf=0, det=0):
    return {"w": np.array([1.0]), "net": np.array([net]), "pen": np.array([pen]), "adv": np.array([adv]),
            "kind": np.array([kind]), "clock": np.array([clock]), "to": np.array([to]), "npf": np.array([npf]),
            "det": np.array([det])}


def table(pbp, part):
    s = prep.scrimmage_table(pbp)
    s = s.join(part.set_index(["game_id", "play_id"])[["defenders_in_box"]], on=["game_id", "play_id"])
    s["box"] = np.select([s.defenders_in_box <= 6, s.defenders_in_box == 7, s.defenders_in_box >= 8],
                         [0, 1, 2], -1)
    s["ptype"] = np.select([s["pass"] == 1, s["rush"] == 1], [0, 1], -1)
    s["clock"] = np.where((s.play_type == "no_play") | (s.incomplete_pass == 1), 0,
                          np.where(s.out_of_bounds == 1, 2, 1))
    s["det"] = np.select(
        [s.play_type == "no_play", s.interception == 1, s.fumble_lost == 1, s.sack == 1, s.qb_scramble == 1,
         s.complete_pass == 1, s.incomplete_pass == 1, s["rush"] == 1],
        [8, 5, 6, 3, 4, 1, 2, 7], 0)
    return s


def fine_pools(rows, store, make_atoms, min_n=MIN_POOL):
    """Pool id for each (down group, distance bin, field zone), widening thin cells."""
    rows = rows.reset_index(drop=True)
    rows["yc"] = prep.YC_OF_YB[rows.yb.values]
    rows["bz"] = prep.BZ_OF_ZONE[rows.zone.values]
    groups = []
    for cols in [["dg", "yb", "zone"], ["dg", "yb", "bz"], ["dg", "yc", "bz"], ["dg", "bz"]]:
        groups.append({tuple(int(v) for v in k): idx for k, idx in rows.groupby(cols).indices.items()})
    groups.append({(int(k),): idx for k, idx in rows.groupby("dg").indices.items()})
    fine = np.full((3, prep.N_YB, prep.N_ZONE), -1, dtype=np.int32)
    made = {}
    for a in range(3):
        for b in range(prep.N_YB):
            for c in range(prep.N_ZONE):
                bz, yc = int(prep.BZ_OF_ZONE[c]), int(prep.YC_OF_YB[b])
                proj = [(a, b, c), (a, b, bz), (a, yc, bz), (a, bz), (a,)]
                for lv, key in enumerate(proj):
                    idx = groups[lv].get(key)
                    if idx is not None and (len(idx) >= min_n or lv == 4):
                        if (lv, key) not in made:
                            made[(lv, key)] = store.add(make_atoms(rows.iloc[idx], a))
                        fine[a, b, c] = made[(lv, key)]
                        break
    return fine


def build(pbp, part, block_mode="held", detail=False):
    """block_mode: 'held' keeps long-kick block risk at the longest real attempt's level,
    'trend' extends the fitted rise with distance, 'none' removes blocks.
    detail=True keeps each outcome's real play result; win probabilities are unchanged by it."""
    global DETAIL
    DETAIL = bool(detail)
    info = {}
    s = table(pbp, part)
    base = s[s.neutral & ~((s.kind == 2) & s.to.isna())
             & (s.play_type.isin(["pass", "run"])
                | ((s.play_type == "no_play") & (s.penalty == 1) & (s.d <= 3)))].copy()
    base["dg"] = prep.dg_of(base.d.values)
    base["yb"] = prep.yb_of(base.y.values)
    base["zone"] = prep.zone_of(base.x.values)
    base["yc"] = prep.YC_OF_YB[base.yb.values]
    base["bz"] = prep.BZ_OF_ZONE[base.zone.values]

    untyped = base[base.ptype == -1]
    typed = base[(base.ptype >= 0) & (base.box >= 0)]
    run_pen = base[(base.ptype == 1) & (base.play_type == "no_play")]
    f0 = np.array([len(untyped[untyped.dg == g]) / max(1, len(base[base.dg == g])) for g in range(3)])
    n_run = np.array([len(base[(base.ptype == 1) & (base.dg == g)]) for g in range(3)])
    fR = np.array([len(run_pen[run_pen.dg == g]) / max(1, n_run[g]) for g in range(3)])
    h_untyped = [hist(untyped[untyped.dg == g]) for g in range(3)]
    h_runpen = [hist(run_pen[run_pen.dg == g]) for g in range(3)]
    info["presnap_penalty_rate_by_down_group"] = f0.round(4).tolist()
    info["run_play_penalty_rate_by_down_group"] = fR.round(4).tolist()

    store = AtomStore()

    def with_presnap(atoms, g):
        return mix([(1 - f0[g], atoms), (f0[g], h_untyped[g])])

    # ordinary passes and runs, by box
    fine = np.zeros((2, 3, 3, prep.N_YB, prep.N_ZONE), dtype=np.int32)
    for T in range(2):
        for b in range(3):
            rows = typed[(typed.ptype == T) & (typed.box == b)]
            fine[T, b] = fine_pools(rows, store, lambda df, g: with_presnap(hist(df), g))

    # the special back with a 2-yard floor: real RB runs by box, floored, plus normal penalties
    rb_all = prep.rb_carry_rows(pbp, s)
    rb = rb_all[rb_all.box >= 0]
    fine_rbf = np.zeros((3, 3, prep.N_YB, prep.N_ZONE), dtype=np.int32)
    for b in range(3):
        fine_rbf[b] = fine_pools(
            rb[rb.box == b], store,
            lambda df, g: with_presnap(mix([(1 - fR[g], hist(df, floor2=True)), (fR[g], h_runpen[g])]), g))
    # the special back who gains exactly 2: the carry itself, plus normal penalties
    pool_rbx = [store.add(with_presnap(mix([(1 - fR[g], single(net=2, clock=1)), (fR[g], h_runpen[g])]), g))
                for g in range(3)]
    yg = rb.yards_gained
    info["rb_carries"] = {"n": int(len(rb)), "mean_real": round(float(yg.mean()), 2),
                          "mean_floored": round(float(np.maximum(yg, 2).mean()), 2),
                          "by_box_floored_mean": [round(float(np.maximum(rb[rb.box == b].yards_gained, 2).mean()), 2)
                                                  for b in range(3)],
                          "by_box_n": [int((rb.box == b).sum()) for b in range(3)]}

    # which boxes a defense may choose: only ones real defenses used enough to measure
    cnt = typed.groupby(["ptype", "box", "dg", "yc", "bz"]).size()
    tot = typed.groupby(["dg", "yc", "bz", "box"]).size()

    # kicks
    fgr = s[(s.play_type == "field_goal") & s.field_goal_result.notna()].copy()
    dist = fgr.x.values + 18.0
    blocked = (fgr.field_goal_result == "blocked").values.astype(float)
    X = np.column_stack([np.ones(len(fgr)), (dist - 40) / 10])
    w = np.zeros(2)
    for _ in range(60):
        p = 1 / (1 + np.exp(-X @ w))
        w += np.linalg.solve((X * (p * (1 - p))[:, None]).T @ X, X.T @ (blocked - p))
    xs = np.arange(100)
    pb = 1 / (1 + np.exp(-(w[0] + w[1] * (xs + 18.0 - 40) / 10)))
    longest = float(dist.max())
    if block_mode == "held":
        pb = np.minimum(pb, 1 / (1 + np.exp(-(w[0] + w[1] * (longest - 40) / 10))))
    elif block_mode == "none":
        pb = np.zeros(100)
    unb = fgr[fgr.field_goal_result != "blocked"]
    ux = unb.x.values.astype(float)
    made = (unb.field_goal_result == "made").values.astype(float)
    Xa = np.column_stack([np.ones(len(unb)), ux / 50, (ux / 50) ** 2])
    wa = np.zeros(3)
    for _ in range(60):
        p = 1 / (1 + np.exp(-Xa @ wa))
        wa += np.linalg.solve((Xa * (p * (1 - p))[:, None]).T @ Xa + 1e-9 * np.eye(3), Xa.T @ (made - p))
    acc = 1 / (1 + np.exp(-(np.column_stack([np.ones(100), xs / 50, (xs / 50) ** 2]) @ wa)))
    emp = unb.assign(made=made, bin=(unb.x // 5) * 5).groupby("bin").made.mean()
    acc[45:50] = emp.get(45, 0.0)
    acc[50:53] = emp.get(50, 0.0)
    max_x_normal = int(fgr.x.max())
    bl = fgr[fgr.field_goal_result == "blocked"]
    p_btd = float((bl.kind == 3).mean())
    bto = bl[bl.kind != 3].to.fillna(-8).values
    bl_rows = pd.DataFrame({"kind": 2, "net": 0, "pen": 0, "adv": 1, "clock": 0, "to": bto, "np_flag": 0})
    h_block = mix([(p_btd, single(kind=3, clock=0)), (1 - p_btd, hist(bl_rows))])
    fgpool = np.full((2, 100), -1, dtype=np.int32)
    for kt in range(2):
        for x in range(1, 100):
            if kt == 0 and x > max_x_normal:
                continue
            good = (1 - pb[x]) * (acc[x] if kt == 0 else 1.0)
            miss = 1 - pb[x] - good
            parts = [(good, single(kind=K_GOOD, clock=0))]
            if miss > 1e-12:
                parts.append((miss, single(kind=K_MISS, clock=0)))
            if pb[x] > 1e-12:
                parts.append((pb[x], h_block))
            tw = sum(p_ for p_, _ in parts)
            fgpool[kt, x] = store.add(mix([(p_ / tw, a) for p_, a in parts]))
    xp = pbp[pbp.extra_point_result.notna()]
    tp = pbp[pbp.two_point_conv_result.notna()]
    p_xp_normal = float((xp.extra_point_result == "good").mean())
    p_xp_block = float((xp.extra_point_result == "blocked").mean()) if block_mode != "none" else 0.0
    p_2pt = float((tp.two_point_conv_result == "success").mean())
    info["kicks"] = {
        "fg_attempts": int(len(fgr)), "fg_blocked": int(blocked.sum()),
        "block_prob_by_distance": {str(d): round(float(pb[d - 18]), 4) for d in (25, 35, 45, 55, 65, 75, 90, 110)},
        "longest_real_attempt": longest, "blocked_fg_returned_for_td_share": round(p_btd, 3),
        "normal_make_prob_unblocked": {str(d): round(float(acc[d - 18]), 3) for d in (25, 35, 45, 55, 62)},
        "xp_good_normal": round(p_xp_normal, 4), "xp_blocked": round(p_xp_block, 4),
        "two_point_rate": round(p_2pt, 4), "block_mode": block_mode,
    }

    # punts by field zone (blocked punts are in here as very short punts)
    pu = s[s.play_type == "punt"].copy()
    pu = pu[(pu.kind == 3) | pu.to.notna()]
    pu["pz"] = ((pu.x - 30) // 10).clip(0, 6)
    pu["pen"], pu["adv"], pu["clock"], pu["det"] = 0, 1, 0, 0
    pu["kind"] = np.where(pu.kind == 3, 3, 2)
    pz_pool = []
    for z in range(7):
        sub = pu[pu.pz == z]
        if len(sub) < 30:
            sub = pu[pu.pz == (z + 1 if z < 6 else z - 1)]
        pz_pool.append(store.add(hist(sub)))
    puntpool = np.array([pz_pool[min(max((x - 30) // 10, 0), 6)] for x in range(100)], dtype=np.int32)
    kneelpool = store.add(single(net=-1, clock=1))

    # kickoffs
    kick_z = prep.kickoff_starts(pbp, s)
    pk = np.bincount(kick_z, minlength=100).astype(float)
    pk /= pk.sum()
    ko = pbp[(pbp.play_type == "kickoff") & pbp.posteam.notna()]
    p_ktd = float(((ko.touchdown == 1) & (ko.td_team == ko.posteam)).mean())
    info["kickoffs"] = {"n": int(len(ko)), "return_td_rate": round(p_ktd, 4),
                        "mean_start_own_yardline": round(100 - float(kick_z.mean()), 1)}

    # two-point try for the special backs: 2 yards unless a penalty intervenes
    goal = base[(base.dg == 2) & (base.y == base.x) & base.x.between(6, 12) & (base.play_type != "no_play")]
    p_long = float((goal.net >= goal.x).mean())
    pen_mass = f0[0] + (1 - f0[0]) * fR[0]
    hp = mix([(f0[0] / pen_mass, h_untyped[0]), ((1 - f0[0]) * fR[0] / pen_mass, h_runpen[0])])
    helped = float(hp["w"][(hp["net"] > 0) | (hp["pen"] == 1)].sum())
    p2_rb = (1 - pen_mass) + pen_mass * (helped + (1 - helped) * p_long)
    info["two_point_special_back"] = round(p2_rb, 4)

    # real drives that began in the 1st or 3rd quarter, for checking the model
    pat_mean = ((xp.extra_point_result == "good").sum() + 2 * (tp.two_point_conv_result == "success").sum()) / (len(xp) + len(tp))
    drv = prep.real_drives(s, pat_mean)
    q13 = drv[drv.qtr.isin([1, 3])]
    start_hist = np.bincount(q13.x0.values.astype(int), minlength=100).astype(float)
    start_hist /= start_hist.sum()
    info["real_drives_q1_q3"] = {"n": int(len(q13)), "points_per_drive": round(float(q13.pts.mean()), 3),
                                 "td_pct": round(100 * float((q13.result == "Touchdown").mean()), 1),
                                 "fg_pct": round(100 * float((q13.result == "Field goal").mean()), 1),
                                 "points_after_td": round(float(pat_mean), 3)}

    # per-state lookup tables
    sd = np.zeros(NS, dtype=np.int32)
    sy = np.zeros(NS, dtype=np.int32)
    sx = np.zeros(NS, dtype=np.int32)
    rp_pass = np.zeros((3, NS), dtype=np.int32)
    rp_run = np.zeros((3, NS), dtype=np.int32)
    rp_rbf = np.zeros((3, NS), dtype=np.int32)
    rp_rbx = np.zeros((3, NS), dtype=np.int32)
    avail = np.zeros((3, NS), dtype=np.int8)
    beh_joint = np.zeros((2, 3, NS))
    beh_go = np.zeros(NS)
    beh_fg = np.zeros(NS)
    coach_go, coach_fg, _ = prep.coach_fourth_down(s)
    jcnt = typed.groupby(["dg", "yc", "bz", "ptype", "box"]).size()
    for d in range(1, 5):
        for y in range(1, YCAP + 1):
            g, yb = int(prep.dg_of(d)), int(prep.yb_of(y))
            yc = int(prep.YC_OF_YB[yb])
            yb4 = 0 if y == 1 else 1 if y == 2 else 2 if y == 3 else 3 if y <= 5 else 4 if y <= 9 else 5
            for x in range(1, 100):
                st = sidx(d, y, x)
                z = int(prep.zone_of(x))
                bz = int(prep.BZ_OF_ZONE[z])
                sd[st], sy[st], sx[st] = d, y, x
                tots = np.zeros(3)
                for b in range(3):
                    rp_pass[b, st] = fine[0, b, g, yb, z]
                    rp_run[b, st] = fine[1, b, g, yb, z]
                    rp_rbf[b, st] = fine_rbf[b, g, yb, z]
                    rp_rbx[b, st] = pool_rbx[g]
                    n_p = cnt.get((0, b, g, yc, bz), 0)
                    n_r = cnt.get((1, b, g, yc, bz), 0)
                    tots[b] = tot.get((g, yc, bz, b), 0)
                    avail[b, st] = 1 if (n_p >= MIN_AVAIL and n_r >= MIN_AVAIL) else 0
                if avail[:, st].sum() == 0:
                    avail[int(np.argmax(tots)), st] = 1
                jj = np.array([[jcnt.get((g, yc, bz, T, b), 0) for b in range(3)] for T in range(2)], dtype=float)
                beh_joint[:, :, st] = jj / jj.sum() if jj.sum() > 0 else 1.0 / 6
                if d == 4:
                    beh_go[st], beh_fg[st] = coach_go[yb4, x], coach_fg[yb4, x]
    assert (rp_pass >= 0).all() and (rp_run >= 0).all() and (rp_rbf >= 0).all()
    A = store.arrays()
    info["atoms"] = {"pools": int(len(A["st"])), "atoms": int(len(A["w"])),
                     "median_atoms_per_play_pool": int(np.median(A["n"][np.unique(rp_pass)])),
                     "max_atoms": int(A["n"].max())}
    reach = sy <= sx
    info["defense_boxes_available_share_of_states"] = [round(float(avail[b][reach].mean()), 3) for b in range(3)]
    info["plays"] = {"typed_with_box": int(len(typed)), "passes": int((typed.ptype == 0).sum()),
                     "runs": int((typed.ptype == 1).sum()), "presnap_penalties": int(len(untyped))}
    return {
        "A": A, "sd": sd, "sy": sy, "sx": sx, "rp_pass": rp_pass, "rp_run": rp_run, "rp_rbf": rp_rbf,
        "rp_rbx": rp_rbx, "avail": avail, "fgpool": fgpool, "puntpool": puntpool, "kneelpool": int(kneelpool),
        "pk": pk, "p_ktd": p_ktd, "p_xp_normal": p_xp_normal, "p_xp_perfect": 1.0 - p_xp_block,
        "p_2pt": p_2pt, "p2_rb": p2_rb, "beh_joint": beh_joint, "start_hist": start_hist,
        "beh_go": beh_go, "beh_fg": beh_fg, "info": info, "table": s,
    }
