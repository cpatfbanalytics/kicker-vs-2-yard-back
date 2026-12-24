"""Play out whole games, snap by snap, with both teams using the solved strategies.

Stage 1 solves the matchup once and keeps the win probability of every game
situation on disk. Stage 2 plays games forward: at each snap it works out both
teams' best choices from those saved values, draws the play and its real-life
outcome at random, and moves to the next situation.

Every game is played to the final whistle, but its box score is counted only up
to the point the game was decided: the last snap at which both teams still had
at least a 1 in 1,000 chance to win. After that point every call is worth the
same (or nearly), so what the simulator picks there says nothing about strategy.
The final-whistle numbers are kept next to the counted ones.

Usage:
  python3 simulate_games.py solve <cache_dir>
  python3 simulate_games.py run <cache_dir> <out_dir> [n_games] [seed]
"""
import os
import sys
import json
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import numpy as np
from numba import njit, prange

import game
import solve
from game import NS, sidx, solve_game
from run_optimal import get_model, log

TYPES = ("kicker", "rbx")          # team A is the perfect kicker, team B has the exactly-2 back
BLOCK = "none"
ST62 = int(sidx(1, 10, 62))
NF = 30                             # numbers kept per game
DECIDED = 0.001                     # a game is decided once one team's win probability is under this for good
NX = 2 * NF + 3                     # per game: the NF numbers up to the point it was decided, the same NF at the
                                    # final whistle, clock steps left when decided, recorded rows counted, spare
NR = 18                             # numbers kept per play when a game is recorded
MAXROWS = 700


def values_dir(cache):
    return f"{cache}/values_{BLOCK}_{TYPES[0]}_{TYPES[1]}"


# ---------------------------------------------------------------- stage 1: solve and keep every value

def half_with_values(M, TA, cfg, term, half, Vm, Vw):
    NSC = cfg.NSC
    RBn = cfg.run_hi + 1
    R = np.zeros((RBn, 4, 4, 2, NS, NSC), dtype=np.float32)
    E = np.zeros(game.esize(NSC), dtype=np.float32)
    both = np.array([1, 1], dtype=np.int8)
    for t in range(1, cfg.T + 1):
        in_win = t <= cfg.WIN
        oob = t <= (cfg.OOB1 if half == 1 else cfg.OOB2)
        for (a, b) in (solve.ALL16 if in_win else [(3, 3)]):
            game.build_events(E, R, RBn, term, t, a, b, in_win, cfg.T2W, cfg.run_lo, cfg.run_hi, 0,
                              cfg.beh_c, 1, NSC, M["pk"], M["p_ktd"], TA["pxp"], TA["p2"])
            solve._kernel(R[t % RBn, a, b].reshape(-1), E, both, oob, 0, 1, NSC, M, TA)
            if in_win:
                Vw[t, a, b] = R[t % RBn, a, b]
        Vm[t] = R[t % RBn, 3, 3]
    return game.kick_value(R, RBn, term, cfg.T, 3, 3, 1, NSC, M["pk"], M["p_ktd"], TA["pxp"], TA["p2"], 0)


def stage_solve(cache, tick=5, smax=28):
    cfg = solve.Cfg(tick=tick, smax=smax)
    M = get_model(cache, BLOCK, detail=True)
    TA = solve.team_arrays(M, TYPES, 1)
    NSC, s0 = cfg.NSC, cfg.SC0
    d = values_dir(cache)
    os.makedirs(d, exist_ok=True)
    Vm = np.lib.format.open_memmap(f"{d}/Vm.npy", mode="w+", dtype=np.float32, shape=(3, cfg.T + 1, 2, NS, NSC))
    Vw = np.lib.format.open_memmap(f"{d}/Vw.npy", mode="w+", dtype=np.float32,
                                   shape=(3, cfg.WIN + 1, 4, 4, 2, NS, NSC))
    v_ot, ot_first = solve.solve_ot(M, TA, cfg, 0)
    term = np.zeros((3, NSC))
    for s in range(NSC):
        term[0, s] = 1.0 if s > s0 else (0.0 if s < s0 else v_ot)
    K2 = half_with_values(M, TA, cfg, term[0].copy(), 2, Vm[0], Vw[0])
    log("second half solved")
    term[1] = K2[1]          # first half when A receives the opening kickoff: B receives after halftime
    term[2] = K2[0]
    KA = half_with_values(M, TA, cfg, term[1].copy(), 1, Vm[1], Vw[1])
    log("first half solved (A receives first)")
    KB = half_with_values(M, TA, cfg, term[2].copy(), 1, Vm[2], Vw[2])
    log("first half solved (B receives first)")
    Vm.flush()
    Vw.flush()
    np.save(f"{d}/term.npy", term)
    va, vb = float(KA[0][s0]), float(KB[1][s0])
    meta = {"types": list(TYPES), "block_mode": BLOCK, "tick_seconds": tick, "max_score_gap": smax,
            "overtime_value_A": float(v_ot), "start_value_A_receives_first": va, "start_value_B_receives_first": vb,
            "win_prob_A": 0.5 * max(va, vb) + 0.5 * min(va, vb)}
    json.dump(meta, open(f"{d}/meta.json", "w"), indent=1)
    log("values saved", json.dumps(meta))


# ---------------------------------------------------------------- stage 2: play games forward

@njit(inline="always")
def _cl(s, n):
    if s < 0:
        return 0
    if s >= n:
        return n - 1
    return s


@njit
def _val(C, hv, tp, a, b, o, st, s):
    """Team A's win probability at a snap: half-variant hv, tp clock steps left, timeouts a and b."""
    if tp <= 0:
        return C[2][hv, s]
    if tp <= C[23][1]:
        return C[1][hv, tp, a, b, o, st, s]
    return C[0][hv, tp, o, st, s]


@njit
def _tdv(C, u, Km, s):
    """Value after team u scores a touchdown, and whether it goes for two."""
    NSC = C[23][7]
    pxp, p2 = C[21], C[22]
    sg = 1 if u == 0 else -1
    recv = 1 - u
    s6 = _cl(s + sg * 6, NSC)
    s7 = _cl(s + sg * 7, NSC)
    s8 = _cl(s + sg * 8, NSC)
    xp0 = pxp[u] * Km[recv, s7] + (1.0 - pxp[u]) * Km[recv, s6]
    tp0 = p2[u] * Km[recv, s8] + (1.0 - p2[u]) * Km[recv, s6]
    if sg * tp0 > sg * xp0 + 1e-13:
        return tp0, True
    return xp0, False


@njit
def _kick_tables(C, hv, tp, a, b, K0, K):
    """Value of receiving a kickoff, for each receiving team and score: K0 without and K with return touchdowns."""
    NSC = C[23][7]
    pk = C[20]
    pktd = C[24]
    for r in range(2):
        for s in range(NSC):
            K0[r, s] = 0.0
        for z in range(1, 100):
            if pk[z] > 0.0:
                st = sidx(1, min(10, z), z)
                for s in range(NSC):
                    K0[r, s] += pk[z] * _val(C, hv, tp, a, b, r, st, s)
    for r in range(2):
        for s in range(NSC):
            K[r, s] = (1.0 - pktd) * K0[r, s] + pktd * _tdv(C, r, K0, s)[0]


@njit
def _resolve(C, i, d, y, x, oob):
    """What one real outcome leads to. Returns (event, index, net yards).
    Events: 0 next snap with clock stopped, 1 next snap with clock running, 2 other team takes over,
    3 offensive touchdown, 4 field goal good, 5 defensive touchdown, 6 safety."""
    k = C[14][i]
    if k == 3:
        return 5, 0, 0
    if k == 4:
        return 6, 0, 0
    if k == 5:
        return 4, 0, 0
    if k == 6:
        sp = x + 8
        if sp < 20:
            sp = 20
        if sp > 99:
            sp = 99
        return 2, 100 - sp, 0
    if k == 2:
        sp = x - C[16][i]
        if sp <= 0:
            sp = 20
        elif sp > 99:
            sp = 99
        return 2, 100 - sp, 0
    net = C[11][i]
    if net >= x:
        return 3, 0, x
    nx = x - net
    if nx >= 100:
        if C[17][i] == 1:
            nx = x + (100 - x) // 2
            net = x - nx
        else:
            return 6, 0, net
    if net >= y or C[12][i] == 1:
        ns = sidx(1, min(10, nx), nx)
    else:
        nd = d + C[13][i]
        if nd > 4:
            return 2, 100 - nx, net
        ns = sidx(nd, y - net, nx)
    cl = C[15][i]
    if cl == 0 or (cl == 2 and oob):
        return 0, ns, net
    return 1, ns, net


@njit
def _run_choice(C, hv, t, a, b, o, ns, s):
    """After an in-bounds play: the offense picks its tempo, then either side may call a timeout."""
    I = C[23]
    WIN, T2W, run_lo, run_hi = I[1], I[2], I[5], I[6]
    sg = 1.0 if o == 0 else -1.0
    tp1 = t - 1
    bv = -1e300
    rtp = 0
    for c in range(run_lo, run_hi + 1):
        tp = t - c
        if tp1 >= T2W and tp < T2W:
            tp = T2W
        if tp < 0:
            tp = 0
        v = sg * _val(C, hv, tp, a, b, o, ns, s)
        if v > bv + 1e-13:
            bv = v
            rtp = tp
    ra, rb, called = a, b, 0
    if t <= WIN:
        toff = a if o == 0 else b
        tdef = b if o == 0 else a
        if tdef > 0:
            ad = a if o == 0 else a - 1
            bd = b - 1 if o == 0 else b
            v = sg * _val(C, hv, tp1, ad, bd, o, ns, s)
            if v < bv - 1e-13:
                bv, ra, rb, rtp, called = v, ad, bd, tp1, 1
        if toff > 0:
            ao = a - 1 if o == 0 else a
            bo = b if o == 0 else b - 1
            v = sg * _val(C, hv, tp1, ao, bo, o, ns, s)
            if v > bv + 1e-13:
                bv, ra, rb, rtp, called = v, ao, bo, tp1, 2
    return sg * bv, rtp, ra, rb, called


@njit
def _event_value(C, et, idx, o, s, hv, t, a, b, K):
    NSC = C[23][7]
    sg = 1 if o == 0 else -1
    tp1 = t - 1
    if et == 0:
        return _val(C, hv, tp1, a, b, o, idx, s)
    if et == 1:
        return _run_choice(C, hv, t, a, b, o, idx, s)[0]
    if et == 2:
        return _val(C, hv, tp1, a, b, 1 - o, sidx(1, min(10, idx), idx), s)
    if et == 3:
        return _tdv(C, o, K, s)[0]
    if et == 4:
        return K[1 - o, _cl(s + sg * 3, NSC)]
    if et == 5:
        return _tdv(C, 1 - o, K, s)[0]
    return _val(C, hv, tp1, a, b, 1 - o, ST62, _cl(s - sg * 2, NSC))


@njit
def _pool_value(C, pid, o, d, y, x, s, hv, t, a, b, oob, K):
    tot = 0.0
    st0 = C[18][pid]
    for i in range(st0, st0 + C[19][pid]):
        et, idx, net = _resolve(C, i, d, y, x, oob)
        tot += C[10][i] * _event_value(C, et, idx, o, s, hv, t, a, b, K)
    return tot


@njit
def _draw(probs, n):
    u = np.random.random()
    tot = 0.0
    for i in range(n):
        tot += probs[i]
    acc = 0.0
    for i in range(n):
        acc += probs[i] / tot
        if u < acc:
            return i
    for i in range(n - 1, -1, -1):
        if probs[i] > 0.0:
            return i
    return 0


@njit
def _draw_atom(C, pid):
    st0, n = C[18][pid], C[19][pid]
    w = C[10]
    tot = 0.0
    for i in range(st0, st0 + n):
        tot += w[i]
    u = np.random.random() * tot
    acc = 0.0
    for i in range(st0, st0 + n):
        acc += w[i]
        if u < acc:
            return i
    return st0 + n - 1


@njit
def _draw_start(C):
    pk = C[20]
    tot = 0.0
    for z in range(1, 100):
        tot += pk[z]
    u = np.random.random() * tot
    acc = 0.0
    for z in range(1, 100):
        acc += pk[z]
        if u < acc:
            return z
    return 75


@njit
def play_game(C, seed, record, rec, wps, out):
    """One game. out[:NF] gets the totals up to the point the game was decided, out[NF:2*NF] the totals at the
    final whistle, out[2*NF] the clock steps left in the game when it was decided (0 if it went to the last snap)
    and out[2*NF+1] how many recorded rows are counted. If record, rec[] gets one row per play."""
    np.random.seed(seed)
    I = C[23]
    T, WIN, OOB1, OOB2, NSC, SC0, kneelpool = I[0], I[1], I[3], I[4], I[7], I[8], I[9]
    rowpool, fgpool, puntpool, avail, sd, sy, sx = C[3], C[4], C[5], C[6], C[7], C[8], C[9]
    pxp, p2, pktd = C[21], C[22], C[24]
    K0 = np.zeros((2, NSC))
    K = np.zeros((2, NSC))
    amat = np.zeros((3, 3))
    p = np.zeros(3)
    q = np.zeros(3)
    bl = np.zeros(3, dtype=np.int64)
    for j in range(NX):
        out[j] = 0
    pts = np.zeros(2, dtype=np.int64)
    nrow = 0
    snap = np.zeros(NF, dtype=np.int64)     # the totals as of the last snap where the result was still open
    snap_left = 0
    snap_rows = 0
    had_live = False
    yt = 10                             # true distance to the line to gain; the solver's own states cap it at 15

    # coin toss: the winner picks whichever opening arrangement is better for it
    _kick_tables(C, 1, T, 3, 3, K0, K)
    va = K[0, SC0]
    _kick_tables(C, 2, T, 3, 3, K0, K)
    vb = K[1, SC0]
    a_wins_toss = np.random.random() < 0.5
    a_first = (va >= vb) if a_wins_toss else (va < vb)
    first = 0 if a_first else 1
    out[26] = first

    lead_prev = 0
    for half in (1, 2):
        hv = (1 if first == 0 else 2) if half == 1 else 0
        t, a, b = T, 3, 3
        recv = first if half == 1 else 1 - first
        st = 0
        o = recv
        pending_kick = True
        new_drive = True
        while True:
            s = _cl(pts[0] - pts[1] + SC0, NSC)
            if pending_kick:
                # kickoff to recv at the current clock; a return touchdown is possible
                _kick_tables(C, hv, t, a, b, K0, K)
                ret = np.random.random() < pktd
                if ret:
                    use2 = _tdv(C, recv, K0, s)[1]
                    pts[recv] += 6
                    out[2 + recv] += 1
                    good = np.random.random() < (p2[recv] if use2 else pxp[recv])
                    if use2:
                        out[20 + recv] += 1
                    if good:
                        pts[recv] += 2 if use2 else 1
                        if use2:
                            out[22 + recv] += 1
                    recv = 1 - recv
                z = _draw_start(C)
                if record and nrow < MAXROWS:
                    rec[nrow, 0] = 1
                    rec[nrow, 1] = half
                    rec[nrow, 2] = t
                    rec[nrow, 3] = recv
                    rec[nrow, 6] = z
                    rec[nrow, 11] = 1 if ret else 0
                    rec[nrow, 12] = pts[0]
                    rec[nrow, 13] = pts[1]
                    rec[nrow, 15] = t
                    wps[nrow] = _val(C, hv, t, a, b, recv, sidx(1, min(10, z), z), _cl(pts[0] - pts[1] + SC0, NSC))
                    nrow += 1
                o = recv
                st = sidx(1, min(10, z), z)
                yt = min(10, z)
                pending_kick = False
                new_drive = True
                continue
            if t <= 0:
                break
            if new_drive:
                out[24 + o] += 1
                new_drive = False
            d, y, x = sd[st], sy[st], sx[st]
            sg = 1.0 if o == 0 else -1.0
            oob = t <= (OOB1 if half == 1 else OOB2)
            _kick_tables(C, hv, t - 1, a, b, K0, K)

            # both sides' best choices at this snap
            nr = I[10 + o]
            nb = 0
            for bb in range(3):
                if avail[bb, st] == 1:
                    bl[nb] = bb
                    nb += 1
            for r in range(nr):
                lastpid = -1
                lastj = -1
                for j in range(nb):
                    pid = rowpool[o, r, bl[j], st]
                    if pid == lastpid:
                        amat[r, j] = amat[r, lastj]
                    else:
                        amat[r, j] = sg * _pool_value(C, pid, o, d, y, x, s, hv, t, a, b, oob, K)
                        lastpid = pid
                        lastj = j
            bestv = solve_game(amat, nr, nb, p, q)
            best = 0
            fgp = fgpool[o, x]
            if fgp >= 0:
                v = sg * _pool_value(C, fgp, o, d, y, x, s, hv, t, a, b, oob, K)
                if v > bestv + 1e-13:
                    best, bestv = 1, v
            if d == 4:
                v = sg * _pool_value(C, puntpool[x], o, d, y, x, s, hv, t, a, b, oob, K)
                if v > bestv + 1e-13:
                    best, bestv = 2, v
            if d < 4 and x < 99:
                v = sg * _pool_value(C, kneelpool, o, d, y, x, s, hv, t, a, b, oob, K)
                if v > bestv + 1e-13:
                    best, bestv = 3, v
            wp_here = sg * bestv

            row, box = -1, -1
            if best == 0:
                row = _draw(p, nr)
                box = bl[_draw(q, nb)]
                pid = rowpool[o, row, box, st]
                act = row                      # 0 pass, 1 run, 2 special-back carry
            elif best == 1:
                pid = fgp
                act = 3
            elif best == 2:
                pid = puntpool[x]
                act = 4
            else:
                pid = kneelpool
                act = 5
            i = _draw_atom(C, pid)
            et, idx, net = _resolve(C, i, d, yt, x, oob)

            out[8 + o] += 1
            if act == 0:
                out[12 + o] += 1
            elif act == 1:
                out[14 + o] += 1
            elif act == 2:
                out[10 + o] += 1
            elif act == 3:
                out[6 + o] += 1
            elif act == 4:
                out[16 + o] += 1
            if d == 4 and act <= 2:
                out[28 + o] += 1

            t_next, a_next, b_next, called = t - 1, a, b, 0
            conv, conv_good = 0, 0
            o_next, st_next = o, st
            yt_next = yt
            if et == 0 or et == 1:
                yt_next = sy[idx] if (net >= yt or C[12][i] == 1) else yt - net
            elif et == 2:
                yt_next = min(10, idx)
            elif et == 6:
                yt_next = 10
            if et == 0:
                st_next = idx
            elif et == 1:
                _, t_next, a_next, b_next, called = _run_choice(C, hv, t, a, b, o, idx, s)
                st_next = idx
            elif et == 2:
                o_next = 1 - o
                st_next = sidx(1, min(10, idx), idx)
                new_drive = True
                if C[14][i] == 2 and act <= 2:
                    out[18 + o] += 1
            elif et == 3 or et == 5:
                u = o if et == 3 else 1 - o
                use2 = _tdv(C, u, K, s)[1]
                pts[u] += 6
                out[2 + u] += 1
                good = np.random.random() < (p2[u] if use2 else pxp[u])
                conv = 2 if use2 else 1
                if use2:
                    out[20 + u] += 1
                if good:
                    conv_good = 1
                    pts[u] += 2 if use2 else 1
                    if use2:
                        out[22 + u] += 1
                if et == 5:
                    out[18 + o] += 1
                recv = 1 - u
                pending_kick = True
            elif et == 4:
                pts[o] += 3
                out[4 + o] += 1
                recv = 1 - o
                pending_kick = True
            else:
                pts[1 - o] += 2
                o_next = 1 - o
                st_next = ST62
                new_drive = True

            if record and nrow < MAXROWS:
                rec[nrow, 0] = 0
                rec[nrow, 1] = half
                rec[nrow, 2] = t
                rec[nrow, 3] = o
                rec[nrow, 4] = d
                rec[nrow, 5] = yt
                rec[nrow, 6] = x
                rec[nrow, 7] = act
                rec[nrow, 8] = box
                rec[nrow, 9] = et
                rec[nrow, 10] = net
                rec[nrow, 11] = idx if et == 2 else conv * 10 + conv_good
                rec[nrow, 12] = pts[0]
                rec[nrow, 13] = pts[1]
                rec[nrow, 14] = C[17][i] + 2 * C[12][i] + 4 * called + 16 * (1 if (C[14][i] == 2 and act <= 2) else 0)
                rec[nrow, 15] = t_next
                rec[nrow, 16] = a_next * 4 + b_next
                rec[nrow, 17] = C[25][i]
                wps[nrow] = wp_here
                nrow += 1

            lead = 0
            if pts[0] > pts[1]:
                lead = 1
            elif pts[1] > pts[0]:
                lead = -1
            if lead != 0 and lead_prev != 0 and lead != lead_prev:
                out[27] += 1
            if lead != 0:
                lead_prev = lead

            if wp_here >= DECIDED and wp_here <= 1.0 - DECIDED:
                for j in range(NF):
                    snap[j] = out[j]
                snap[0] = pts[0]
                snap[1] = pts[1]
                snap_left = max(t_next, 0) + (T if half == 1 else 0)
                snap_rows = nrow
                had_live = True

            t, a, b = t_next, a_next, b_next
            o, st = o_next, st_next
            yt = yt_next
            if t <= 0 and not pending_kick:
                break
        if record and nrow < MAXROWS:
            rec[nrow, 0] = 3
            rec[nrow, 1] = half
            rec[nrow, 12] = pts[0]
            rec[nrow, 13] = pts[1]
            wps[nrow] = -1.0
            nrow += 1
    out[0] = pts[0]
    out[1] = pts[1]
    for j in range(NF):
        out[NF + j] = out[j]
    out[2 * NF + 1] = nrow
    # count the game only up to the point it was decided, as long as the score at that point shows the same result
    d_snap = snap[0] - snap[1]
    d_end = pts[0] - pts[1]
    same = (d_snap > 0 and d_end > 0) or (d_snap < 0 and d_end < 0) or (d_snap == 0 and d_end == 0)
    if had_live and same and snap_left > 0:
        for j in range(NF):
            out[j] = snap[j]
        out[2 * NF] = snap_left
        out[2 * NF + 1] = snap_rows
    return nrow


@njit(parallel=True)
def play_many(C, n, seed0, outs):
    for g in prange(n):
        rec = np.zeros((1, NR), dtype=np.int32)
        wps = np.zeros(1, dtype=np.float32)
        play_game(C, seed0 + g, False, rec, wps, outs[g])


def counted_rows(rec, out):
    """The recorded rows of a game up to the point it was decided."""
    return rec[:int(out[2 * NF + 1])]


FIELDS = ["points_A", "points_B", "td_A", "td_B", "fg_made_A", "fg_made_B", "fg_tried_A", "fg_tried_B",
          "snaps_A", "snaps_B", "special_carries_A", "special_carries_B", "passes_A", "passes_B",
          "runs_A", "runs_B", "punts_A", "punts_B", "turnovers_A", "turnovers_B", "two_point_tries_A",
          "two_point_tries_B", "two_point_made_A", "two_point_made_B", "drives_A", "drives_B",
          "first_to_receive", "lead_changes", "fourth_down_tries_A", "fourth_down_tries_B"]


def load_context(cache):
    d = values_dir(cache)
    meta = json.load(open(f"{d}/meta.json"))
    cfg = solve.Cfg(tick=meta["tick_seconds"], smax=meta["max_score_gap"])
    M = get_model(cache, BLOCK, detail=True)
    TA = solve.team_arrays(M, TYPES, 1)
    A = M["A"]
    Vm = np.load(f"{d}/Vm.npy", mmap_mode="r").view(np.ndarray)
    Vw = np.load(f"{d}/Vw.npy", mmap_mode="r").view(np.ndarray)
    term = np.load(f"{d}/term.npy")
    I = np.array([cfg.T, cfg.WIN, cfg.T2W, cfg.OOB1, cfg.OOB2, cfg.run_lo, cfg.run_hi, cfg.NSC, cfg.SC0,
                  int(M["kneelpool"]), int(TA["nrows"][0]), int(TA["nrows"][1])], dtype=np.int64)
    as_i = lambda v: np.ascontiguousarray(v).astype(np.int64)
    C = (Vm, Vw, term, as_i(TA["rowpool"]), as_i(TA["fgpool"]), as_i(M["puntpool"]), as_i(M["avail"]),
         as_i(M["sd"]), as_i(M["sy"]), as_i(M["sx"]), np.ascontiguousarray(A["w"]).astype(np.float64),
         as_i(A["net"]), as_i(A["pen"]), as_i(A["adv"]), as_i(A["kind"]), as_i(A["clock"]), as_i(A["to"]),
         as_i(A["npf"]), as_i(A["st"]), as_i(A["n"]), np.ascontiguousarray(M["pk"]).astype(np.float64),
         np.ascontiguousarray(TA["pxp"]).astype(np.float64), np.ascontiguousarray(TA["p2"]).astype(np.float64),
         I, float(M["p_ktd"]), as_i(A["det"]))
    return C, cfg, meta


def record_game(C, seed):
    rec = np.zeros((MAXROWS, NR), dtype=np.int32)
    wps = np.zeros(MAXROWS, dtype=np.float32)
    out = np.zeros(NX, dtype=np.int64)
    n = play_game(C, seed, True, rec, wps, out)
    return rec[:n], wps[:n], out


def stage_run(cache, out_dir, n, seed0):
    C, cfg, meta = load_context(cache)
    full = np.zeros((n, NX), dtype=np.int64)
    t0 = time.time()
    play_many(C, n, seed0, full)
    log(f"{n} games played in {time.time() - t0:.0f}s")
    os.makedirs(out_dir, exist_ok=True)
    outs = full[:, :NF]                       # counted: up to the point each game was decided
    whistle = full[:, NF:2 * NF]              # the same numbers at the final whistle
    left = full[:, 2 * NF] * meta["tick_seconds"]
    header = ",".join(["seed"] + FIELDS + ["seconds_left_when_decided"] + [f"whistle_{f}" for f in FIELDS])
    table = np.column_stack([seed0 + np.arange(n), outs, left, whistle])
    np.savetxt(f"{out_dir}/sim_games.csv", table, fmt="%d", delimiter=",", header=header, comments="")
    pa, pb = whistle[:, 0], whistle[:, 1]
    assert (np.sign(pa - pb) == np.sign(outs[:, 0] - outs[:, 1])).all(), "a counted score shows the wrong result"
    tied = pa == pb
    credit = np.where(pa > pb, 1.0, np.where(tied, meta["overtime_value_A"], 0.0))
    p = float(credit.mean())
    summary = {"games": n, "seed0": seed0, "solver_win_prob_A": meta["win_prob_A"],
               "simulated_win_prob_A": round(p, 4), "standard_error": round(float(credit.std() / np.sqrt(n)), 4),
               "A_wins_in_regulation": round(float((pa > pb).mean()), 4),
               "B_wins_in_regulation": round(float((pb > pa).mean()), 4),
               "tied_after_regulation": round(float(tied.mean()), 4),
               "counting_rule": f"each game's numbers are counted up to the last snap at which both teams had at least a "
                                f"{DECIDED:.1%} chance to win; the game is still played to the final whistle",
               "share_of_games_decided_before_the_last_snap": round(float((left > 0).mean()), 4),
               "median_seconds_left_when_decided": float(np.median(left[left > 0])),
               "share_of_games_with_a_lead_past_the_tracked_gap_when_decided":
                   round(float((np.abs(outs[:, 0] - outs[:, 1]) > meta["max_score_gap"]).mean()), 4),
               "share_of_drives_that_score": {t: round(float((outs[:, FIELDS.index(f"td_{t}")] + outs[:, FIELDS.index(f"fg_made_{t}")]).sum()
                                                             / outs[:, FIELDS.index(f"drives_{t}")].sum()), 4) for t in "AB"},
               "averages": {f: round(float(outs[:, j].mean()), 2) for j, f in enumerate(FIELDS)},
               "averages_at_final_whistle": {f: round(float(whistle[:, j].mean()), 2) for j, f in enumerate(FIELDS)}}
    # the typical game: decided in regulation, won by the more frequent winner, box score closest to the median game
    keys = ["points_A", "points_B", "td_A", "td_B", "fg_made_A", "fg_made_B", "special_carries_B", "drives_A", "drives_B"]
    cols = [FIELDS.index(k) for k in keys]
    X = outs[:, cols].astype(float)
    med = np.median(X, axis=0)
    sd = X.std(axis=0)
    sd[sd == 0] = 1.0
    dist = (((X - med) / sd) ** 2).sum(axis=1)
    b_more = (pb > pa).mean() >= (pa > pb).mean()
    ok = (pb > pa) if b_more else (pa > pb)
    dist[~ok] = np.inf
    g = int(np.argmin(dist))
    scores, counts = np.unique(outs[:, :2], axis=0, return_counts=True)
    top = int(np.argmax(counts))
    summary["most_common_final_score"] = {"A": int(scores[top][0]), "B": int(scores[top][1]),
                                          "share_of_games": round(float(counts[top] / n), 4)}
    summary["median_game"] = {k: float(m) for k, m in zip(keys, med)}
    summary["typical_game"] = {"seed": seed0 + g, "sim_number": g + 1,
                               "chosen_from": "games won in regulation by the team that wins more often",
                               "games_it_was_chosen_from": int(ok.sum()),
                               "box_score": {f: int(outs[g, j]) for j, f in enumerate(FIELDS)},
                               "seconds_left_when_decided": int(left[g]),
                               "score_at_final_whistle": {"A": int(pa[g]), "B": int(pb[g])}}
    # margins and close games, by winner
    for tag, won, diff in (("A", pa > pb, outs[:, 0] - outs[:, 1]), ("B", pb > pa, outs[:, 1] - outs[:, 0])):
        summary[f"when_{tag}_wins"] = {"average_margin": round(float(diff[won].mean()), 2),
                                        "median_margin": float(np.median(diff[won])),
                                        "share_won_by_8_or_fewer": round(float((diff[won] <= 8).mean()), 4),
                                        "average_margin_at_final_whistle": round(float(np.abs(pa - pb)[won].mean()), 2)}
    json.dump(summary, open(f"{out_dir}/sim_summary.json", "w"), indent=1)
    log(json.dumps(summary))
    rec, wps, out = record_game(C, seed0 + g)
    assert (out[:2 * NF + 1] == full[g, :2 * NF + 1]).all(), "replay of the typical game does not match"
    names = ["row_type", "half", "ticks_left", "offense", "down", "to_go", "yards_to_goal", "action", "box", "event",
             "net", "aux", "points_A", "points_B", "flags", "ticks_left_after", "timeouts_after", "detail"]
    plays = [dict({k: int(v) for k, v in zip(names, r)}, win_prob_A=round(float(w), 4)) for r, w in zip(rec, wps)]
    json.dump({"sim_number": g + 1, "of_games": n, "seed": seed0 + g, "tick_seconds": meta["tick_seconds"],
               "plays_counted": int(out[2 * NF + 1]), "seconds_left_when_decided": int(left[g]),
               "win_prob_A_before_kickoff": round(float(meta["start_value_A_receives_first"] if int(out[NF + 26]) == 0
                                                        else meta["start_value_B_receives_first"]), 4),
               "chosen_from": summary["typical_game"]["chosen_from"],
               "teams": {"A": "perfect kicker", "B": "exactly-2 back"},
               "legend": {"row_type": "0 snap, 1 kickoff, 3 end of half",
                          "action": "0 pass, 1 run, 2 exactly-2 back carry, 3 field goal try, 4 punt, 5 kneel",
                          "event": "0 next snap clock stopped, 1 next snap clock running, 2 other team takes over, "
                                   "3 touchdown, 4 field goal good, 5 defensive touchdown, 6 safety",
                          "flags": "1 no-play penalty, 2 first down by penalty, 4 defense timeout, 8 offense timeout, "
                                   "16 turnover",
                          "aux": "snap ending in a change of possession: new offense's yards to goal; touchdown: "
                                 "10 or 11 extra point missed or made, 20 or 21 two-point try failed or made; "
                                 "kickoff: 1 if the kick before it was returned for a touchdown",
                          "detail": "what the real play behind this outcome was: 1 complete pass, 2 incomplete pass, "
                                    "3 sack, 4 scramble, 5 interception, 6 fumble lost, 7 run, 8 penalty with no play",
                          "to_go": "true yards to the line to gain",
                          "win_prob_A": "perfect kicker's win probability before the play"},
               "plays": plays}, open(f"{out_dir}/typical_game.json", "w"), indent=0)
    log("typical game written:", g + 1, "of", n)


if __name__ == "__main__":
    if sys.argv[1] == "solve":
        stage_solve(sys.argv[2])
    else:
        stage_run(sys.argv[2], sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 10000,
                  int(sys.argv[5]) if len(sys.argv) > 5 else 1)
