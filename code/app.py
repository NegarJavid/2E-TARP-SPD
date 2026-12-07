import os
import sys
CODE_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(os.path.dirname(CODE_DIR))
sys.path.insert(0, CODE_DIR)
os.makedirs("./vizualization", exist_ok=True)

from modules.run_alns import  Runner
Runner.instances_created = 0
import sys
from modules.Logger import logger
import time
start_time = time.time()

best_sol={}
all_travel_times=[]
per_seed_lines=[]

SEEDS = [10, 20, 30, 40, 50]

import yaml
base_seed = yaml.safe_load(open("./data/config.yml"))["random_seed"]

for i, seed in enumerate(SEEDS):

    Runner.instances_created = seed - base_seed
    run_start = time.time()
    app_instance = Runner()
    app_instance.main()
    run_time = time.time() - run_start

    solution1=app_instance.best_solution.truck_solution.copy()
    for station in app_instance.best_solution.customer_assignments:
        if len(app_instance.best_solution.customer_assignments[station])==0:
            while station in solution1:
                solution1.remove(station)

    if i==0:
        best_sol['truck_solution']=solution1
        best_sol['robo_tours']=app_instance.best_solution.robo_tours
        best_sol['robo_customer_assignment']=app_instance.best_solution.robo_customer_assignment
        best_sol['customer_assignments']=app_instance.best_solution.customer_assignments
        best_sol['travel_time']=app_instance.best_solution.travel_time
        all_travel_times.append(app_instance.best_solution.travel_time)
    else:
        if app_instance.best_solution.travel_time < best_sol['travel_time']:
            best_sol['truck_solution']=solution1
            best_sol['robo_tours']=app_instance.best_solution.robo_tours
            best_sol['robo_customer_assignment']=app_instance.best_solution.robo_customer_assignment
            best_sol['customer_assignments']=app_instance.best_solution.customer_assignments
            best_sol['travel_time']=app_instance.best_solution.travel_time
            all_travel_times.append(app_instance.best_solution.travel_time)
        else:
            all_travel_times.append(app_instance.best_solution.travel_time)

    per_seed_lines += [
        "-" * 70,
        f"SEED {seed}   travel time {app_instance.best_solution.travel_time}   "
        f"CPU time {run_time:.1f} s   best found at iteration {app_instance.best_found_at}",
        f"truck path {solution1}",
        f"customer assignments {app_instance.best_solution.customer_assignments}",
        f"robo customer assignment {app_instance.best_solution.robo_customer_assignment}",
        f"robo tours {app_instance.best_solution.robo_tours}",
        "",
    ]
    print(f"seed {seed}: travel time {app_instance.best_solution.travel_time}   ({run_time:.1f} s)")

    del app_instance

end_time = time.time()
cpu_time = end_time - start_time

summary_lines = [
    f"Total CPU Time: {cpu_time:.4f} seconds",
    "",
    f"Seeds            {SEEDS}",
    f"All travel times {all_travel_times}",
    "",
    "RESULTS OF EVERY SEED",
    *per_seed_lines,
    "-" * 70,
    "BEST OVER ALL SEEDS",
    "",
    f"all robo tours {best_sol['robo_tours']}",
    "",
    f"robo customer assignment {best_sol['robo_customer_assignment']}",
    "",
    f"customer assignments {best_sol['customer_assignments']}",
    "",
    f"Best solution truck path {best_sol['truck_solution']}",
    "",
    f"Best solution travel time {best_sol['travel_time']}",
]

print("\n" + "\n".join(summary_lines))

import os
os.makedirs("./logs", exist_ok=True)
results_file = f"./logs/results_{int(end_time)}.txt"
with open(results_file, "w") as f:
    f.write("\n".join(summary_lines) + "\n")
print(f"\n(summary also saved to {results_file})")