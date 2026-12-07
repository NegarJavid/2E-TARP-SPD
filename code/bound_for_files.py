import csv
import glob
import os

import pandas as pd

from order_bound_certified import solve

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "data")
OUT_FILE = os.path.join(ROOT, "results", "lower_bounds.csv")

FILES = []
TIME_LIMIT = 1800

if not FILES:
    FILES = sorted(
        os.path.basename(p) for p in glob.glob(os.path.join(DATA_DIR, "Seed36-(100,15).csv"))
        if int(os.path.basename(p).split("(")[1].split(",")[0]) >= 50
    )

rows = []
for name in FILES:
    d = pd.read_csv(os.path.join(DATA_DIR, name), index_col=0)
    cols = [str(c) for c in d.columns]
    n_cust = sum(c.startswith("S") for c in cols)
    n_rdn = sum(c.startswith("R") for c in cols) // 2
    key = lambda c: 0 if c == "0" else c
    dist = {(key(a), key(b)): float(d.iloc[i, j]) for i, a in enumerate(cols) for j, b in enumerate(cols)}
    try:
        lb, proven, ub, nodes, sec = solve(dist, n_cust, n_rdn, TIME_LIMIT)
    except ValueError as e:
        print(f"{name}: {n_cust} customers, {n_rdn} RDNs -> NOT COMPUTED: {e}")
        continue
    print(f"{name}: {n_cust} customers, {n_rdn} RDNs -> lower bound {lb}   "
          f"solved to optimality: {proven}   {sec} s")
    rows.append([name, n_cust, n_rdn, lb, proven, sec])

os.makedirs(os.path.dirname(OUT_FILE), exist_ok=True)
with open(OUT_FILE, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["file", "customers", "rdns", "lower_bound", "proven", "seconds"])
    w.writerows(rows)
print(f"saved to {OUT_FILE}")
