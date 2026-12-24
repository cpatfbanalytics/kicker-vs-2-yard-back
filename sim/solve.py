"""Drive the exact solver: overtime, second half, first half, coin toss."""
import time
import numpy as np

import game
from game import NS, sidx

ALL16 = [(a, b) for a in range(4) for b in range(4)]
KST = np.array([sidx(1, min(10, max(z, 1)), max(z, 1)) for z in range(100)])


class Cfg:
    def __init__(self, tick=5, smax=35, timeouts=True, window_sec=180):
        self.tick = tick
        self.T = 1800 // tick
        self.WIN = window_sec // tick
        self.T2W = 120 // tick
        self.OOB1 = 120 // tick
        self.OOB2 = 300 // tick
        self.run_lo = max(1, int(round(15 / tick)))
        self.run_hi = max(self.run_lo, int(round(45 / tick)))
        self.beh_c = max(1, int(round(35 / tick)))
        self.T_OT = 600 // tick
        self.NSC = 2 * smax + 1
        self.SC0 = smax
        self.timeouts = timeouts


def team_arrays(Mdl, types, C):
    """types: two of 'plain', 'kicker', 'rbx' (exactly 2 yards), 'rbf' (2-yard floor),
    'rbx_no2' (the exactly-2 back, who may not be used on two-point tries)."""
    nrows = np.zeros(2, dtype=np.int64)
    rowpool = np.zeros((2, 3, 3, NS), dtype=np.int32)
    fgpool = np.zeros((2, 100), dtype=np.int32)
    pxp = np.zeros(2)
    p2 = np.zeros(2)
    inc_row = np.zeros((2, 3, C))
    inc_fg = np.zeros((2, C))
    inc_oth = np.zeros((2, C))
    for o, ty in enumerate(types):
        rowpool[o, 0] = Mdl["rp_pass"]
        rowpool[o, 1] = Mdl["rp_run"]
        nrows[o] = 2
        if ty in ("rbx", "rbx_no2"):
            rowpool[o, 2] = Mdl["rp_rbx"]
            nrows[o] = 3
        elif ty == "rbf":
            rowpool[o, 2] = Mdl["rp_rbf"]
            nrows[o] = 3
        fgpool[o] = Mdl["fgpool"][1 if ty == "kicker" else 0]
        pxp[o] = Mdl["p_xp_perfect"] if ty == "kicker" else Mdl["p_xp_normal"]
        p2[o] = Mdl["p2_rb"] if ty in ("rbx", "rbf") else Mdl["p_2pt"]
        if C >= 6:
            inc_row[o, :, 5] = 1.0
            inc_fg[o, 5] = 1.0
            inc_oth[o, 5] = 1.0
            if ty == "kicker":
                inc_fg[o, 3 + o] = 1.0
            if ty in ("rbx", "rbx_no2", "rbf"):
                inc_row[o, 2, 3 + o] = 1.0
    return {"nrows": nrows, "rowpool": rowpool, "fgpool": fgpool, "pxp": pxp, "p2": p2,
            "inc_row": inc_row, "inc_fg": inc_fg, "inc_oth": inc_oth, "types": types}


def _kernel(Vout, E, do, oob, mode, C, NSC, Mdl, TA, inc=None, pol=None):
    A = Mdl["A"]
    if inc is None:
        inc = (TA["inc_row"], TA["inc_fg"], TA["inc_oth"])
    if pol is None:
        save, pa, pp, pq = 0, np.zeros((1, 1, 1), np.int8), np.zeros((1, 1, 1, 1), np.float32), np.zeros((1, 1, 1, 1), np.float32)
    else:
        save, (pa, pp, pq) = 1, pol
    game.kernel(Vout, E, do, oob, mode, C, NSC,
                TA["nrows"], TA["rowpool"], TA["fgpool"], Mdl["puntpool"], Mdl["kneelpool"], Mdl["avail"],
                inc[0], inc[1], inc[2], Mdl["beh_joint"], Mdl["beh_go"], Mdl["beh_fg"],
                Mdl["sd"], Mdl["sy"], Mdl["sx"],
                A["w"], A["net"], A["pen"], A["adv"], A["kind"], A["clock"], A["to"], A["npf"], A["st"], A["n"],
                save, pa, pp, pq)


def solve_ot(Mdl, TA, cfg, kmode=0):
    """Overtime: each side gets a possession, then next score wins; a tie after 10 minutes is half a win."""
    T, lo, hi = cfg.T_OT, cfg.run_lo, cfg.run_hi
    pk = Mdl["pk"]
    pxp, p2 = TA["pxp"], TA["p2"]
    inc0 = (np.zeros((2, 3, 1)), np.zeros((2, 1)), np.zeros((2, 1)))
    both = np.array([1, 1], dtype=np.int8)

    def views(E, CN):
        o1 = 2 * NS * CN
        o2 = 4 * NS * CN
        o3 = o2 + 200 * CN
        return (E[:o1].reshape(2, NS, CN), E[o1:o2].reshape(2, NS, CN), E[o2:o3].reshape(2, 100, CN),
                E[o3:o3 + 2 * CN].reshape(2, CN), E[o3 + 2 * CN:o3 + 4 * CN].reshape(2, CN),
                E[o3 + 4 * CN:o3 + 6 * CN].reshape(2, CN), E[o3 + 6 * CN:o3 + 8 * CN].reshape(2, CN))

    def cont(V, t, o):
        c = np.stack([V[max(t - k, 0)][o] for k in range(lo, hi + 1)])
        return c.max(axis=0) if o == 0 else c.min(axis=0)

    # sudden death
    V3 = np.zeros((T + 1, 2, NS, 1), dtype=np.float32)
    V3[0] = 0.5
    E = np.zeros(game.esize(1), dtype=np.float32)
    run, stop, chg, td, fg, dtd, saf = views(E, 1)
    for t in range(1, T + 1):
        for o in range(2):
            run[o] = cont(V3, t, o)
            stop[o] = V3[t - 1][o]
            chg[o] = V3[t - 1][1 - o][KST]
        td[0] = fg[0] = 1.0
        td[1] = fg[1] = 0.0
        dtd[0] = saf[0] = 0.0
        dtd[1] = saf[1] = 1.0
        _kernel(V3[t].reshape(-1), E, both, t <= cfg.T2W, kmode, 1, 1, Mdl, TA, inc=inc0)
    K3 = np.array([[float((pk * V3[t][r][KST, 0]).sum()) for r in range(2)] for t in range(T + 1)])

    val_first = np.zeros(2)
    for F in range(2):
        G = 1 - F
        winF = 1.0 if F == 0 else 0.0
        winG = 1.0 - winF
        bestG = max if G == 0 else min
        bestF = max if F == 0 else min
        onlyG = np.array([1 if o == G else 0 for o in range(2)], dtype=np.int8)
        onlyF = np.array([1 if o == F else 0 for o in range(2)], dtype=np.int8)
        # second possession: G trails by 3, 6, 7 or 8
        V2 = np.zeros((T + 1, 2, NS, 4), dtype=np.float32)
        V2[0] = winF
        E4 = np.zeros(game.esize(4), dtype=np.float32)
        run, stop, chg, td, fg, dtd, saf = views(E4, 4)
        for t in range(1, T + 1):
            tie = K3[t - 1][F]
            run[G] = cont(V2, t, G)
            stop[G] = V2[t - 1][G]
            chg[G] = winF
            td[G] = [winG,
                     bestG(pxp[G] * winG + (1 - pxp[G]) * tie, p2[G] * winG + (1 - p2[G]) * tie),
                     bestG(pxp[G] * tie + (1 - pxp[G]) * winF, p2[G] * winG + (1 - p2[G]) * winF),
                     p2[G] * tie + (1 - p2[G]) * winF]
            fg[G] = [tie, winF, winF, winF]
            dtd[G] = winF
            saf[G] = winF
            _kernel(V2[t].reshape(-1), E4, onlyG, t <= cfg.T2W, kmode, 1, 4, Mdl, TA, inc=inc0)
        K2 = np.array([[float((pk * V2[t][G][KST, m]).sum()) for m in range(4)] for t in range(T + 1)])
        # first possession
        V1 = np.zeros((T + 1, 2, NS, 1), dtype=np.float32)
        V1[0] = 0.5
        run, stop, chg, td, fg, dtd, saf = views(E, 1)
        for t in range(1, T + 1):
            run[F] = cont(V1, t, F)
            stop[F] = V1[t - 1][F]
            chg[F] = V3[t - 1][G][KST]
            td[F] = bestF(pxp[F] * K2[t - 1][2] + (1 - pxp[F]) * K2[t - 1][1],
                          p2[F] * K2[t - 1][3] + (1 - p2[F]) * K2[t - 1][1])
            fg[F] = K2[t - 1][0]
            dtd[F] = winG
            saf[F] = winG
            _kernel(V1[t].reshape(-1), E, onlyF, t <= cfg.T2W, kmode, 1, 1, Mdl, TA, inc=inc0)
        val_first[F] = float((pk * V1[T][F][KST, 0]).sum())
    return 0.5 * max(val_first) + 0.5 * min(val_first), val_first


def solve_half(Mdl, TA, cfg, term, half, C, mode, capture=False, log=None, kmode=None):
    NSC = cfg.NSC
    CN = C * NSC
    RBn = cfg.run_hi + 1
    if kmode is None:
        kmode = mode
    R = np.zeros((RBn, 4, 4, 2, NS, CN), dtype=np.float32)
    E = np.zeros(game.esize(CN), dtype=np.float32)
    both = np.array([1, 1], dtype=np.int8)
    pol = None
    if capture:
        pol = (np.zeros((2, NS, NSC), np.int8), np.zeros((2, NS, NSC, 3), np.float32),
               np.zeros((2, NS, NSC, 3), np.float32))
    t0 = time.time()
    for t in range(1, cfg.T + 1):
        in_win = bool(cfg.timeouts and mode == 0 and t <= cfg.WIN)
        oob = t <= (cfg.OOB1 if half == 1 else cfg.OOB2)
        for (a, b) in (ALL16 if in_win else [(3, 3)]):
            game.build_events(E, R, RBn, term, t, a, b, in_win, cfg.T2W, cfg.run_lo, cfg.run_hi, mode,
                              cfg.beh_c, C, NSC, Mdl["pk"], Mdl["p_ktd"], TA["pxp"], TA["p2"])
            cap = pol if (capture and t == cfg.T and (a, b) == (3, 3)) else None
            _kernel(R[t % RBn, a, b].reshape(-1), E, both, oob, kmode, C, NSC, Mdl, TA, pol=cap)
        if log and (t == cfg.WIN or t == cfg.T):
            log(f"   half {half}: tick {t}/{cfg.T} at {time.time() - t0:.0f}s")
    K = game.kick_value(R, RBn, term, cfg.T, 3, 3, C, NSC, Mdl["pk"], Mdl["p_ktd"], TA["pxp"], TA["p2"], mode)
    return K, pol


def solve_matchup(Mdl, types, cfg, C=1, mode=0, log=None, kmode=None):
    """Returns team A's win probability at kickoff and the other channels."""
    TA = team_arrays(Mdl, types, C)
    NSC, s0 = cfg.NSC, cfg.SC0
    CN = C * NSC
    v_ot, ot_first = (0.5, np.array([0.5, 0.5]))
    if kmode is None:
        kmode = mode
    if mode == 0:
        v_ot, ot_first = solve_ot(Mdl, TA, cfg, kmode)
    term2 = np.zeros(CN)
    for s in range(NSC):
        term2[s] = 1.0 if s > s0 else (0.0 if s < s0 else v_ot)
    K2, _ = solve_half(Mdl, TA, cfg, term2, 2, C, mode, log=log, kmode=kmode)
    KA, pol = solve_half(Mdl, TA, cfg, K2[1].copy(), 1, C, mode, capture=True, log=log, kmode=kmode)
    KB, _ = solve_half(Mdl, TA, cfg, K2[0].copy(), 1, C, mode, log=log, kmode=kmode)
    vecA = KA[0].reshape(C, NSC)[:, s0]
    vecB = KB[1].reshape(C, NSC)[:, s0]
    hi, lo = (vecA, vecB) if vecA[0] >= vecB[0] else (vecB, vecA)
    res = 0.5 * hi + 0.5 * lo
    out = {"types": list(types), "win_prob_A": float(res[0]),
           "win_prob_A_if_A_receives_first": float(vecA[0]), "win_prob_A_if_B_receives_first": float(vecB[0]),
           "overtime_win_prob_A": float(v_ot),
           "overtime_A_if_A_first": float(ot_first[0]), "overtime_A_if_B_first": float(ot_first[1])}
    if C >= 6:
        out.update({"points_A": float(res[1]), "points_B": float(res[2]),
                    "flagged_plays_A": float(res[3]), "flagged_plays_B": float(res[4]),
                    "snaps_total": float(res[5])})
    return out, pol, TA


def drive_check(Mdl, td_val, fg_val):
    """Clock-free value of a drive when both sides call plays at real-life rates."""
    TA = team_arrays(Mdl, ("plain", "plain"), 1)
    E = np.zeros(game.esize(1), dtype=np.float32)
    o1, o2 = 2 * NS, 4 * NS
    o3 = o2 + 200
    V = np.zeros(2 * NS, dtype=np.float32)
    only = np.array([1, 0], dtype=np.int8)
    for it in range(200):
        E[:] = 0.0
        E[:NS] = V[:NS]
        E[o1:o1 + NS] = V[:NS]
        E[o3] = td_val
        E[o3 + 2] = fg_val
        Vn = np.zeros(2 * NS, dtype=np.float32)
        _kernel(Vn, E, only, False, 1, 1, 1, Mdl, TA)
        diff = float(np.abs(Vn - V).max())
        V = Vn
        if diff < 1e-6:
            break
    starts = Mdl["start_hist"]
    return float(sum(starts[x] * V[sidx(1, min(10, x), x)] for x in range(1, 100)))
