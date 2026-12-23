"""Simulation engine: one snap, one drive, one game, plus the decision solver.

A team is described by
  pm      state -> pool of real plays to sample from
  pol     state -> action (PLAY, RB, FG, PUNT, or COACH = copy real 4th-down habits)
  tdmode  0 normal PAT, 1 perfect kicker (7), 2 guaranteed two-point back (8)
  perfect True if field goals never miss from anywhere
"""
import numpy as np
from numba import njit

YMAX = 30
PLAY, RB, FG, PUNT, COACH = 0, 1, 2, 3, 4
CONT, TD, FGM, OPP, DEFTD, SAFETY, TOV = 0, 1, 2, 3, 4, 5, 6
SAFETY_KICK_Z = 62
HURRY_DT = 13
HURRY_RB_DT = 22
FG_DT = 6


@njit
def _snap(d, y, x, act, pm, perfect, G):
    """Play one snap. Returns (event, down, togo, yardline, seconds, opp_yardline, first_down)."""
    (pool_start, pool_size, o_net, o_pen, o_adv, o_kind, o_to, o_dt, o_np,
     punt_start, punt_size, p_to, p_kind, p_dt, fgp, rb_dt, rb_mode, rb_pm, rb_fum) = G
    if act == RB:
        if rb_mode == 0:
            # exactly 2 yards, every time
            nx = x - 2
            if nx <= 0:
                return TD, 0, 0, 0, rb_dt, 0, 1
            if 2 >= y:
                return CONT, 1, min(10, nx), nx, rb_dt, 0, 1
            if d < 4:
                return CONT, d + 1, y - 2, nx, rb_dt, 0, 0
            return OPP, 0, 0, 0, rb_dt, 100 - nx, 0
        # a real running back carry, with anything under 2 yards raised to 2
        yr = y if y <= YMAX else YMAX
        pr = rb_pm[d, yr, x]
        ir = pool_start[pr] + int(np.random.random() * pool_size[pr])
        kr = o_kind[ir]
        dtr = o_dt[ir]
        if rb_fum == 1:
            if kr == 3:
                return DEFTD, 0, 0, 0, dtr, 0, 0
            if kr == 2:
                sr = x - o_to[ir]
                if sr <= 0:
                    sr = 20
                elif sr > 99:
                    sr = 99
                return TOV, 0, 0, 0, dtr, 100 - sr, 0
        netr = o_net[ir]
        if netr < 2:
            netr = 2
        if netr >= x:
            return TD, 0, 0, 0, dtr, 0, 1
        nxr = x - netr
        if netr >= y:
            return CONT, 1, min(10, nxr), nxr, dtr, 0, 1
        if d < 4:
            return CONT, d + 1, y - netr, nxr, dtr, 0, 0
        return OPP, 0, 0, 0, dtr, 100 - nxr, 0
    if act == FG:
        if perfect or np.random.random() < fgp[x]:
            return FGM, 0, 0, 0, FG_DT, 0, 0
        s = max(x + 7, 20)
        return OPP, 0, 0, 0, FG_DT, 100 - s, 0
    if act == PUNT:
        pz = min(max((x - 30) // 10, 0), 6)
        i = punt_start[pz] + int(np.random.random() * punt_size[pz])
        if p_kind[i] == 3:
            return DEFTD, 0, 0, 0, p_dt[i], 0, 0
        s = x - p_to[i]
        if s <= 0:
            s = 20
        elif s > 99:
            s = 99
        return OPP, 0, 0, 0, p_dt[i], 100 - s, 0
    yy = y if y <= YMAX else YMAX
    p = pm[d, yy, x]
    i = pool_start[p] + int(np.random.random() * pool_size[p])
    k = o_kind[i]
    dt = o_dt[i]
    if k == 3:
        return DEFTD, 0, 0, 0, dt, 0, 0
    if k == 4:
        return SAFETY, 0, 0, 0, dt, 0, 0
    if k == 2:
        s = x - o_to[i]
        if s <= 0:
            s = 20
        elif s > 99:
            s = 99
        return TOV, 0, 0, 0, dt, 100 - s, 0
    net = o_net[i]
    if net >= x:
        return TD, 0, 0, 0, dt, 0, 1
    nx = x - net
    if nx >= 100:
        if o_np[i] == 1:
            nx = x + (100 - x) // 2
            net = x - nx
        else:
            return SAFETY, 0, 0, 0, dt, 0, 0
    if net >= y or o_pen[i] == 1:
        return CONT, 1, min(10, nx), nx, dt, 0, 1
    nd = d + o_adv[i]
    if nd > 4:
        return OPP, 0, 0, 0, dt, 100 - nx, 0
    return CONT, nd, y - net, nx, dt, 0, 0


@njit
def _decide(d, y, x, pol, coach_go, coach_fg):
    yy = y if y <= YMAX else YMAX
    a = pol[d, yy, x]
    if a != COACH:
        return a
    if d < 4:
        return PLAY
    if y == 1:
        yb = 0
    elif y == 2:
        yb = 1
    elif y == 3:
        yb = 2
    elif y <= 5:
        yb = 3
    elif y <= 9:
        yb = 4
    else:
        yb = 5
    u = np.random.random()
    if u < coach_go[yb, x]:
        return PLAY
    if u < coach_go[yb, x] + coach_fg[yb, x]:
        return FG
    return PUNT


@njit
def solve(pm, has_rb, perfect, td_val, Eopp, K_opp, K_us, td_def, G, cap, tol, max_sweeps):
    """Find the action that maximises expected points in every state.

    Eopp[z] is what the opponent's possession is worth when they take over z
    yards from scoring. K_opp is what they get from receiving the kickoff after
    we score, K_us what we get from receiving after they score on defense.
    """
    (pool_start, pool_size, o_net, o_pen, o_adv, o_kind, o_to, o_dt, o_np,
     punt_start, punt_size, p_to, p_kind, p_dt, fgp, rb_dt, rb_mode, rb_pm, rb_fum) = G
    V = np.zeros((5, YMAX + 1, 100))
    pol = np.zeros((5, YMAX + 1, 100), dtype=np.int8)
    safety_val = -2.0 - Eopp[SAFETY_KICK_Z]
    sweeps = 0
    for sweep in range(max_sweeps):
        delta = 0.0
        for x in range(1, 100):
            # punt value does not depend on down or distance
            pz = min(max((x - 30) // 10, 0), 6)
            st, n = punt_start[pz], punt_size[pz]
            tot = 0.0
            for i in range(st, st + n):
                if p_kind[i] == 3:
                    tot += -td_def + K_us
                else:
                    s = x - p_to[i]
                    if s <= 0:
                        s = 20
                    elif s > 99:
                        s = 99
                    tot += -Eopp[100 - s]
            v_punt = tot / n
            if perfect:
                v_fg = 3.0 - K_opp
            else:
                s = max(x + 7, 20)
                v_fg = fgp[x] * (3.0 - K_opp) + (1.0 - fgp[x]) * (-Eopp[100 - s])
            for d in range(4, 0, -1):
                for y in range(1, YMAX + 1):
                    p = pm[d, y, x]
                    st, n = pool_start[p], pool_size[p]
                    step = 1 if n <= cap else n // cap
                    tot = 0.0
                    cnt = 0
                    i = st
                    while i < st + n:
                        k = o_kind[i]
                        if k == 3:
                            v = -td_def + K_us
                        elif k == 4:
                            v = safety_val
                        elif k == 2:
                            s = x - o_to[i]
                            if s <= 0:
                                s = 20
                            elif s > 99:
                                s = 99
                            v = -Eopp[100 - s]
                        else:
                            net = o_net[i]
                            if net >= x:
                                v = td_val - K_opp
                            else:
                                nx = x - net
                                dead = False
                                if nx >= 100:
                                    if o_np[i] == 1:
                                        nx = x + (100 - x) // 2
                                        net = x - nx
                                    else:
                                        dead = True
                                if dead:
                                    v = safety_val
                                elif net >= y or o_pen[i] == 1:
                                    v = V[1, min(10, nx), nx]
                                else:
                                    nd = d + o_adv[i]
                                    ny = y - net
                                    if ny > YMAX:
                                        ny = YMAX
                                    if nd > 4:
                                        v = -Eopp[100 - nx]
                                    else:
                                        v = V[nd, ny, nx]
                        tot += v
                        cnt += 1
                        i += step
                    best = tot / cnt
                    act = PLAY
                    if has_rb and rb_mode == 0:
                        nx = x - 2
                        if nx <= 0:
                            v = td_val - K_opp
                        elif 2 >= y:
                            v = V[1, min(10, nx), nx]
                        elif d < 4:
                            v = V[d + 1, y - 2, nx]
                        else:
                            v = -Eopp[100 - nx]
                        if v > best:
                            best = v
                            act = RB
                    elif has_rb:
                        p = rb_pm[d, y, x]
                        st, n = pool_start[p], pool_size[p]
                        step = 1 if n <= cap else n // cap
                        tot = 0.0
                        cnt = 0
                        i = st
                        while i < st + n:
                            k = o_kind[i]
                            if rb_fum == 1 and k == 3:
                                v = -td_def + K_us
                            elif rb_fum == 1 and k == 2:
                                s = x - o_to[i]
                                if s <= 0:
                                    s = 20
                                elif s > 99:
                                    s = 99
                                v = -Eopp[100 - s]
                            else:
                                net = o_net[i]
                                if net < 2:
                                    net = 2
                                if net >= x:
                                    v = td_val - K_opp
                                else:
                                    nx = x - net
                                    if net >= y:
                                        v = V[1, min(10, nx), nx]
                                    elif d < 4:
                                        ny = y - net
                                        v = V[d + 1, ny, nx]
                                    else:
                                        v = -Eopp[100 - nx]
                            tot += v
                            cnt += 1
                            i += step
                        v = tot / cnt
                        if v > best:
                            best = v
                            act = RB
                    if (perfect or (d == 4 and fgp[x] > 0.0)) and v_fg > best:
                        best = v_fg
                        act = FG
                    if d == 4 and v_punt > best:
                        best = v_punt
                        act = PUNT
                    diff = abs(best - V[d, y, x])
                    if diff > delta:
                        delta = diff
                    V[d, y, x] = best
                    pol[d, y, x] = act
        sweeps = sweep + 1
        if delta < tol:
            break
    return V, pol, sweeps


@njit
def sim_drives(n, seed, starts, pm, pol, perfect, G, coach_go, coach_fg):
    """Clock-free drives from real starting spots. Returns event counts and tallies."""
    np.random.seed(seed)
    ev_count = np.zeros(7, dtype=np.int64)
    fg_att = 0
    punts = 0
    downs = 0
    plays = 0
    series = 0
    series_ok = 0
    rb_plays = 0
    for g in range(n):
        x = starts[int(np.random.random() * len(starts))]
        d = 1
        y = min(10, x)
        series += 1
        while True:
            a = _decide(d, y, x, pol, coach_go, coach_fg)
            ev, nd, ny, nx, dt, z, fd = _snap(d, y, x, a, pm, perfect, G)
            plays += 1
            if a == RB:
                rb_plays += 1
            if a == FG:
                fg_att += 1
            if a == PUNT:
                punts += 1
            if fd == 1:
                series_ok += 1
            if ev == CONT:
                if fd == 1:
                    series += 1
                d, y, x = nd, ny, nx
                continue
            if ev == OPP and (a == PLAY or a == RB):
                downs += 1
            ev_count[ev] += 1
            break
    return ev_count, fg_att, punts, downs, plays, series, series_ok, rb_plays


@njit
def _td_points(mode, deficit, late, p_xp, p_2pt):
    if mode == 2:
        return 8
    if late and deficit == 8:
        return 8 if np.random.random() < p_2pt else 6
    if mode == 1:
        return 7
    return 7 if np.random.random() < p_xp else 6


@njit
def _drive(x0, ctx, pm, pol, perfect, G, coach_go, coach_fg):
    """Overtime drive. ctx 0 normal, 1 must score a TD, 2 must score, 3 sudden death."""
    d = 1
    y = min(10, x0)
    x = x0
    for _ in range(80):
        a = _decide(d, y, x, pol, coach_go, coach_fg)
        if ctx == 1:
            if a == FG or a == PUNT:
                a = PLAY
        elif ctx == 2:
            if a == PUNT:
                a = PLAY
        elif ctx == 3:
            if perfect:
                a = FG
        ev, nd, ny, nx, dt, z, fd = _snap(d, y, x, a, pm, perfect, G)
        if ev == CONT:
            d, y, x = nd, ny, nx
            continue
        return ev, z
    return OPP, 75


@njit
def _overtime(PM, POL, tdmode, perfect, G, coach_go, coach_fg, kick_z, p_xp, p_2pt):
    """Possession-based overtime: each side gets the ball once, then sudden death."""
    nk = len(kick_z)
    first = 0 if np.random.random() < 0.5 else 1
    second = 1 - first
    ev, z = _drive(kick_z[int(np.random.random() * nk)], 0, PM[first], POL[first],
                   perfect[first], G, coach_go, coach_fg)
    if ev == DEFTD or ev == SAFETY:
        return second
    if ev == TD:
        if tdmode[first] == 2:
            s1 = 8
        elif tdmode[first] == 1:
            s1 = 7
        else:
            s1 = 7 if np.random.random() < p_xp else 6
        ev2, z2 = _drive(kick_z[int(np.random.random() * nk)], 1, PM[second], POL[second],
                         perfect[second], G, coach_go, coach_fg)
        if ev2 != TD:
            return first
        if tdmode[second] == 2:
            s2 = 8
        elif s1 == 8:
            s2 = 8 if np.random.random() < p_2pt else 6
        elif tdmode[second] == 1:
            s2 = 7
        else:
            s2 = 7 if np.random.random() < p_xp else 6
        if s2 > s1:
            return second
        if s2 < s1:
            return first
        nxt = first
        x = kick_z[int(np.random.random() * nk)]
    elif ev == FGM:
        ev2, z2 = _drive(kick_z[int(np.random.random() * nk)], 2, PM[second], POL[second],
                         perfect[second], G, coach_go, coach_fg)
        if ev2 == TD:
            return second
        if ev2 != FGM:
            return first
        nxt = first
        x = kick_z[int(np.random.random() * nk)]
    else:
        nxt = second
        x = z
    for _ in range(8):
        ev, z = _drive(x, 3, PM[nxt], POL[nxt], perfect[nxt], G, coach_go, coach_fg)
        if ev == TD or ev == FGM:
            return nxt
        if ev == DEFTD or ev == SAFETY:
            return 1 - nxt
        nxt = 1 - nxt
        x = z
    return 2


@njit
def sim_games(n, seed, PM, POL, tdmode, perfect, G, coach_go, coach_fg, kick_z, p_xp, p_2pt):
    """Full games, team 0 vs team 1. Returns scores, overtime result, drive and snap counts."""
    (pool_start, pool_size, o_net, o_pen, o_adv, o_kind, o_to, o_dt, o_np,
     punt_start, punt_size, p_to, p_kind, p_dt, fgp, rb_dt, rb_mode, rb_pm, rb_fum) = G
    np.random.seed(seed)
    nk = len(kick_z)
    scores = np.zeros((n, 2), dtype=np.int32)
    ot = np.full(n, -1, dtype=np.int8)
    drives = np.zeros(2, dtype=np.int64)
    snaps = np.zeros(2, dtype=np.int64)
    sc = np.zeros(2, dtype=np.int64)
    for g in range(n):
        sc[0] = 0
        sc[1] = 0
        recv = 0 if np.random.random() < 0.5 else 1
        for half in range(2):
            t = 1800
            off = recv if half == 0 else 1 - recv
            x = kick_z[int(np.random.random() * nk)]
            d = 1
            y = 10
            drives[off] += 1
            while t > 0:
                lead = sc[off] - sc[1 - off]
                if half == 1 and t <= 120 and lead > 0:
                    break
                hurry = t <= 120 and (half == 0 or lead <= 0)
                perf = perfect[off]
                a = _decide(d, y, x, POL[off], coach_go, coach_fg)
                if t <= HURRY_DT:
                    if tdmode[off] == 2 and x <= 2:
                        a = RB
                    elif (half == 0 or lead >= -3) and (perf or x <= 47):
                        a = FG
                    else:
                        a = PLAY
                elif half == 1 and t <= 300 and lead < 0:
                    if lead >= -3:
                        if d == 4:
                            if perf or fgp[x] >= 0.5:
                                a = FG
                            elif a == PUNT or a == FG:
                                a = PLAY
                    else:
                        if a == PUNT:
                            a = PLAY
                        if a == FG and t <= 120 and lead >= -8:
                            a = PLAY
                ev, nd, ny, nx, dt, z, fd = _snap(d, y, x, a, PM[off], perf, G)
                snaps[off] += 1
                if hurry:
                    cap = HURRY_RB_DT if a == RB else HURRY_DT
                    if dt > cap:
                        dt = cap
                t -= dt
                if ev == CONT:
                    d, y, x = nd, ny, nx
                    continue
                late = half == 1 and t <= 600
                if ev == TD:
                    sc[off] += _td_points(tdmode[off], -lead, late, p_xp, p_2pt)
                    off = 1 - off
                    x = kick_z[int(np.random.random() * nk)]
                elif ev == FGM:
                    sc[off] += 3
                    off = 1 - off
                    x = kick_z[int(np.random.random() * nk)]
                elif ev == OPP or ev == TOV:
                    off = 1 - off
                    x = z
                elif ev == DEFTD:
                    sc[1 - off] += _td_points(tdmode[1 - off], lead, late, p_xp, p_2pt)
                    x = kick_z[int(np.random.random() * nk)]
                else:
                    sc[1 - off] += 2
                    off = 1 - off
                    x = SAFETY_KICK_Z
                d = 1
                y = min(10, x)
                if t > 0:
                    drives[off] += 1
        scores[g, 0] = sc[0]
        scores[g, 1] = sc[1]
        if sc[0] == sc[1]:
            ot[g] = _overtime(PM, POL, tdmode, perfect, G, coach_go, coach_fg, kick_z, p_xp, p_2pt)
    return scores, ot, drives, snaps
