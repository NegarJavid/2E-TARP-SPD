import os
import sys
import math
import csv

import pandas as pd

DIST_FILE = sys.argv[1] if len(sys.argv) > 1 else "Seed31-(100,15).csv"
TRUCK_SPEED = float(sys.argv[2]) if len(sys.argv) > 2 else 0.41667
SERVICE_TIME = float(sys.argv[3]) if len(sys.argv) > 3 else 3.0
MODE = sys.argv[4] if len(sys.argv) > 4 else "exact"
RESULTS_FILE = sys.argv[5] if len(sys.argv) > 5 else None
TIME_LIMIT = None


def load_instance(path):
    if path.lower().endswith((".xlsx", ".xls")):
        df = pd.read_excel(path, index_col=0)
    else:
        df = pd.read_csv(path, index_col=0)
    df.columns = [str(c) for c in df.columns]
    if df.shape[0] != df.shape[1]:
        raise ValueError(f"distance matrix in {path} is not square: {df.shape}")
    df.index = list(df.columns)

    customers = [c for c in df.columns if c.startswith("S")]
    nodes = ["0"] + customers

    t = {(a, b): (0 if a == b else math.ceil(round(float(df.loc[a, b]) / TRUCK_SPEED, 6)))
         for a in nodes for b in nodes}
    return nodes, customers, t


def route_time(route, t, n_customers):
    travel = sum(t[route[i], route[i + 1]] for i in range(len(route) - 1))
    return travel + SERVICE_TIME * n_customers


def solve_exact(nodes, customers, t):
    import gurobipy as gp
    from gurobipy import GRB

    n = len(nodes)
    pairs = [(i, j) for i in nodes for j in nodes if i != j]

    m = gp.Model("truck_only_tsp")
    x = m.addVars(pairs, vtype=GRB.BINARY, name="x")
    m.addConstrs(gp.quicksum(x[i, j] for j in nodes if j != i) == 1 for i in nodes)
    m.addConstrs(gp.quicksum(x[j, i] for j in nodes if j != i) == 1 for i in nodes)
    m.setObjective(gp.quicksum(t[i, j] * x[i, j] for i, j in pairs), GRB.MINIMIZE)

    def subtour(vals):
        succ = {i: j for (i, j) in pairs if vals[i, j] > 0.5}
        unvisited = set(nodes)
        best = None
        while unvisited:
            start = next(iter(unvisited))
            cyc, cur = [], start
            while cur in unvisited:
                unvisited.remove(cur)
                cyc.append(cur)
                cur = succ.get(cur)
                if cur is None:
                    break
            if best is None or len(cyc) < len(best):
                best = cyc
        return best

    def callback(model, where):
        if where == GRB.Callback.MIPSOL:
            vals = model.cbGetSolution(model._x)
            cyc = subtour(vals)
            if cyc is not None and len(cyc) < n:
                model.cbLazy(
                    gp.quicksum(model._x[i, j] for i in cyc for j in cyc if i != j)
                    <= len(cyc) - 1)

    m._x = x
    m.Params.LazyConstraints = 1
    m.Params.MIPGapAbs = 0.999
    m.Params.MIPGap = 0.0
    if TIME_LIMIT:
        m.Params.TimeLimit = TIME_LIMIT
    m.Params.OutputFlag = 0
    m.optimize(callback)

    if m.Status != GRB.OPTIMAL or m.SolCount == 0:
        raise RuntimeError(f"Gurobi did not prove optimality (status {m.Status})")

    succ = {i: j for (i, j) in pairs if x[i, j].X > 0.5}
    route, cur = ["0"], succ["0"]
    while cur != "0":
        route.append(cur)
        cur = succ[cur]
    route.append("0")
    return route, "optimal", m.MIPGap


def solve_heuristic(nodes, customers, t):
    unvisited = set(customers)
    route, cur = ["0"], "0"
    while unvisited:
        nxt = min(unvisited, key=lambda c: t[cur, c])
        route.append(nxt)
        unvisited.remove(nxt)
        cur = nxt
    route.append("0")

    def length(r):
        return sum(t[r[i], r[i + 1]] for i in range(len(r) - 1))

    improved = True
    while improved:
        improved = False
        for i in range(1, len(route) - 2):
            for j in range(i + 1, len(route) - 1):
                cand = route[:i] + route[i:j + 1][::-1] + route[j + 1:]
                if length(cand) < length(route) - 1e-9:
                    route, improved = cand, True
        for seg in (1, 2, 3):
            for i in range(1, len(route) - seg):
                piece = route[i:i + seg]
                rest = route[:i] + route[i + seg:]
                for k in range(1, len(rest)):
                    cand = rest[:k] + piece + rest[k:]
                    if length(cand) < length(route) - 1e-9:
                        route, improved = cand, True
                        break
                if improved:
                    break
            if improved:
                break
    return route, "heuristic (not proven optimal)", None


def check_route(route, customers):
    inner = route[1:-1]
    if route[0] != "0" or route[-1] != "0":
        raise RuntimeError("route does not start and end at the depot")
    if sorted(inner) != sorted(customers):
        raise RuntimeError("route does not visit every customer exactly once")


def main():
    nodes, customers, t = load_instance(DIST_FILE)
    print(f"instance      : {DIST_FILE}")
    print(f"customers     : {len(customers)}")
    print(f"truck speed   : {TRUCK_SPEED}")
    print(f"service time  : {SERVICE_TIME} per customer")
    print(f"mode          : {MODE}")

    if MODE == "exact":
        route, status, gap = solve_exact(nodes, customers, t)
    elif MODE == "heuristic":
        route, status, gap = solve_heuristic(nodes, customers, t)
    else:
        raise ValueError(f"unknown mode '{MODE}' (use exact or heuristic)")

    check_route(route, customers)
    travel = sum(t[route[i], route[i + 1]] for i in range(len(route) - 1))
    total = route_time(route, t, len(customers))

    print("\n" + "=" * 62)
    print("TRUCK-ONLY BENCHMARK")
    print("=" * 62)
    print(f"status              : {status}")
    print(f"travel time         : {travel:.2f}")
    print(f"service time        : {SERVICE_TIME * len(customers):.2f}")
    print(f"completion time     : {total:.2f}")
    print(f"customers served    : {len(route) - 2} of {len(customers)}")
    print("\nroute")
    print("   Depot -> " + " -> ".join(route[1:-1]) + " -> Depot")

    if RESULTS_FILE:
        new_file = not os.path.exists(RESULTS_FILE)
        with open(RESULTS_FILE, "a", newline="") as f:
            w = csv.writer(f)
            if new_file:
                w.writerow(["instance", "customers", "status", "travel_time",
                            "service_time", "completion_time"])
            w.writerow([os.path.basename(DIST_FILE), len(customers), status,
                        travel, SERVICE_TIME * len(customers), total])
        print(f"\nresult appended to {RESULTS_FILE}")


if __name__ == "__main__":
    main()
