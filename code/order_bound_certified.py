import math, time
import numpy as np

VT, VR, E, S_T, U = 0.41667, 0.08333, 120, 3, 1


def solve(dist, S_num, R_num, time_limit=1800):
    t_start = time.time()
    n, m = S_num, R_num
    tm = lambda a, b, v: 0 if a == b else math.ceil(round(float(dist[a, b]) / v, 6))
    C = [f"S{i}" for i in range(1, n + 1)]; R = [f"R{i}" for i in range(1, m + 1)]
    def closure(M):
        M = M.copy()
        for k in range(len(M)):
            M = np.minimum(M, M[:, k:k + 1] + M[k:k + 1, :])
        return M
    N = [0] + R
    TT0 = np.array([[tm(a, b, VT) for b in N] for a in N], float)
    TT = closure(TT0)
    changed = int((TT != TT0).sum())
    T0 = TT[0, 1:].copy(); Tb = TT[1:, 0].copy(); T = TT[1:, 1:].copy()
    CC = np.array([[tm(a, b, VR) for b in C] for a in C], float)
    trip = np.empty((m, n))
    for k, r in enumerate(R):
        M0 = np.empty((n + 1, n + 1)); M0[1:, 1:] = CC; M0[0, 0] = 0
        M0[0, 1:] = [tm(r, c, VR) for c in C]; M0[1:, 0] = [tm(c, r, VR) for c in C]
        M1 = closure(M0); changed += int((M1 != M0).sum())
        trip[k] = M1[0, 1:] + S_T + M1[1:, 0]
    solve.last_changed = changed
    trip[trip > E] = np.inf
    if not np.isfinite(trip.min(axis=0)).all():
        raise ValueError("a customer has no endurance-feasible RDN")
    Dret = T + Tb[None, :]; np.fill_diagonal(Dret, Tb)
    K = trip[:, :, None] + Dret[:, None, :] + U

    def value(arr):
        return (arr[:, None, None] + K).min(axis=0).max(axis=0).min()

    best = [np.inf]; open_lb = [np.inf]; nodes = [0]; proven = [True]
    placed = np.zeros(m)

    def dfs(prefix, t, used):
        nodes[0] += 1
        last = prefix[-1]
        arr = t + U + T[last]
        arr[list(prefix)] = placed[:len(prefix)]
        val = value(arr)
        if val >= best[0] - 1e-9:
            return
        if len(prefix) == m:
            best[0] = val; return
        kids = sorted((t + U + T[last, b], b) for b in range(m) if not used[b])
        for tb, b in kids:
            if time.time() - t_start > time_limit:
                proven[0] = False
                open_lb[0] = min(open_lb[0], val)
                return
            placed[len(prefix)] = tb; used[b] = True
            dfs(prefix + (b,), tb, used)
            used[b] = False
            if not proven[0]:
                open_lb[0] = min(open_lb[0], val)
                return

    root_val = value(T0.copy())
    for r0 in np.argsort(T0, kind="stable"):
        if time.time() - t_start > time_limit or not proven[0]:
            proven[0] = False; open_lb[0] = min(open_lb[0], root_val); break
        used = [False] * m; used[r0] = True; placed[0] = T0[r0]
        dfs((int(r0),), T0[r0], used)
    ub = best[0]
    lb = ub if proven[0] else min(ub, open_lb[0])
    return int(math.ceil(lb - 1e-9)), proven[0], (int(math.ceil(ub - 1e-9)) if np.isfinite(ub) else None), nodes[0], round(time.time() - t_start, 1)
