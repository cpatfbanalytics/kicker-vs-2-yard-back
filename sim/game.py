"""Exact win-probability solver for one game between two teams.

State: half, clock tick, score difference, timeouts (late in each half),
possession, down, distance, yard line. Values are team A's win probability.

Each snap is a simultaneous-move game: the offense picks a play (pass, run,
special-back carry), the defense picks a box (light, standard, stacked), and
both use their best mixed strategy. The offense may instead kick, punt or
kneel, and chooses how much clock to run between snaps.

Channels carried through the same recursion: 0 win probability, 1 points A,
2 points B, 3 flagged plays by A, 4 flagged plays by B, 5 total snaps.
"""
import numpy as np
from numba import njit, prange

YCAP = 15
NS = 4 * YCAP * 99
SAFETY_Z = 62


@njit(inline="always")
def sidx(d, y, x):
    if y > YCAP:
        y = YCAP
    return ((d - 1) * YCAP + (y - 1)) * 99 + (x - 1)


@njit
def solve_game(a, m, k, p, q):
    """Value and optimal mixes of a small zero-sum game. Row player maximises."""
    for i in range(3):
        p[i] = 0.0
        q[i] = 0.0
    best_i = 0
    maximin = -1e300
    for i in range(m):
        rmin = a[i, 0]
        for j in range(1, k):
            if a[i, j] < rmin:
                rmin = a[i, j]
        if rmin > maximin:
            maximin = rmin
            best_i = i
    best_j = 0
    minimax = 1e300
    for j in range(k):
        cmax = a[0, j]
        for i in range(1, m):
            if a[i, j] > cmax:
                cmax = a[i, j]
        if cmax < minimax:
            minimax = cmax
            best_j = j
    if m == 1 or k == 1 or maximin >= minimax - 1e-13:
        p[best_i] = 1.0
        q[best_j] = 1.0
        return a[best_i, best_j]
    eps = 1e-10
    for i1 in range(m):
        for i2 in range(i1 + 1, m):
            for j1 in range(k):
                for j2 in range(j1 + 1, k):
                    a11 = a[i1, j1]
                    a12 = a[i1, j2]
                    a21 = a[i2, j1]
                    a22 = a[i2, j2]
                    D = a11 - a12 - a21 + a22
                    if abs(D) < 1e-15:
                        continue
                    pp = (a22 - a21) / D
                    qq = (a22 - a12) / D
                    if pp <= 0.0 or pp >= 1.0 or qq <= 0.0 or qq >= 1.0:
                        continue
                    v = (a11 * a22 - a12 * a21) / D
                    ok = True
                    for j in range(k):
                        if j != j1 and j != j2:
                            if pp * a[i1, j] + (1.0 - pp) * a[i2, j] < v - eps:
                                ok = False
                    for i in range(m):
                        if i != i1 and i != i2:
                            if qq * a[i, j1] + (1.0 - qq) * a[i, j2] > v + eps:
                                ok = False
                    if ok:
                        p[i1] = pp
                        p[i2] = 1.0 - pp
                        q[j1] = qq
                        q[j2] = 1.0 - qq
                        return v
    if m == 3 and k == 3:
        # full support: offense mix makes all three columns equal, and vice versa
        b00 = a[0, 0] - a[0, 1]
        b01 = a[1, 0] - a[1, 1]
        b02 = a[2, 0] - a[2, 1]
        b10 = a[0, 0] - a[0, 2]
        b11 = a[1, 0] - a[1, 2]
        b12 = a[2, 0] - a[2, 2]
        det = b00 * (b11 - b12) - b01 * (b10 - b12) + b02 * (b10 - b11)
        c00 = a[0, 0] - a[1, 0]
        c01 = a[0, 1] - a[1, 1]
        c02 = a[0, 2] - a[1, 2]
        c10 = a[0, 0] - a[2, 0]
        c11 = a[0, 1] - a[2, 1]
        c12 = a[0, 2] - a[2, 2]
        det2 = c00 * (c11 - c12) - c01 * (c10 - c12) + c02 * (c10 - c11)
        if abs(det) > 1e-18 and abs(det2) > 1e-18:
            p0 = (b01 * b12 - b02 * b11) / det
            p1 = (b02 * b10 - b00 * b12) / det
            p2 = (b00 * b11 - b01 * b10) / det
            q0 = (c01 * c12 - c02 * c11) / det2
            q1 = (c02 * c10 - c00 * c12) / det2
            q2 = (c00 * c11 - c01 * c10) / det2
            if p0 >= -eps and p1 >= -eps and p2 >= -eps and q0 >= -eps and q1 >= -eps and q2 >= -eps:
                p[0] = max(p0, 0.0)
                p[1] = max(p1, 0.0)
                p[2] = max(p2, 0.0)
                q[0] = max(q0, 0.0)
                q[1] = max(q1, 0.0)
                q[2] = max(q2, 0.0)
                sp = p[0] + p[1] + p[2]
                sq = q[0] + q[1] + q[2]
                for i in range(3):
                    p[i] /= sp
                    q[i] /= sq
                return p[0] * a[0, 0] + p[1] * a[1, 0] + p[2] * a[2, 0]
    p[best_i] = 1.0
    q[best_j] = 1.0
    return maximin


@njit(inline="always")
def _acc(out, pid, o, d, y, x, E, CN, oob_stops,
         at_w, at_net, at_pen, at_adv, at_kind, at_clock, at_to, at_np, pool_st, pool_n):
    """Expected continuation of one action: sum over its real outcomes."""
    OFF_STOP = 2 * NS * CN
    OFF_CHG = 4 * NS * CN
    OFF_TD = OFF_CHG + 200 * CN
    OFF_FG = OFF_TD + 2 * CN
    OFF_DTD = OFF_FG + 2 * CN
    OFF_SAF = OFF_DTD + 2 * CN
    st0 = pool_st[pid]
    for i in range(st0, st0 + pool_n[pid]):
        w = at_w[i]
        k = at_kind[i]
        base = 0
        if k == 3:
            base = OFF_DTD + o * CN
        elif k == 4:
            base = OFF_SAF + o * CN
        elif k == 5:
            base = OFF_FG + o * CN
        elif k == 6:
            s = x + 8
            if s < 20:
                s = 20
            if s > 99:
                s = 99
            base = OFF_CHG + (o * 100 + (100 - s)) * CN
        elif k == 2:
            s = x - at_to[i]
            if s <= 0:
                s = 20
            elif s > 99:
                s = 99
            base = OFF_CHG + (o * 100 + (100 - s)) * CN
        else:
            net = at_net[i]
            if net >= x:
                base = OFF_TD + o * CN
            else:
                nx = x - net
                dead = False
                if nx >= 100:
                    if at_np[i] == 1:
                        nx = x + (100 - x) // 2
                        net = x - nx
                    else:
                        dead = True
                if dead:
                    base = OFF_SAF + o * CN
                else:
                    ns = -1
                    if net >= y or at_pen[i] == 1:
                        ns = sidx(1, min(10, nx), nx)
                    else:
                        nd = d + at_adv[i]
                        if nd > 4:
                            base = OFF_CHG + (o * 100 + (100 - nx)) * CN
                        else:
                            ns = sidx(nd, y - net, nx)
                    if ns >= 0:
                        cl = at_clock[i]
                        if cl == 0 or (cl == 2 and oob_stops):
                            base = OFF_STOP + (o * NS + ns) * CN
                        else:
                            base = (o * NS + ns) * CN
        for j in range(CN):
            out[j] += w * E[base + j]


@njit(parallel=True)
def kernel(Vout, E, do_poss, oob_stops, mode, C, NSC,
           nrows, rowpool, fgpool, puntpool, kneelpool, avail,
           inc_row, inc_fg, inc_oth, beh_joint, beh_go, beh_fg,
           sd, sy, sx,
           at_w, at_net, at_pen, at_adv, at_kind, at_clock, at_to, at_np, pool_st, pool_n,
           save_pol, pol_act, pol_p, pol_q):
    """Solve every (possession, down, distance, yard line, score) at one clock tick."""
    CN = C * NSC
    for o in range(2):
        if do_poss[o] == 0:
            continue
        sgn = 1.0 if o == 0 else -1.0
        nr = nrows[o]
        for st in prange(NS):
            d = sd[st]
            y = sy[st]
            x = sx[st]
            if y > x:
                continue
            M = np.zeros((3, 3, CN))
            cvec = np.zeros((3, CN))
            chas = np.zeros(3, dtype=np.int8)
            for r in range(nr):
                lastpid = -1
                lastb = -1
                for b in range(3):
                    if avail[b, st] == 0 and mode == 0:
                        continue
                    pid = rowpool[o, r, b, st]
                    if pid == lastpid:
                        for j in range(CN):
                            M[r, b, j] = M[r, lastb, j]
                    else:
                        _acc(M[r, b], pid, o, d, y, x, E, CN, oob_stops,
                             at_w, at_net, at_pen, at_adv, at_kind, at_clock, at_to, at_np, pool_st, pool_n)
                        for c in range(1, C):
                            inc = inc_row[o, r, c]
                            if inc != 0.0:
                                for s in range(NSC):
                                    M[r, b, c * NSC + s] += inc
                        lastpid = pid
                        lastb = b
            pid = fgpool[o, x]
            if pid >= 0:
                _acc(cvec[0], pid, o, d, y, x, E, CN, oob_stops,
                     at_w, at_net, at_pen, at_adv, at_kind, at_clock, at_to, at_np, pool_st, pool_n)
                for c in range(1, C):
                    if inc_fg[o, c] != 0.0:
                        for s in range(NSC):
                            cvec[0, c * NSC + s] += inc_fg[o, c]
                chas[0] = 1
            if d == 4:
                _acc(cvec[1], puntpool[x], o, d, y, x, E, CN, oob_stops,
                     at_w, at_net, at_pen, at_adv, at_kind, at_clock, at_to, at_np, pool_st, pool_n)
                for c in range(1, C):
                    if inc_oth[o, c] != 0.0:
                        for s in range(NSC):
                            cvec[1, c * NSC + s] += inc_oth[o, c]
                chas[1] = 1
            if d < 4 and x < 99 and mode != 1:
                _acc(cvec[2], kneelpool, o, d, y, x, E, CN, oob_stops,
                     at_w, at_net, at_pen, at_adv, at_kind, at_clock, at_to, at_np, pool_st, pool_n)
                for c in range(1, C):
                    if inc_oth[o, c] != 0.0:
                        for s in range(NSC):
                            cvec[2, c * NSC + s] += inc_oth[o, c]
                chas[2] = 1
            nb = 0
            bl = np.zeros(3, dtype=np.int64)
            for b in range(3):
                if avail[b, st] == 1:
                    bl[nb] = b
                    nb += 1
            a = np.zeros((3, 3))
            p = np.zeros(3)
            q = np.zeros(3)
            base_out = (o * NS + st) * CN
            for s in range(NSC):
                if mode == 0:
                    for r in range(nr):
                        for jb in range(nb):
                            a[r, jb] = sgn * M[r, bl[jb], s]
                    v = solve_game(a, nr, nb, p, q)
                    best = 0
                    bestv = v
                    for cc in range(3):
                        if chas[cc] == 1 and sgn * cvec[cc, s] > bestv + 1e-13:
                            best = cc + 1
                            bestv = sgn * cvec[cc, s]
                    if best == 0:
                        for c in range(C):
                            val = 0.0
                            for r in range(nr):
                                if p[r] > 0.0:
                                    for jb in range(nb):
                                        if q[jb] > 0.0:
                                            val += p[r] * q[jb] * M[r, bl[jb], c * NSC + s]
                            Vout[base_out + c * NSC + s] = val
                    else:
                        for c in range(C):
                            Vout[base_out + c * NSC + s] = cvec[best - 1, c * NSC + s]
                    if save_pol == 1:
                        pol_act[o, st, s] = best
                        for i in range(3):
                            pol_p[o, st, s, i] = p[i]
                            pol_q[o, st, s, i] = 0.0
                        for jb in range(nb):
                            pol_q[o, st, s, bl[jb]] = q[jb]
                elif mode == 2:
                    # ordinary snaps at real play-call and box rates; every other choice is optimal
                    v = 0.0
                    for b in range(3):
                        v += beh_joint[0, b, st] * M[0, b, s] + beh_joint[1, b, st] * M[1, b, s]
                    best = 0
                    bestv = sgn * v
                    sb = -1
                    if nr == 3:
                        # special-back carry: the defense answers with its best available box
                        wv = 1e300
                        for jb in range(nb):
                            tv = sgn * M[2, bl[jb], s]
                            if tv < wv:
                                wv = tv
                                sb = bl[jb]
                        if sb >= 0 and wv > bestv + 1e-13:
                            best = 4
                            bestv = wv
                    for cc in range(3):
                        if chas[cc] == 1 and sgn * cvec[cc, s] > bestv + 1e-13:
                            best = cc + 1
                            bestv = sgn * cvec[cc, s]
                    for c in range(C):
                        if best == 0:
                            val = 0.0
                            for b in range(3):
                                val += (beh_joint[0, b, st] * M[0, b, c * NSC + s]
                                        + beh_joint[1, b, st] * M[1, b, c * NSC + s])
                        elif best == 4:
                            val = M[2, sb, c * NSC + s]
                        else:
                            val = cvec[best - 1, c * NSC + s]
                        Vout[base_out + c * NSC + s] = val
                    if save_pol == 1:
                        pol_act[o, st, s] = 0 if best == 4 else best
                        for i in range(3):
                            pol_p[o, st, s, i] = 0.0
                            pol_q[o, st, s, i] = 0.0
                        if best == 4:
                            pol_p[o, st, s, 2] = 1.0
                            pol_q[o, st, s, sb] = 1.0
                        else:
                            for b in range(3):
                                pol_p[o, st, s, 0] += beh_joint[0, b, st]
                                pol_p[o, st, s, 1] += beh_joint[1, b, st]
                                pol_q[o, st, s, b] = beh_joint[0, b, st] + beh_joint[1, b, st]
                else:
                    # fixed real-life tendencies, used only to check the model against real games
                    g = 1.0
                    f = 0.0
                    pu = 0.0
                    if d == 4:
                        g = beh_go[st]
                        f = beh_fg[st] if chas[0] == 1 else 0.0
                        pu = 1.0 - g - f
                    for c in range(C):
                        val = 0.0
                        for b in range(3):
                            val += (beh_joint[0, b, st] * M[0, b, c * NSC + s]
                                    + beh_joint[1, b, st] * M[1, b, c * NSC + s])
                        if d == 4:
                            val = g * val + f * cvec[0, c * NSC + s] + pu * cvec[1, c * NSC + s]
                        Vout[base_out + c * NSC + s] = val


@njit(inline="always")
def rd(R, RB, term, tp, a, b, o, st, j):
    if tp <= 0:
        return term[j]
    return R[tp % RB, a, b, o, st, j]


@njit(inline="always")
def _clamp(s, n):
    if s < 0:
        return 0
    if s >= n:
        return n - 1
    return s


@njit
def _td_vec(out, u, K, C, NSC, pxp, p2, mode):
    """Value after team u scores a touchdown: best of kick or two-point try, then kickoff."""
    sgnu = 1 if u == 0 else -1
    recv = 1 - u
    for s in range(NSC):
        s6 = _clamp(s + sgnu * 6, NSC)
        s7 = _clamp(s + sgnu * 7, NSC)
        s8 = _clamp(s + sgnu * 8, NSC)
        xp0 = pxp[u] * K[recv, s7] + (1.0 - pxp[u]) * K[recv, s6]
        tp0 = p2[u] * K[recv, s8] + (1.0 - p2[u]) * K[recv, s6]
        use2 = mode == 0 and sgnu * tp0 > sgnu * xp0 + 1e-13
        for c in range(C):
            if use2:
                val = p2[u] * K[recv, c * NSC + s8] + (1.0 - p2[u]) * K[recv, c * NSC + s6]
                pts = 6.0 + 2.0 * p2[u]
            else:
                val = pxp[u] * K[recv, c * NSC + s7] + (1.0 - pxp[u]) * K[recv, c * NSC + s6]
                pts = 6.0 + pxp[u]
            if c == 1 + u:
                val += pts
            out[c * NSC + s] = val


@njit
def kick_value(R, RB, term, tp, a, b, C, NSC, pk, pktd, pxp, p2, mode):
    """Value of receiving a kickoff at tick tp, for each receiving team."""
    CN = C * NSC
    K0 = np.zeros((2, CN))
    for r in range(2):
        for z in range(1, 100):
            if pk[z] > 0.0:
                st = sidx(1, min(10, z), z)
                for j in range(CN):
                    K0[r, j] += pk[z] * rd(R, RB, term, tp, a, b, r, st, j)
    K = np.zeros((2, CN))
    tmp = np.zeros(CN)
    for r in range(2):
        _td_vec(tmp, r, K0, C, NSC, pxp, p2, mode)
        for j in range(CN):
            K[r, j] = (1.0 - pktd) * K0[r, j] + pktd * tmp[j]
    return K


@njit(parallel=True)
def build_events(E, R, RB, term, t, a, b, in_window, T2W, run_lo, run_hi, mode, beh_c,
                 C, NSC, pk, pktd, pxp, p2):
    """Everything a snap at tick t can lead to, read from ticks already solved."""
    CN = C * NSC
    OFF_STOP = 2 * NS * CN
    OFF_CHG = 4 * NS * CN
    OFF_TD = OFF_CHG + 200 * CN
    OFF_FG = OFF_TD + 2 * CN
    OFF_DTD = OFF_FG + 2 * CN
    OFF_SAF = OFF_DTD + 2 * CN
    tp1 = t - 1
    for o in range(2):
        sgn = 1.0 if o == 0 else -1.0
        toff = a if o == 0 else b
        tdef = b if o == 0 else a
        a_off = a - 1 if o == 0 else a
        b_off = b if o == 0 else b - 1
        a_def = a if o == 0 else a - 1
        b_def = b - 1 if o == 0 else b
        for st in prange(NS):
            eb = (o * NS + st) * CN
            for j in range(CN):
                E[OFF_STOP + eb + j] = rd(R, RB, term, tp1, a, b, o, st, j)
            for s in range(NSC):
                rtp = 0
                bv = -1e300
                if mode == 0:
                    for c in range(run_lo, run_hi + 1):
                        tp = t - c
                        if tp1 >= T2W and tp < T2W:
                            tp = T2W
                        if tp < 0:
                            tp = 0
                        v = sgn * rd(R, RB, term, tp, a, b, o, st, s)
                        if v > bv + 1e-13:
                            bv = v
                            rtp = tp
                else:
                    tp = t - beh_c
                    if tp1 >= T2W and tp < T2W:
                        tp = T2W
                    if tp < 0:
                        tp = 0
                    rtp = tp
                ra = a
                rb = b
                if mode == 0 and in_window:
                    if tdef > 0:
                        v = sgn * rd(R, RB, term, tp1, a_def, b_def, o, st, s)
                        if v < bv - 1e-13:
                            bv = v
                            ra = a_def
                            rb = b_def
                            rtp = tp1
                    if toff > 0:
                        v = sgn * rd(R, RB, term, tp1, a_off, b_off, o, st, s)
                        if v > bv + 1e-13:
                            bv = v
                            ra = a_off
                            rb = b_off
                            rtp = tp1
                for c in range(C):
                    E[eb + c * NSC + s] = rd(R, RB, term, rtp, ra, rb, o, st, c * NSC + s)
    for o in range(2):
        for z in range(1, 100):
            st2 = sidx(1, min(10, z), z)
            eb = OFF_CHG + (o * 100 + z) * CN
            for j in range(CN):
                E[eb + j] = rd(R, RB, term, tp1, a, b, 1 - o, st2, j)
    K = kick_value(R, RB, term, tp1, a, b, C, NSC, pk, pktd, pxp, p2, mode)
    tmp = np.zeros(CN)
    st62 = sidx(1, 10, SAFETY_Z)
    for o in range(2):
        sgn = 1 if o == 0 else -1
        _td_vec(tmp, o, K, C, NSC, pxp, p2, mode)
        for j in range(CN):
            E[OFF_TD + o * CN + j] = tmp[j]
        _td_vec(tmp, 1 - o, K, C, NSC, pxp, p2, mode)
        for j in range(CN):
            E[OFF_DTD + o * CN + j] = tmp[j]
        for s in range(NSC):
            s3 = _clamp(s + sgn * 3, NSC)
            s2 = _clamp(s - sgn * 2, NSC)
            for c in range(C):
                v = K[1 - o, c * NSC + s3]
                if c == 1 + o:
                    v += 3.0
                E[OFF_FG + o * CN + c * NSC + s] = v
                v = rd(R, RB, term, tp1, a, b, 1 - o, st62, c * NSC + s2)
                if c == 2 - o:
                    v += 2.0
                E[OFF_SAF + o * CN + c * NSC + s] = v


def esize(CN):
    return (4 * NS + 200 + 8) * CN
