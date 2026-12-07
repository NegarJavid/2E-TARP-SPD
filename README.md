# 2E-TARP-SPD

Data and code for the paper *A Two-Echelon Truck–Robot Routing Problem for Simultaneous Pickup and Delivery* (submitted to *Computers & Industrial Engineering*).

## Repository structure

```
code/      ALNS (app.py, modules/), MILP models, lower bound, truck-only benchmark
data/      instances (CSV), config.yml, robo_config.yml, nodes_data.txt
results/   Results_per_instance.xlsx (results of all experiments, per instance)
```

## Instances

Each instance is a CSV file `Seed<s>-(n,m).csv`, where `n` is the number of customers and `m` the number of candidate RDNs. The file is a distance matrix (km) with rows and columns `0` (depot), `S1…Sn` (customers), `R1…Rm` (RDNs, drop-off) and `R(m+1)…R(2m)` (copies of the RDNs, retrieval). The number of ADRs per RDN is set in `data/robo_config.yml` (`robo_limit`).

## Requirements

Python 3.11 and Gurobi 11 (a full license is needed for the MILP models and the truck-only benchmark).

```
pip install numpy pandas pyyaml matplotlib openpyxl veroviz gurobipy
```

## How to run

**ALNS**

```
cd code
python app.py
```

- ALNS parameters and the routing policy (`flexible`, `two_phase`, `wait`) are set in `data/config.yml`.
- ADR parameters (number of ADRs per RDN, capacity, endurance, service and handling times) are set in `data/robo_config.yml`.
- The instance file is set in `code/modules/visualize.py` (line 65).
- The random seeds are set in `app.py` (`SEEDS`).

**MILP**

```
python code/with_valid_inequalities.py
python code/Without_valid_inequalities.py
```

The instance size and seed are set at the top of each file (`seed_num`, `S_num`, `R_num`, `P_num`). The two files are the same except for the valid inequalities. The instance in the figure of the paper is seed 308 with 10 customers and 5 RDNs.

**Lower bound**

```
python code/bound_for_files.py
```

With `FILES = []`, the bound is computed for all instances in `data/` with at least 50 customers. To run selected instances, list them, e.g. `FILES = ["Seed10-(50,15).csv"]`. Output: `results/lower_bounds.csv`.

**Truck-only benchmark**

```
python code/truck_only.py "data/Seed31-(100,15).csv"
```

## License

MIT License (see `LICENSE`).
