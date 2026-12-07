from cmath import inf
import random
import json
import marshal
from modules.initial_solution import InitialSolution
from modules.Logger import logger

class Solution(InitialSolution):
    def __init__(self):
        self.truck_solutiondestroyed_nodes = []
        self.destroyed_robo_nodes = []

        super().__init__()

        self.no_of_robots_per_station = self.robo_count_limit

        self.ensure_all_stations_exist()
        self.calculate_wait_time()
        self.discard_changes = False

    def ensure_all_stations_exist(self):

        for station in self.all_robo_stations:
            if station not in self.all_robo_tours:
                self.all_robo_tours[station] = {}

            for i in range(1, self.no_of_robots_per_station + 1):
                robo_name = f"{station}_robo_{i}"
                if robo_name not in self.all_robo_tours[station]:
                    self.all_robo_tours[station][robo_name] = {
                        "tour": [station, station],
                        "order": [],
                        "length": 0
                    }


    def validate_station_structure(self, station):
        if station not in self.all_robo_tours:
            logger.error(f"[VALIDATION] Station {station} missing in all_robo_tours.")
            return False

        for robo in list(self.all_robo_tours[station].keys()):
            data = self.all_robo_tours[station][robo]

            if not isinstance(data, dict):
                logger.error(f"[VALIDATION] Corrupted robot entry at {station}-{robo}. Rebuilding.")
                self.all_robo_tours[station][robo] = {
                    "tour": [station, station],
                    "order": [],
                    "length": 0
                }
                continue

            if ("tour" not in data) or ("order" not in data) or ("length" not in data):
                logger.error(f"[VALIDATION] Incomplete robot entry at {station}-{robo}. Fixing.")
                self.all_robo_tours[station][robo] = {
                    "tour": [station, station],
                    "order": [],
                    "length": 0
                }

        return True

    def validate_solution(self):
        hash_map = {}
        violations = {}
        valid = True
        if self.solution[0] == self.solution[-1]:
            pass
        else:
            logger.error(f'Truck Should start and stop at single node. starting node - {self.solution[0]}, ending node - {self.solution[-1]}')
            return False
        for node in self.solution:
            if hash_map.get(node):
                hash_map[node] += 1
            else:
                hash_map[node] = 1

        for node in self.solution:
            count = hash_map.get(node,0)
            if count == 2:
                pass
            else:
                if self.skipped_nodes.get(node):
                    pass
                else:
                    valid = False
                    violations[node] = count
        return valid, violations

    def get_travel_time(self, start_node, stop_node):
        if start_node==stop_node:
            return (self.robo_station_wait_times.get(start_node))
        if self.node_travel_times.get((start_node, stop_node)) is not None:
            travel_time = self.node_travel_times.get((start_node, stop_node))
        else:
            travel_time = self.node_travel_times.get((stop_node, start_node ))

        return travel_time / 60

    def get_travel_time_updated(self, start_node, stop_node):


        if start_node is None or stop_node is None:
            logger.error(f"get_travel_time_updated received invalid node: {start_node}, {stop_node}")
            return float('inf')

        if start_node == "" or stop_node == "":
            logger.error(f"Empty node received: {start_node}, {stop_node}")
            return float('inf')

        if start_node == stop_node:
            return self.robo_station_wait_times.get(start_node, 0)

        cache = self.__dict__.setdefault('_travel_time_cache', {})
        cached = cache.get((start_node, stop_node))
        if cached is not None:
            return cached

        key1 = (start_node, stop_node)
        key2 = (stop_node, start_node)

        travel_time = None

        is_robot_travel = (
            (start_node.startswith("R") and stop_node.startswith("C")) or
            (start_node.startswith("C") and stop_node.startswith("R")) or
            (start_node.startswith("C") and stop_node.startswith("C"))
        )

        if is_robot_travel:
            travel_time = self.robot_traveling_times.get(key1)
            if travel_time is None:
                travel_time = self.robot_traveling_times.get(key2)

        if travel_time is None:
            travel_time = self.node_travel_times.get(key1)
            if travel_time is None:
                travel_time = self.node_travel_times.get(key2)

        if travel_time is None:
            logger.error(f"No travel time found for: {start_node} -> {stop_node}. Returning INF.")
            return float('inf')

        cache[(start_node, stop_node)] = travel_time
        return travel_time


    def get_longest_node(self):
        longest = -1
        indexes = ()
        for i in range(len(self.solution)-1):
            start = self.solution[i]
            stop = self.solution [i+1]
            trvl_time = self.get_travel_time_updated(start, stop)
            if trvl_time > longest :
                longest = trvl_time
                indexes = (i,i+1)

    def get_smallest_node(self):
        smallest = float('Inf')
        indexes = ()
        for i in range(len(self.solution)-1):
            start = self.solution[i]
            stop = self.solution [i+1]
            trvl_time = self.get_travel_time_updated(start, stop)
            if trvl_time < smallest :
                smallest = trvl_time
                indexes = (i,i+1)

    def calulate_time(self,solution, visit_twice = True):
        if '_unload_table' not in self.__dict__:
            self._unload_table = {st: getattr(self, 'rdn_handling_time', 0) for st in self.all_robo_stations}
            self._service_table = {c: self.get_service_time(c) for c in self.all_customers}
        self.robo_unload_times = self._unload_table
        self.customer_service_times = self._service_table
        solution = solution.copy()
        if solution[1][0]=='C':
            time_elapsed=self.robo_unload_times[solution[0]]
        else:
            time_elapsed = 0
        travel_history = {solution[0]:time_elapsed}
        total_wait_time = 0
        for i in range(len(solution)-1):
            start = solution[i]
            stop = solution[i+1]
            wait_at_destination = 0
            if solution[1][0]=='R' and solution[i][0]!='W' and (i==solution.index(solution[i])) and len(solution)>2:
                if solution[i] in self.assigned_postions and len(self.assigned_postions[solution[i]])>0:
                    travel_time = self.get_travel_time_updated(start,stop)+self.robo_unload_times[solution[i]]
                else:
                    travel_time = self.get_travel_time_updated(start,stop)
            elif solution[1][0]=='C' and solution[i][0]!='W' and solution[i][0]=='C':
                travel_time = self.get_travel_time_updated(start,stop)+self.customer_service_times[solution[i]]
            else:
                travel_time = self.get_travel_time_updated(start,stop)

            previously_visited_at = travel_history.get(stop)

            if previously_visited_at is None:
                travel_history[stop] = time_elapsed+travel_time
            else:
                if visit_twice:
                    if start == stop:
                        wait_at_destination = travel_time
                        travel_time = 0
                    time_gap_from_delivery_to_pickup = self.get_travel_time_updated(stop,stop)
                    if time_elapsed+travel_time >= previously_visited_at + time_gap_from_delivery_to_pickup:
                        pass
                    else:
                        wait_at_destination = (previously_visited_at + time_gap_from_delivery_to_pickup) -  (time_elapsed+travel_time)

            total_wait_time += wait_at_destination

            time_elapsed= time_elapsed + travel_time + wait_at_destination

        return time_elapsed, total_wait_time

    def calculate_wait_time(self):
        self.robo_station_wait_times ={self.ware_house_name:0}
        for robo in self.all_robo_stations:
            self.robo_station_wait_times[robo]=0
        self.robo_travel_times ={}
        handling = getattr(self, 'rdn_handling_time', 0)
        travel = self.get_travel_time_updated
        cache = self.__dict__.setdefault('_wait_cache', {})
        if len(cache) > 200000:
            cache.clear()
        for robo_station, robo_tours in self.all_robo_tours.items():
            assigned = self.assigned_postions.get(robo_station)
            if not assigned:
                self.robo_station_wait_times[robo_station] = 0
                continue
            key = (robo_station, tuple(tuple(t['tour']) for t in robo_tours.values()), tuple(assigned))
            cached = cache.get(key)
            if cached is not None:
                self.robo_station_wait_times[robo_station] = cached
                continue
            max_time = 0
            if True:
                for robo,tour_data in robo_tours.items():
                    tour = tour_data['tour']
                    if len(tour)>2:
                        travel_time = handling + sum(travel(a, b) for a, b in zip(tour[:-1], tour[1:])) \
                                      + sum(self.get_service_time(n) for n in tour[1:-1] if n[0] == 'C')
                    else:
                        travel_time=0
                    if travel_time > max_time :
                        max_time = travel_time
                for customer in self.assigned_postions[robo_station]:
                    out_and_back = getattr(self, 'rdn_handling_time', 0) \
                                 + self.get_travel_time_updated(robo_station, customer) \
                                 + self.get_service_time(customer) \
                                 + self.get_travel_time_updated(customer, robo_station)
                    if out_and_back > max_time:
                        max_time = out_and_back
                self.robo_station_wait_times[robo_station] = max_time
                cache[key] = max_time


    def compute_truck_schedule(self, solution=None):
        sol = self.solution if solution is None else solution
        time_elapsed = 0
        first_arrival = {}
        schedule = {}
        total_wait = 0
        for i in range(len(sol) - 1):
            start, stop = sol[i], sol[i + 1]
            travel = 0 if start == stop else self.get_travel_time_updated(start, stop)
            arrival = time_elapsed + travel
            if stop == self.ware_house_name:
                time_elapsed = arrival
                continue
            if stop not in first_arrival:
                first_arrival[stop] = arrival
                time_elapsed = arrival + getattr(self, 'rdn_handling_time', 0)
            else:
                ready = first_arrival[stop] + self.robo_station_wait_times.get(stop, 0)
                wait = max(0, ready - arrival)
                schedule[stop] = {"pickup_index": i + 1, "drop_arrival": first_arrival[stop],
                                  "pickup_arrival": arrival, "ready": ready, "wait": wait}
                total_wait += wait
                time_elapsed = arrival + wait
        return schedule, time_elapsed, total_wait

    def truck_completion_time(self, sol):
        cache = self.__dict__.setdefault('_travel_time_cache', {})
        travel_time = self.get_travel_time_updated
        waits = self.robo_station_wait_times
        handling = getattr(self, 'rdn_handling_time', 0)
        depot = self.ware_house_name
        time_elapsed = 0
        first_arrival = {}
        for i in range(len(sol) - 1):
            start, stop = sol[i], sol[i + 1]
            if start == stop:
                travel = 0
            else:
                travel = cache.get((start, stop))
                if travel is None:
                    travel = travel_time(start, stop)
            arrival = time_elapsed + travel
            if stop == depot:
                time_elapsed = arrival
            elif stop not in first_arrival:
                first_arrival[stop] = arrival
                time_elapsed = arrival + handling
            else:
                ready = first_arrival[stop] + waits.get(stop, 0)
                time_elapsed = arrival if arrival >= ready else ready
        return time_elapsed

    def apply_routing_policy(self, sol):
        policy = getattr(self, 'routing_policy', 'flexible')
        if policy == 'flexible':
            return sol
        depot = self.ware_house_name
        drops, picks, seen = [], [], set()
        for node in sol:
            if node == depot:
                continue
            if node in seen:
                picks.append(node)
            else:
                seen.add(node)
                drops.append(node)
        if policy == 'two_phase':
            body = drops + picks
        elif policy == 'wait':
            picked = set(picks)
            body = [n for s in drops for n in ((s, s) if s in picked else (s,))]
        else:
            raise ValueError(f"unknown routing_policy '{policy}' (use flexible, two_phase or wait)")
        return [depot] + body + [depot]

    def truck_local_search(self, max_passes=10):
        self.solution = self.apply_routing_policy(self.solution)
        if getattr(self, 'routing_policy', 'flexible') == 'flexible':
            return self._truck_local_search_fast(max_passes)
        best_total = self.truck_completion_time(self.solution)
        for _ in range(max_passes):
            improved = False
            for idx in range(1, len(self.solution) - 1):
                node = self.solution[idx]
                base = self.solution[:idx] + self.solution[idx + 1:]
                for pos in range(1, len(base)):
                    if pos == idx:
                        continue
                    trial = self.apply_routing_policy(base[:pos] + [node] + base[pos:])
                    total = self.truck_completion_time(trial)
                    if total < best_total:
                        best_total, self.solution, improved = total, trial, True
                        break
                if improved:
                    break
            if not improved:
                break
        return best_total

    def _truck_local_search_fast(self, max_passes=10):
        names = list(dict.fromkeys(self.solution))
        idx = {n: k for k, n in enumerate(names)}
        n = len(names)
        travel = self.get_travel_time_updated
        T = [[0 if a == b else travel(a, b) for b in names] for a in names]
        W = [self.robo_station_wait_times.get(a, 0) for a in names]
        depot = idx[self.ware_house_name]
        handling = getattr(self, 'rdn_handling_time', 0)

        def completion(route):
            t, first = 0, [-1] * n
            for k in range(len(route) - 1):
                a, b = route[k], route[k + 1]
                arrival = t + T[a][b]
                if b == depot:
                    t = arrival
                elif first[b] < 0:
                    first[b] = arrival
                    t = arrival + handling
                else:
                    ready = first[b] + W[b]
                    t = arrival if arrival >= ready else ready
            return t

        memo = {}

        def completion_memo(route):
            key = tuple(route)
            v = memo.get(key)
            if v is None:
                v = memo[key] = completion(route)
            return v

        sol = [idx[x] for x in self.solution]
        best_total = completion(sol)
        for _ in range(max_passes):
            improved = False
            for i in range(1, len(sol) - 1):
                node = sol[i]
                base = sol[:i] + sol[i + 1:]
                for pos in range(1, len(base)):
                    if pos == i:
                        continue
                    trial = base[:pos] + [node] + base[pos:]
                    total = completion_memo(trial)
                    if total < best_total:
                        best_total, sol, improved = total, trial, True
                        break
                if improved:
                    break
            if not improved:
                break
        self.solution = [names[k] for k in sol]
        return best_total

    def _snapshot(self):
        return marshal.dumps([self.solution, self.all_robo_tours, self.assigned_postions,
                           self.robo_customer_assignment, self.active_robo_stations])

    def _restore(self, snap):
        (self.solution, self.all_robo_tours, self.assigned_postions,
         self.robo_customer_assignment, self.active_robo_stations) = marshal.loads(snap)

    def repair_robo_best_objective(self):
        shortlist = getattr(self, 'app_config', {}).get('best_objective_shortlist', 10)
        for robo_node in self.destroyed_robo_nodes:
            cust = robo_node['customer']
            from_st, from_robo = robo_node['assigned_station'], robo_node['assigned_robo']
            if cust not in self.robo_customer_assignment.get(from_st, {}).get(from_robo, []):
                continue
            base = self._snapshot()
            options = []
            for st in self.all_robo_stations:
                t = self.get_travel_time_updated(st, cust)
                if 2 * t + self.get_service_time(cust) > self.robot_endurance:
                    continue
                empty_tried = False
                for robo in self.all_robo_tours.get(st, {}):
                    if st == from_st and robo == from_robo:
                        continue
                    n_cust = len(self.all_robo_tours[st][robo]['order'])
                    if n_cust >= self.robo_capacity:
                        continue
                    if n_cust == 0:
                        if empty_tried:
                            continue
                        empty_tried = True
                    self._restore(base)
                    self.discard_changes = False
                    self.repair_solution(from_st, from_robo, st, robo, cust)
                    if self.discard_changes:
                        continue
                    self.calculate_wait_time()
                    options.append((self.truck_completion_time(self.apply_routing_policy(self.solution)), self._snapshot()))
            best = None
            options.sort(key=lambda o: o[0])
            for _, snap in options[:shortlist]:
                self._restore(snap)
                self.calculate_wait_time()
                total = self.truck_local_search()
                if best is None or total < best[0]:
                    best = (total, self._snapshot())
            self.discard_changes = False
            self._restore(base if best is None else best[1])
        self.destroyed_robo_nodes = []

    def pop_pickup_occurrence(self, station):
        idx = len(self.solution) - 1 - self.solution[::-1].index(station)
        self.truck_solutiondestroyed_nodes.append(self.solution.pop(idx))

    def random_destroy(self, nodes_to_destroy_count=1):
        for i in range(nodes_to_destroy_count):
            rand_position = random.randint(1, len(self.solution)-2)
            self.truck_solutiondestroyed_nodes.append(self.solution.pop(rand_position))

    def random_repair(self):
        for node in self.truck_solutiondestroyed_nodes:
            rand_insert_position = random.randint(1, len(self.solution)-1)
            self.solution.insert(rand_insert_position ,node)
        self.truck_solutiondestroyed_nodes = []

    def nearest_node_repair(self):
        for from_node in self.truck_solutiondestroyed_nodes:
            least_time = inf
            insert_next_to = None
            candidates = sorted(set(self.solution) - {from_node, self.ware_house_name})
            for to_node in candidates:
                time_taken = self.get_travel_time_updated(from_node, to_node)
                if time_taken < least_time:
                    least_time = time_taken
                    insert_next_to = to_node
            if insert_next_to is not None:
                self.solution.insert(self.solution.index(insert_next_to), from_node)
            elif from_node in self.solution:
                self.solution.insert(self.solution.index(from_node), from_node)
            else:
                self.solution.insert(1, from_node)
        self.truck_solutiondestroyed_nodes = []

    def destroy_node_with_more_return_time(self):
        schedule, _, _ = self.compute_truck_schedule()
        for station, data in sorted(schedule.items(), key=lambda kv: kv[1]["pickup_index"]):
            if data["pickup_arrival"] >= data["ready"]:
                self.truck_solutiondestroyed_nodes.append(self.solution.pop(data["pickup_index"]))
                logger.debug(f"Return-time dominance: removed pickup of {station} (arrival {data['pickup_arrival']} >= ready {data['ready']})")
                return
        stations = sorted(node for node in set(self.solution) if node != self.ware_house_name)
        if stations:
            self.pop_pickup_occurrence(random.choice(stations))

    def destro_waits_at_node(self):
        schedule, _, _ = self.compute_truck_schedule()
        waiting = {st: d for st, d in schedule.items() if d["wait"] > 0}
        if waiting:
            station = max(waiting, key=lambda st: waiting[st]["wait"])
            self.truck_solutiondestroyed_nodes.append(self.solution.pop(waiting[station]["pickup_index"]))
            logger.debug(f"Wait-based removal: removed pickup of {station} (wait {waiting[station]['wait']})")
        else:
            stations = sorted(node for node in set(self.solution) if node != self.ware_house_name)
            if stations:
                self.pop_pickup_occurrence(random.choice(stations))

    def repair_by_waiting_at_stop(self):
        for node in self.truck_solutiondestroyed_nodes:
            remaining_idx = self.solution.index(node)
            best_pos, best_key = None, None
            for pos in range(remaining_idx + 1, len(self.solution)):
                trial = self.solution.copy()
                trial.insert(pos, node)
                schedule, total, _ = self.compute_truck_schedule(trial)
                wait_here = schedule[node]["wait"]
                key = (0 if wait_here == 0 else 1, total)
                if best_key is None or key < best_key:
                    best_key, best_pos = key, pos
            self.solution.insert(best_pos, node)
        self.truck_solutiondestroyed_nodes = []

    def best_position_repair(self):
        for node in self.truck_solutiondestroyed_nodes:
            best_pos, best_total = None, None
            for pos in range(1, len(self.solution)):
                trial = self.solution.copy()
                trial.insert(pos, node)
                _, total, _ = self.compute_truck_schedule(trial)
                if best_total is None or total < best_total:
                    best_total, best_pos = total, pos
            self.solution.insert(best_pos, node)
        self.truck_solutiondestroyed_nodes = []

    def exchange_random_nodes(self):
        pos1, pos2 = random.sample(range(1, len(self.solution)-1),2)
        self.solution[pos1], self.solution[pos2] = self.solution[pos2], self.solution[pos1]

    def destroy_operator_for_node_exchange(self):
        self.exchange_random_nodes()

    def repair_operator_for_node_exchange(self):
        logger.info("Skipping Repair since Destroy and repair are coupled together.")

    def validate_robo_assignments(self):
        assign_history = {}
        violations = {}
        validity = True
        assigned_customers_count = 0
        for station, customers in self.assigned_postions.items():
            for customer in customers:
                assigned_customers_count += 1
                if assign_history.get(customer):
                    logger.info('One customer can only be visited by once')
                    violations[customer] = 'Multiple Assignments'
                    validity = False
                else:
                    assign_history[customer] = 1

        if assigned_customers_count < len(self.all_customers):
            for customer in self.all_customers:
                if assign_history.get(customer):
                    pass
                else:
                    violations[customer] = 'No Assignment'
                    validity = False
        return validity, violations

    def validate_robo_solutions(self):
        visit_history = {}
        violations = {}
        is_valid = True
        for robo_station, robo_paths in self.all_robo_tours.copy().items():
            robo_paths = robo_paths.copy()
            start_stop_node = robo_station
            assigned_customers = self.assigned_postions.get(start_stop_node).copy()
            assigned_customers = {customer:1 for customer in assigned_customers}
            visit_history = {}
            for robo, robo_path in robo_paths.copy().items():
                robo_path = robo_path['tour'].copy()
                start_node = robo_path.pop(0)
                stop_node = robo_path.pop(-1)
                if (start_node !=start_stop_node) or (start_node != stop_node):
                    logger.error("invalid path")
                    violations[start_stop_node] = f"Root - Invalid path - {robo_path}"  
                    is_valid = False
                else:
                    for node in robo_path:
                        if node != robo_station:
                            if visit_history.get(node):
                                violations[f"{start_stop_node} - {node} " ] = f"Multiple visits" 
                                is_valid = False
                            else:
                                visit_history[node] = 1
                                assigned_customers.pop(node)
                        else:
                            violations[f"{start_stop_node} - {robo}"] = "Mid-tour RDN return (multiple sub-tours)"
                            is_valid = False
            if len(assigned_customers):
                violations[str(list(assigned_customers.keys()))] = 'Customer : No visits' 
                is_valid = False
        return is_valid, violations

    def destroy_random_robo_solution(self):
        candidate_stations = [
            s for s in self.all_robo_tours.keys()
            if self.assigned_postions.get(s)
        ]

        if not candidate_stations:
            logger.warning("No robo station with assigned customers. Skipping destroy_random_robo_solution.")
            return

        selected_robo_station = random.choice(candidate_stations)

        station_data = self.all_robo_tours[selected_robo_station].copy()
        robos = list(station_data.keys())
        no_of_robots = len(robos)

        if no_of_robots:
            selected_robo = random.choice(robos)
            while len(station_data[selected_robo]['order']) == 0:
                if all(len(station_data[r]['order']) == 0 for r in robos):
                    logger.warning(
                        f"All robots at {selected_robo_station} have empty tours. Skipping destroy_random_robo_solution."
                    )
                    return
                selected_robo = random.choice(robos)

            robo_visit_order = station_data[selected_robo]['order'].copy()
            visit_length = len(robo_visit_order)
            pop_index = random.choice(range(visit_length))
            popped_node = robo_visit_order.pop(pop_index)

            self.destroyed_robo_nodes.append({
                'customer': popped_node,
                "assigned_station": selected_robo_station,
                "assigned_robo": selected_robo
            })


    def destroy_node_with_farthest_customer(self):
        travel_times = {}
        for robo_station, assigned_customers in self.assigned_postions.items():
            for customer in assigned_customers:
                distance = self.get_travel_time_updated(robo_station, customer)
                travel_times[(robo_station, customer)] = distance
        selected_pair = sorted(travel_times.items(), key = lambda k : k[1], reverse=True)[0][0]
        selected_customer = selected_pair[1]
        selected_robo_station = selected_pair[0]
        for robo, robo_assignments in self.robo_customer_assignment[selected_robo_station].items():
            if selected_customer in robo_assignments:
                selected_robo = robo
                break
        self.destroyed_robo_nodes.append({'customer': selected_customer, "assigned_station" : selected_robo_station, "assigned_robo": selected_robo})

    def destroy_node_with_high_travel_time(self, *, select_random_station=False):

        if select_random_station:
            selected_robo_station = random.choice(list(self.all_robo_tours.keys()))
            while len(self.assigned_postions[selected_robo_station]) == 0:
                selected_robo_station = random.choice(list(self.all_robo_tours.keys()))
        else:
            selected_robo_station = max(self.robo_station_wait_times.items(), key=lambda k: k[1])[0]
            while len(self.assigned_postions[selected_robo_station]) == 0:
                selected_robo_station = random.choice(list(self.all_robo_tours.keys()))

        selected_robo = random.choice(list(self.all_robo_tours[selected_robo_station].keys()))
        while len(self.all_robo_tours[selected_robo_station][selected_robo]['order']) == 0:
            selected_robo = random.choice(list(self.all_robo_tours[selected_robo_station].keys()))

        assigned_customers = self.all_robo_tours[selected_robo_station][selected_robo]['order'].copy()

        max_dist = -1
        selected_customer = None

        for customer in assigned_customers:
            travel_time_from_station = self.get_travel_time_updated(selected_robo_station, customer)
            if travel_time_from_station is None:
                continue
            if travel_time_from_station > max_dist:
                max_dist = travel_time_from_station
                selected_customer = customer

        if selected_customer is None:
            logger.error(
                f"[destroy_node_with_high_travel_time] No valid customer found at station {selected_robo_station}. Skipping operator."
            )
            return

        logger.debug(f"destroyed node - {selected_robo_station}")
        logger.debug(f"destroyed customer - {selected_customer}")

        self.destroyed_robo_nodes.append({
            'customer': selected_customer,
            "assigned_station": selected_robo_station,
            "assigned_robo": selected_robo
        })

    def get_nearest_station_to_a_customer(self, customer):
        lowest_time = inf
        second_lowest_time = inf
        selected_station = ''
        secondary_station = ''
        for robo_station in self.all_robo_stations:
            travel_time = self.get_travel_time_updated(robo_station, customer)
            if 2*(travel_time) + self.get_service_time(customer) > self.robot_endurance:
                pass
            elif travel_time < lowest_time:
                lowest_time, second_lowest_time = travel_time, lowest_time
                selected_station, secondary_station = robo_station, selected_station
            elif travel_time < second_lowest_time:
                second_lowest_time = travel_time
                secondary_station = robo_station
        return [[lowest_time, selected_station], [second_lowest_time, secondary_station]]

    def calculate_travel_time(self, tour):
        travel_time=0
        for i in range(len(tour)-1):
            travel_time= travel_time+ self.robot_traveling_times.get((tour[i],tour[i+1]))
        travel_time += sum(self.get_service_time(n) for n in tour if n[0] == 'C')
        return travel_time


    def update_robo_route_order_n_tour(self, station, robo, customer, method="shortest_path"):


        current_order = self.all_robo_tours[station][robo]["order"].copy()

        if len(current_order) == 0:
            new_order = [customer]
            new_tour, dropped = self.build_single_tour(station, new_order)
            if (not dropped) and self.calculate_travel_time(new_tour) <= self.robot_endurance:
                self.all_robo_tours[station][robo]["order"] = new_order
                self.all_robo_tours[station][robo]["tour"] = new_tour
                self.all_robo_tours[station][robo]["length"] = len(new_order)
                return True
            else:
                logger.debug(f"Cannot insert {customer} in empty tour of {station}-{robo} (endurance fail).")
                return False

        best_order = None
        best_tour = None
        best_time = float("inf")

        for pos in range(len(current_order) + 1):
            trial_order = current_order.copy()
            trial_order.insert(pos, customer)

            trial_tour, dropped = self.build_single_tour(station, trial_order)
            if dropped:
                continue
            t_time = self.calculate_travel_time(trial_tour)

            if t_time > self.robot_endurance:
                continue

            if len(trial_order) > self.robo_capacity:
                continue

            if t_time < best_time:
                best_time = t_time
                best_order = trial_order
                best_tour = trial_tour

        if best_order is None:
            logger.debug(f"No feasible insertion found for {customer} at {station}-{robo}.")
            return False

        self.all_robo_tours[station][robo]["order"] = best_order
        self.all_robo_tours[station][robo]["tour"] = best_tour
        self.all_robo_tours[station][robo]["length"] = len(best_order)
        return True

    def sync_station_activation(self, station):
        has_customers = len(self.assigned_postions.get(station, [])) > 0
        in_route = station in self.solution
        if has_customers and not in_route:
            self.solution.insert(1, station)
            self.solution.insert(len(self.solution) - 1, station)
            if station not in self.active_robo_stations:
                self.active_robo_stations.append(station)
            logger.info(f"Station {station} activated - truck visits added to the route")
        elif (not has_customers) and in_route:
            self.solution = [node for node in self.solution if node != station]
            if station in self.active_robo_stations:
                self.active_robo_stations.remove(station)
            logger.info(f"Station {station} deactivated - truck visits removed from the route")

    def repair_solution(self, destroyed_from_robo_station, destroyed_from_robo, assign_to_robo_station, assign_to_robo, destroyed_node):
        destroyed_from_station_data = self.all_robo_tours[destroyed_from_robo_station].copy()
        destroyed_from_robo_data = destroyed_from_station_data[destroyed_from_robo].copy()
        visit_order = destroyed_from_robo_data['order'].copy()
        popped_node = visit_order.pop(visit_order.index(destroyed_node))

        if popped_node == destroyed_node:
            pass
        else:
            logger.error("Popped node different than destroyed node")

        rebuilt_tour, dropped = self.build_single_tour(destroyed_from_robo_station, visit_order)
        if dropped:
            logger.debug(f"Single-tour rebuild infeasible after removing {destroyed_node} from {destroyed_from_robo}. Discarding move.")
            self.discard_changes = True
            return
        self.all_robo_tours[destroyed_from_robo_station][destroyed_from_robo]['order'] = visit_order.copy()
        self.all_robo_tours[destroyed_from_robo_station][destroyed_from_robo]['tour'] = rebuilt_tour
        self.all_robo_tours[destroyed_from_robo_station][destroyed_from_robo]['length'] = len(visit_order)


        assigments = self.assigned_postions[destroyed_from_robo_station].copy()
        popped_assignment = assigments.pop(assigments.index(destroyed_node))

        if popped_assignment == destroyed_node:
            pass
        else:
            logger.error("Popped ASSIGMENT different than destroyed node")

        self.assigned_postions[destroyed_from_robo_station] = assigments.copy()

        robo_assignment = self.robo_customer_assignment[destroyed_from_robo_station][destroyed_from_robo].copy()
        popped_assignment = robo_assignment.pop(robo_assignment.index(destroyed_node))

        if popped_assignment == destroyed_node:
            pass
        else:
            logger.error("Popped ASSIGMENT different than destroyed node")
        self.robo_customer_assignment[destroyed_from_robo_station][destroyed_from_robo] = robo_assignment.copy()


        if assign_to_robo_station in self.all_robo_tours:

            assigments = self.assigned_postions[assign_to_robo_station].copy()
            assigments.append(destroyed_node)
            self.assigned_postions[assign_to_robo_station] = assigments.copy()


            robo_assignment = self.robo_customer_assignment[assign_to_robo_station][assign_to_robo].copy()
            robo_assignment.append(destroyed_node)
            self.robo_customer_assignment[assign_to_robo_station][assign_to_robo] = robo_assignment.copy()
        else:
            self.assigned_postions[assign_to_robo_station]=[destroyed_node]

            self.robo_customer_assignment[assign_to_robo_station]={}
            self.robo_customer_assignment[assign_to_robo_station][assign_to_robo]=[destroyed_node]
        inserted = self.update_robo_route_order_n_tour(assign_to_robo_station, assign_to_robo, destroyed_node, "shortest_path")
        if not inserted:
            logger.debug(f"Insertion of {destroyed_node} at {assign_to_robo_station}-{assign_to_robo} infeasible. Discarding move.")
            self.discard_changes = True
            return
        self.sync_station_activation(destroyed_from_robo_station)
        self.sync_station_activation(assign_to_robo_station)

    def assign_new_robostation(self,destroyed_node):
        stations = self.all_robo_stations
        assign_to_robo_station = random.choice(stations)
        dist=self.get_travel_time_updated(assign_to_robo_station, destroyed_node)
        while (2*dist) + self.get_service_time(destroyed_node) > self.robot_endurance:
            assign_to_robo_station = random.choice(stations)
            dist=self.get_travel_time_updated(assign_to_robo_station, destroyed_node)
        return assign_to_robo_station

    def assign_new_robostation1(self, destroyed_node):
        while True:
            assign_to_robo_station = random.choice(self.all_robo_stations)
            dist = self.get_travel_time_updated(assign_to_robo_station, destroyed_node)
            if 2 * dist + self.get_service_time(destroyed_node) <= self.robot_endurance:
                return assign_to_robo_station

    def assign_new_robo(self, destroyed_node, assign_to_robo_station):
        robos = list(self.all_robo_tours[assign_to_robo_station].keys())
        if len(robos)>0:
            random.shuffle(robos)
            for robo in robos:
                temp_tour = self.all_robo_tours[assign_to_robo_station][robo]['tour'].copy()
                if destroyed_node not in temp_tour:
                    insert_position = random.randint(1, len(temp_tour)-1)
                    temp_tour.insert(insert_position, destroyed_node)
                t_time=self.calculate_travel_time(temp_tour)
                if t_time <= self.robot_endurance and (len(temp_tour)-2)<=self.robo_capacity:
                    return assign_to_robo_station, robo
        all_stations=self.all_robo_stations.copy()
        random.shuffle(all_stations)
        for station in all_stations:
            if station in self.all_robo_tours:
                robos = list(self.all_robo_tours[station].keys())
                if len(robos)>0:
                    random.shuffle(robos)
                    for robo in robos:
                        temp_tour = self.all_robo_tours[station][robo]['tour'].copy()
                        if destroyed_node not in temp_tour:
                            insert_position = random.randint(1, len(temp_tour)-1)
                            temp_tour.insert(insert_position, destroyed_node)
                        t_time=self.calculate_travel_time(temp_tour)
                        if t_time <= self.robot_endurance and (len(temp_tour)-2)<=self.robo_capacity:
                            return station, robo
            else:
                if 2*self.get_travel_time_updated(station, destroyed_node) + self.get_service_time(destroyed_node) <= self.robot_endurance:
                    robo=station+'_robo_1'
                    return station, robo
                else:
                    pass

        robo = random.choice(list(self.all_robo_tours[assign_to_robo_station].keys()))
        return assign_to_robo_station, robo

    def repair_robo_solutions(self,*, reassignment):
        for robo_node in self.destroyed_robo_nodes:
            destroyed_from_robo_station = robo_node['assigned_station']
            destroyed_from_robo = robo_node['assigned_robo']
            destroyed_node = robo_node['customer']

            self.validate_station_structure(destroyed_from_robo_station)

            assign_to_robo_station = destroyed_from_robo_station
            assign_to_robo = destroyed_from_robo
            if reassignment == 'same':
                pass

            elif reassignment == 'random':
                assign_to_robo_station=self.assign_new_robostation(destroyed_node)
                if assign_to_robo_station in self.all_robo_tours:
                    assign_to_robo_station,assign_to_robo = self.assign_new_robo(destroyed_node,assign_to_robo_station)
                else:
                    assign_to_robo = assign_to_robo_station+'_robo_1'


            elif reassignment == 'partial':

                if 2*(self.get_travel_time_updated(assign_to_robo_station, destroyed_node)) + self.get_service_time(destroyed_node) > self.robot_endurance:
                    assign_to_robo_station=self.assign_new_robostation(destroyed_node)

                if assign_to_robo_station in self.all_robo_tours:
                    robos_of_station = list(self.all_robo_tours[assign_to_robo_station].keys())
                    if len(robos_of_station) >= 2: 
                        sample_robos = random.sample( robos_of_station,k =2)

                        temp_tour=self.all_robo_tours[assign_to_robo_station][sample_robos[0]]['tour'].copy()
                        temp_tour1=self.all_robo_tours[assign_to_robo_station][sample_robos[1]]['tour'].copy()
                        if destroyed_node not in temp_tour:
                            insert_position = random.randint(1, len(temp_tour)-1)
                            temp_tour.insert(insert_position, destroyed_node)
                        if destroyed_node not in temp_tour1:
                            insert_position = random.randint(1, len(temp_tour1)-1)
                            temp_tour1.insert(insert_position, destroyed_node)
                        tour_time1 = self.calculate_travel_time(temp_tour)
                        tour_time2 = self.calculate_travel_time(temp_tour1)
                        if tour_time1<=self.robot_endurance and (len(temp_tour)-2)<=self.robo_capacity:
                            assign_to_robo=sample_robos[0]
                        elif tour_time2<=self.robot_endurance and (len(temp_tour1)-2)<=self.robo_capacity:
                            assign_to_robo=sample_robos[1]
                        else:
                            assign_to_robo = destroyed_from_robo  
                    else:
                        assign_to_robo = destroyed_from_robo
                        assign_to_robo_station=destroyed_from_robo_station
                        logger.debug("Only one robo available at target station. Repair will happen to the same robo")

                else:
                    assign_to_robo = assign_to_robo_station+'_robo_1'

            elif reassignment == 'cust_reassign':
                proximity_stations_data = self.get_nearest_station_to_a_customer(destroyed_node)
                assign_to_robo_station = proximity_stations_data[0][1]
                if destroyed_from_robo_station == assign_to_robo_station:
                    lowest_time = proximity_stations_data[0][0]
                    second_lowest_time = proximity_stations_data[1][0]
                    if (second_lowest_time - lowest_time)/100 < 0.1:
                        assign_to_robo_station = proximity_stations_data[1][1]
                else:
                    pass
                if assign_to_robo_station in self.all_robo_tours:
                    assign_to_robo_station,assign_to_robo = self.assign_new_robo(destroyed_node,assign_to_robo_station)
                else:
                    assign_to_robo = assign_to_robo_station+'_robo_1'


            self.validate_station_structure(assign_to_robo_station)

            self.repair_solution(destroyed_from_robo_station, destroyed_from_robo, assign_to_robo_station, assign_to_robo, destroyed_node)

    def repair_robo_solution_random(self):
        self.repair_robo_solutions(reassignment="random")
        self.destroyed_robo_nodes = []

    def repair_robo_solution_partial(self):
        self.repair_robo_solutions(reassignment="partial")
        self.destroyed_robo_nodes = []

    def repair_robo_solution_reassign(self):
        self.repair_robo_solutions(reassignment="cust_reassign")
        self.destroyed_robo_nodes = []

    def find_relocation_target(self, customer, exclude_station, only_stations=None):
        combos = []
        pool = self.all_robo_stations if only_stations is None else only_stations
        for st in pool:
            if st == exclude_station:
                continue
            t = self.get_travel_time_updated(st, customer)
            if t is None or 2 * t + self.get_service_time(customer) > self.robot_endurance:
                continue
            combos.append((t, st))
        combos.sort(key=lambda item: item[0])
        for _, st in combos:
            for robo in self.all_robo_tours.get(st, {}):
                order = self.all_robo_tours[st][robo]['order']
                if len(order) >= self.robo_capacity:
                    continue
                for pos in range(len(order) + 1):
                    trial = order.copy()
                    trial.insert(pos, customer)
                    tour, dropped = self.build_single_tour(st, trial)
                    if not dropped:
                        return (st, robo)
        return None

    def destroy_station_closure(self):
        active = [st for st in self.all_robo_stations if self.assigned_postions.get(st)]
        if len(active) <= 1:
            self.discard_changes = True
            return
        sample = random.sample(active, min(2, len(active)))
        station = min(sample, key=lambda st: len(self.assigned_postions[st]))
        moves = [(robo, cust) for robo, lst in self.robo_customer_assignment[station].items() for cust in list(lst)]
        for robo, cust in moves:
            target = self.find_relocation_target(cust, exclude_station=station)
            if target is None:
                self.discard_changes = True
                return
            self.repair_solution(station, robo, target[0], target[1], cust)
            if self.discard_changes:
                return

    def repair_station_closure(self):
        logger.debug("Skipping repair - station closure is a coupled operator.")

    def destroy_station_swap(self):
        active = [st for st in self.all_robo_stations if self.assigned_postions.get(st)]
        inactive = [st for st in self.all_robo_stations if not self.assigned_postions.get(st)]
        if not active or not inactive:
            self.discard_changes = True
            return
        source = random.choice(active)
        target = random.choice(inactive)
        moves = [(robo, cust) for robo, lst in self.robo_customer_assignment[source].items() for cust in list(lst)]
        for robo, cust in moves:
            dest = self.find_relocation_target(cust, exclude_station=source, only_stations=[target])
            if dest is None:
                self.discard_changes = True
                return
            self.repair_solution(source, robo, dest[0], dest[1], cust)
            if self.discard_changes:
                return

    def repair_station_swap(self):
        logger.debug("Skipping repair - station swap is a coupled operator.")

    def destroy_load_imbalance(self):
        schedule, _, _ = self.compute_truck_schedule()
        waiting = {st: d for st, d in schedule.items() if d["wait"] > 0}
        if waiting:
            station = max(waiting, key=lambda st: waiting[st]["wait"])
        else:
            active = [st for st in self.all_robo_stations if self.assigned_postions.get(st)]
            if not active:
                self.discard_changes = True
                return
            station = random.choice(active)

        robos = self.all_robo_tours.get(station, {})
        if len(robos) < 2:
            self.discard_changes = True
            return

        busiest_name = max(robos, key=lambda r: self.calculate_travel_time(robos[r]['tour']))
        least_busy_name = min(robos, key=lambda r: self.calculate_travel_time(robos[r]['tour']))
        if busiest_name == least_busy_name or not robos[busiest_name]['order']:
            self.discard_changes = True
            return

        current_makespan = max(self.calculate_travel_time(d['tour']) for d in robos.values())
        other_max = max((self.calculate_travel_time(d['tour']) for name, d in robos.items()
                          if name not in (busiest_name, least_busy_name)), default=0)

        best = None
        for cust in robos[busiest_name]['order']:
            src_order = [c for c in robos[busiest_name]['order'] if c != cust]
            src_tour, src_dropped = self.build_single_tour(station, src_order)
            if src_dropped:
                continue
            dest_order = robos[least_busy_name]['order']
            if len(dest_order) >= self.robo_capacity:
                continue
            for pos in range(len(dest_order) + 1):
                trial_dest = dest_order.copy()
                trial_dest.insert(pos, cust)
                dest_tour, dest_dropped = self.build_single_tour(station, trial_dest)
                if dest_dropped:
                    continue
                new_makespan = max(other_max, self.calculate_travel_time(src_tour), self.calculate_travel_time(dest_tour))
                if new_makespan < current_makespan and (best is None or new_makespan < best[0]):
                    best = (new_makespan, cust, src_order, src_tour, trial_dest, dest_tour)

        if best is None:
            self.discard_changes = True
            return

        _, cust, src_order, src_tour, dest_order, dest_tour = best
        self.all_robo_tours[station][busiest_name] = {"tour": src_tour, "order": src_order, "length": len(src_order)}
        self.all_robo_tours[station][least_busy_name] = {"tour": dest_tour, "order": dest_order, "length": len(dest_order)}
        self.robo_customer_assignment[station][busiest_name] = src_order.copy()
        self.robo_customer_assignment[station][least_busy_name] = dest_order.copy()
        logger.debug(f"Load balance: moved {cust} from {busiest_name} to {least_busy_name} at {station}")

    def repair_load_balance(self):
        logger.debug("Skipping repair - load balancing is a coupled operator.")

    def destroy_related_customers(self, cluster_size=3):
        all_assigned = [(st, cust) for st, custs in self.assigned_postions.items() for cust in custs]
        if not all_assigned:
            return
        seed_station, seed_cust = random.choice(all_assigned)
        candidates = []
        for st, cust in all_assigned:
            if cust == seed_cust:
                continue
            d = self.get_travel_time_updated(seed_cust, cust)
            if d is not None:
                candidates.append((d, st, cust))
        candidates.sort(key=lambda item: item[0])
        cluster = [(seed_station, seed_cust)] + [(st, c) for _, st, c in candidates[:cluster_size - 1]]

        for st, cust in cluster:
            for robo, lst in self.robo_customer_assignment.get(st, {}).items():
                if cust in lst:
                    self.destroyed_robo_nodes.append({'customer': cust, "assigned_station": st, "assigned_robo": robo})
                    break

    def destroy_customer_swap(self):
        active = [st for st in self.all_robo_stations if self.assigned_postions.get(st)]
        if len(active) < 2:
            self.discard_changes = True
            return
        st_a, st_b = random.sample(active, 2)
        cust_a = random.choice(self.assigned_postions[st_a])
        cust_b = random.choice(self.assigned_postions[st_b])
        robo_a = next(r for r, lst in self.robo_customer_assignment[st_a].items() if cust_a in lst)
        robo_b = next(r for r, lst in self.robo_customer_assignment[st_b].items() if cust_b in lst)

        base_order_a = [c for c in self.all_robo_tours[st_a][robo_a]['order'] if c != cust_a]
        base_order_b = [c for c in self.all_robo_tours[st_b][robo_b]['order'] if c != cust_b]

        def best_insertion(station, base_order, customer):
            best = None
            for pos in range(len(base_order) + 1):
                trial = base_order.copy()
                trial.insert(pos, customer)
                tour, dropped = self.build_single_tour(station, trial)
                if dropped:
                    continue
                t_time = self.calculate_travel_time(tour)
                if best is None or t_time < best[0]:
                    best = (t_time, trial, tour)
            return best

        best_a = best_insertion(st_a, base_order_a, cust_b)
        best_b = best_insertion(st_b, base_order_b, cust_a)
        if best_a is None or best_b is None:
            self.discard_changes = True
            return

        _, order_a, tour_a = best_a
        _, order_b, tour_b = best_b
        self.all_robo_tours[st_a][robo_a] = {"tour": tour_a, "order": order_a, "length": len(order_a)}
        self.all_robo_tours[st_b][robo_b] = {"tour": tour_b, "order": order_b, "length": len(order_b)}
        self.robo_customer_assignment[st_a][robo_a] = order_a.copy()
        self.robo_customer_assignment[st_b][robo_b] = order_b.copy()
        self.assigned_postions[st_a] = [c for c in self.assigned_postions[st_a] if c != cust_a] + [cust_b]
        self.assigned_postions[st_b] = [c for c in self.assigned_postions[st_b] if c != cust_b] + [cust_a]
        logger.debug(f"Customer swap: {cust_a}({st_a}) <-> {cust_b}({st_b})")

    def repair_customer_swap(self):
        logger.debug("Skipping repair - customer swap is a coupled operator.")

    def destroy_segment_2opt(self):
        sol = self.solution
        n = len(sol)
        if n < 5:
            return
        _, base_total, _ = self.compute_truck_schedule(sol)
        best_gain = 0
        best_i, best_j = None, None
        for i in range(1, n - 2):
            for j in range(i + 1, n - 1):
                trial = sol[:i] + sol[i:j + 1][::-1] + sol[j + 1:]
                _, total, _ = self.compute_truck_schedule(trial)
                gain = base_total - total
                if gain > best_gain:
                    best_gain, best_i, best_j = gain, i, j
        if best_i is not None:
            self.solution = sol[:best_i] + sol[best_i:best_j + 1][::-1] + sol[best_j + 1:]

    def repair_segment_2opt(self):
        logger.debug("Skipping repair - 2-opt segment reversal is a coupled operator.")

    def k_opt_destroy_operator(self):
        sol_len = len(self.solution)
        for i in range(sol_len - 4):

            for j in range(i+2, sol_len-2):
                sol = self.solution.copy()
                prev_time = self.calulate_time(sol.copy())
                path_1 = self.solution[i: i+2]
                path_1_index = [i, i+1] 

                path_2 = self.solution[j: j+2]
                path_2_index = [j, j+1]
                sol.pop(path_2_index[0])
                sol.insert(path_1_index[0]+1, path_2[0])

                sol.pop(path_2_index[1])
                sol.insert(path_1_index[1]+2, path_2[1])

                new_time = self.calulate_time(sol.copy())

                if new_time < prev_time:
                    self.solution = sol.copy()
                    return ''

    def k_opt_repair_pair(self):
        pass
