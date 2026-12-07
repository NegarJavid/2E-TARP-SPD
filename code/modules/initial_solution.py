from cmath import inf
import random
import yaml
import ast
import math
import numpy as np
import pandas as pd
from modules.Logger import logger
from modules.visualize import VerovizHelpers

nodesArray = []
with open("./data/nodes_data.txt", "r") as f:
  for line in f:
    nodesArray.append(ast.literal_eval(line))

class InitialSolution():
    def __init__(self):
        robo_config_fp = open("./data/robo_config.yml","r")
        try:
            robo_config = yaml.safe_load(robo_config_fp)
        except yaml.YAMLError as exc:
            logger.error("Failed to load robo config", exc_info=True)

        all_nodes = nodesArray
        self.nodes_array = nodesArray
        self.randomness = True
        self.solution_space = []
        self.skipped_nodes = {}
        self.robo_capacity = robo_config['robot_capacity']
        self.robo_count_limit = robo_config['robo_limit']
        self.robot_endurance= robo_config['robot_endurance']
        self.service_time = robo_config.get('customer_service_time', 0)
        self.rdn_handling_time = robo_config.get('rdn_handling_time', 0)
        if robo_config['data']==0:
            self.filter_nodes(all_nodes)
        elif robo_config['data']==1:
            all_nodes1=self.node_cols
            self.filter_nodes1(all_nodes1)
        self.construct_initial_solution()
        for st in self.all_robo_stations:

            if st not in self.assigned_postions:
                self.assigned_postions[st] = []

            if st not in self.robo_customer_assignment:
                self.robo_customer_assignment[st] = {}

            for r in range(1, self.robo_count_limit + 1):
                robo_name = f"{st}_robo_{r}"
                if robo_name not in self.robo_customer_assignment[st]:
                    self.robo_customer_assignment[st][robo_name] = []

    def filter_nodes(self,nodes_data):
        self.customers = []
        self.all_customers = []
        self.robo_stations = []
        self.all_robo_stations = []
        self.ware_house = {}

        for node in nodes_data:
            if node['nodeType'] =='Customer':
                self.customers.append(node)
                self.all_customers.append(node['nodeName'])
            elif node['nodeType'] =='RoboStation':
                self.robo_stations.append(node)
                self.all_robo_stations.append(node['nodeName'])
            elif node['nodeType'] == 'WareHouse':
                self.ware_house = node
                self.ware_house_name = node['nodeName']
        if (not len(self.customers)) or (not len(self.customers)) or (not len(self.ware_house)):
            logger.error('Invalid nodes data')

    def filter_nodes1(self, all_nodes1):
        self.customers = []
        self.all_customers = []
        self.robo_stations = []
        self.all_robo_stations = []
        self.ware_house = {}

        for node in all_nodes1:
            if node[0] =='C':
                self.all_customers.append(node)
            elif node[0] =='R':
                self.all_robo_stations.append(node)
            elif node[0] == 'W':
                self.ware_house_name = node


    def get_solution(self, depo, remaining_nodes ,visit_twice=True ,skip_nodes = False):
        solution = [depo,]
        random.shuffle(remaining_nodes)
        nodes_skipped ={}
        if skip_nodes:
            nodes_skipped[remaining_nodes.pop()] = 1
        if self.randomness:
            random.shuffle(remaining_nodes)
        solution.extend(remaining_nodes)
        if visit_twice:
            if self.randomness:
                random.shuffle(remaining_nodes)
            solution.extend(remaining_nodes)
        solution.append(depo)
        return solution, nodes_skipped

    def assign_customer_to_station(self):
        self.assigned_postions = {}
        no_of_stations = len(self.all_robo_stations)
        assigned_postions = list((self.all_customers[i::no_of_stations] for i in range(no_of_stations)))
        for i in range(len(self.all_robo_stations)):
            self.assigned_postions[self.all_robo_stations[i]] = assigned_postions[i]

    def assign_customer_to_station1(self):
        self.assigned_postions = {}
        no_of_stations = len(self.all_robo_stations)
        for i in range(len(self.all_customers)):
            t_times=[]
            for j in range(len(self.all_robo_stations)):
                t_times.append(self.robot_traveling_times.get((self.all_customers[i], self.all_robo_stations[j])))
            x=t_times.index(min(t_times))
            if self.all_robo_stations[x] in self.assigned_postions:
                self.assigned_postions[self.all_robo_stations[x]].append(self.all_customers[i])
            else:
                self.assigned_postions[self.all_robo_stations[x]] = []
                self.assigned_postions[self.all_robo_stations[x]].append(self.all_customers[i])

    def updated_generate_robo_customer_assignment(self, robo_assignments):
        robo_customer_assignment = {}
        for robo_station, assignments in robo_assignments.copy().items():
            assignments = assignments.copy()
            max_robos = self.robo_count_limit
            robo_name_prefix = f"{robo_station}_robo_"
            if len(assignments) > max_robos:
                robo_map_len = max_robos
            else:
                robo_map_len = len(assignments)
            customer_robo_map = {f"{robo_name_prefix}{x}":[] for x in range(1, robo_map_len+1)}
            robo_index = 0
            for customer in assignments:
                if robo_index == max_robos:
                    robo_index = 1
                else:
                    robo_index += 1
                assigned_customers = customer_robo_map[f"{robo_name_prefix}{robo_index}"]
                assigned_customers.append(customer)
            robo_customer_assignment[robo_station] = customer_robo_map.copy()
        self.robo_customer_assignment = robo_customer_assignment.copy()
        logger.debug(f"robo_customer_assignment - {self.robo_customer_assignment}")

    def generate_robo_tour_from_order(self, order, robo_station, robo):
        robo_sol = []
        robo_sol.append(robo_station)
        capacity_limit = 0
        for customer in order:
            if capacity_limit == self.robo_capacity:
                robo_sol.append(robo_station)
                capacity_limit = 0
            robo_sol.append(customer)
            capacity_limit+=1
        robo_sol.append(robo_station)
        return robo_sol.copy()

    def generate_robo_tour_from_order1(self, order, robo_station, robo):
        robo_sol = []
        robo_sol.append(robo_station)
        capacity_limit = 0
        total_dist_covered=0
        for customer in range(len(order)):
            if capacity_limit < self.robo_capacity and total_dist_covered+(self.robot_traveling_times.get((order[customer],robo_station)))+(self.robot_traveling_times.get((robo_sol[len(robo_sol)-1],order[customer])))<=self.robot_endurance:
                total_dist_covered=total_dist_covered+(self.robot_traveling_times.get((robo_sol[len(robo_sol)-1],order[customer])))
                robo_sol.append(order[customer])
                capacity_limit+=1
            else:
                if len(robo_sol)==1:
                    logger.error('Distance from ' + robo_station +'to '+order[customer] +" larger than the endurance")
                else:
                    robo_sol.append(robo_station)
                    if (self.robot_traveling_times.get((order[customer],robo_station))+self.robot_traveling_times.get((robo_station, order[customer])))>self.robot_endurance:
                        logger.error('Distance from ' + robo_station +'to '+order[customer] +" larger than the endurance")
                    else:
                        robo_sol.append(order[customer])
                        capacity_limit = 1
                        total_dist_covered=self.robot_traveling_times.get((order[customer],robo_station))

        robo_sol.append(robo_station)
        return robo_sol.copy()

    def generate_robo_tour_from_order2(self, order, robo_station, robo):
        robo_sol = []
        robo_sol.append(robo_station)
        capacity_limit = 0
        total_dist_covered=0
        c=0
        for customer in range(len(order)):
            if capacity_limit < self.robo_capacity and customer<len(order)-1 and total_dist_covered+(self.robot_traveling_times.get((order[customer],order[customer+1])))+(self.robot_traveling_times.get((robo_sol[len(robo_sol)-1],order[customer])))<=self.robot_endurance:
                total_dist_covered=total_dist_covered+(self.robot_traveling_times.get((robo_sol[len(robo_sol)-1],order[customer])))
                robo_sol.append(order[customer])
                capacity_limit+=1
            elif capacity_limit < self.robo_capacity and customer==len(order)-1 and total_dist_covered+(self.robot_traveling_times.get((order[customer],robo_station)))+(self.robot_traveling_times.get((robo_sol[len(robo_sol)-1],order[customer])))<=self.robot_endurance:
                robo_sol.append(order[customer])
                total_dist_covered=0
                capacity_limit=0
            elif capacity_limit < self.robo_capacity and total_dist_covered+(self.robot_traveling_times.get((order[customer],robo_station)))+(self.robot_traveling_times.get((robo_sol[len(robo_sol)-1],order[customer])))<=self.robot_endurance:
                robo_sol.append(order[customer])
                robo_sol.append(robo_station)
                total_dist_covered=0
                capacity_limit=0
            else:
                if len(robo_sol)==1:
                    logger.error('Distance from ' + robo_station +'to '+order[customer] +" larger than the endurance")
                else:
                    if total_dist_covered+(self.robot_traveling_times.get((robo_sol[len(robo_sol)-1],robo_station)))<=self.robot_endurance:
                        robo_sol.append(robo_station)
                        if (self.robot_traveling_times.get((order[customer],robo_station))+self.robot_traveling_times.get((robo_station, order[customer])))>self.robot_endurance:
                            logger.error('Distance from ' + robo_station +'to '+order[customer] +" larger than the endurance")
                        else:
                            robo_sol.append(order[customer])
                            capacity_limit = 1
                            total_dist_covered=self.robot_traveling_times.get((order[customer],robo_station))
                    else:
                        robo_sol.remove(robo_sol[len(robo_sol)])
                        if len(robo_sol)==1:
                            logger.error('Distance from ' + robo_station +'to '+order[customer] +" larger than the endurance")

            c=c+1

        robo_sol.append(robo_station)
        return robo_sol.copy()

    def generate_robo_tour_from_order3(self, order, robo_station, robo):

        robo_sol = []
        robo_sol.append(robo_station)
        capacity_limit = 0
        total_dist_covered=0
        customer=0
        while customer<len(order):
            if capacity_limit < self.robo_capacity and customer<len(order)-1 and total_dist_covered+(self.robot_traveling_times.get((order[customer],order[customer+1])))+(self.robot_traveling_times.get((robo_sol[len(robo_sol)-1],order[customer])))<=self.robot_endurance:
                total_dist_covered=total_dist_covered+(self.robot_traveling_times.get((robo_sol[len(robo_sol)-1],order[customer])))
                robo_sol.append(order[customer])
                capacity_limit+=1
            elif capacity_limit < self.robo_capacity and customer==len(order)-1 and total_dist_covered+(self.robot_traveling_times.get((order[customer],robo_station)))+(self.robot_traveling_times.get((robo_sol[len(robo_sol)-1],order[customer])))<=self.robot_endurance:
                robo_sol.append(order[customer])
                total_dist_covered=0
                capacity_limit=0
            elif capacity_limit < self.robo_capacity and total_dist_covered+(self.robot_traveling_times.get((order[customer],robo_station)))+(self.robot_traveling_times.get((robo_sol[len(robo_sol)-1],order[customer])))<=self.robot_endurance:
                robo_sol.append(order[customer])
                robo_sol.append(robo_station)
                total_dist_covered=0
                capacity_limit=0
            else:
                if len(robo_sol)==1:
                    logger.error('Distance from ' + robo_station +'to '+order[customer] +" larger than the endurance")

                else:
                    robo_sol1=robo_sol.copy()
                    i=len(robo_sol1)-1
                    c=1
                    while i>0:
                        if robo_sol1[i]==robo_station and i==len(robo_sol1)-1:
                            c=0
                            logger.error('Distance from ' + robo_station +'to '+order[customer] +" larger than the endurance")
                            break

                        elif robo_sol1[i]==robo_station:
                            logger.error('Distance from ' + robo_station +'to '+robo_sol1[i+1] +" larger than the endurance")
                            break

                        else:
                            if total_dist_covered+(self.robot_traveling_times.get((robo_sol1[i],robo_station)))<=self.robot_endurance:
                                robo_sol.append(robo_station)
                                total_dist_covered=0
                                capacity_limit=0
                                break

                            else:
                                robo_sol.remove(robo_sol1[i])
                                total_dist_covered=total_dist_covered-(self.robot_traveling_times.get((robo_sol1[i-1],robo_sol1[i])))
                                capacity_limit=capacity_limit-1
                                c=c+1
                                i=i-1
                    customer=customer-c
            customer=customer+1

        robo_sol.append(robo_station)
        return robo_sol.copy()


    def updated_generate_robo_tours(self):
        all_robo_tours = {}
        for robo_station, assignments in self.robo_customer_assignment.items():
            assignments = assignments.copy()
            robo_sols = {}
            for robo, assigned_customers in assignments.items():
                visit_order = assigned_customers.copy()
                robo_sol = self.generate_robo_tour_from_order3(visit_order.copy(), robo_station, robo)
                robo_sols[robo] = {"tour":robo_sol.copy(), "order": visit_order.copy(), "length" : len(visit_order)}
            all_robo_tours[robo_station] =  robo_sols.copy()
        self.all_robo_tours = all_robo_tours

        logger.debug(f"logger.debug - {self.all_robo_tours}")

    def get_robo_solutions(self):
        self.assign_customer_to_station1()

        self.updated_generate_robo_customer_assignment(self.assigned_postions.copy())
        self.updated_generate_robo_tours()


    def get_service_time(self, customer):
        return self.service_time

    def tour_travel_time(self, tour):
        total = 0
        for i in range(len(tour) - 1):
            leg = self.robot_traveling_times.get((tour[i], tour[i + 1]))
            if leg is None:
                leg = self.robot_traveling_times.get((tour[i + 1], tour[i]))
            if leg is None:
                return float('inf')
            total += leg
        total += sum(self.get_service_time(n) for n in tour if n[0] == 'C')
        return total

    def compute_feasible_rdn_sets(self):
        feasible_sets = {}
        for customer in self.all_customers:
            candidates = []
            for station in self.all_robo_stations:
                t_out = self.robot_traveling_times.get((station, customer))
                t_back = self.robot_traveling_times.get((customer, station))
                if t_out is None or t_back is None:
                    continue
                if t_out + self.get_service_time(customer) + t_back <= self.robot_endurance:
                    candidates.append((t_out, station))
            candidates.sort(key=lambda item: item[0])
            feasible_sets[customer] = [station for _, station in candidates]
            if not feasible_sets[customer]:
                logger.error(f"No endurance-feasible RDN exists for {customer}")
        return feasible_sets

    def build_single_tour(self, station, customers):
        tour = [station]
        elapsed = 0
        deferred = []
        for k in range(len(customers)):
            customer = customers[k]
            leg = self.robot_traveling_times.get((tour[-1], customer))
            back = self.robot_traveling_times.get((customer, station))
            service = self.get_service_time(customer)
            if (leg is None) or (back is None) or (elapsed + leg + service + back > self.robot_endurance):
                deferred = customers[k:]
                break
            elapsed += leg + service
            tour.append(customer)
        tour.append(station)
        return tour, list(deferred)

    def reassign_deferred(self, deferred):
        unplaced = []
        for customer in deferred:
            placed = False
            combos = []
            for station in self.all_robo_stations:
                t_out = self.robot_traveling_times.get((station, customer))
                if t_out is not None:
                    combos.append((t_out, station))
            combos.sort(key=lambda item: item[0])
            for _, station in combos:
                for robo, assigned in self.robo_customer_assignment[station].items():
                    if len(assigned) >= self.robo_capacity:
                        continue
                    best_order = None
                    best_tour = None
                    best_time = float('inf')
                    for pos in range(len(assigned) + 1):
                        trial_order = assigned.copy()
                        trial_order.insert(pos, customer)
                        trial_tour, dropped = self.build_single_tour(station, trial_order)
                        if dropped:
                            continue
                        trial_time = self.tour_travel_time(trial_tour)
                        if trial_time <= self.robot_endurance and trial_time < best_time:
                            best_time = trial_time
                            best_order = trial_order
                            best_tour = trial_tour
                    if best_order is not None:
                        self.robo_customer_assignment[station][robo] = best_order
                        self.all_robo_tours[station][robo] = {
                            "tour": best_tour,
                            "order": best_order.copy(),
                            "length": len(best_order),
                        }
                        placed = True
                        break
                if placed:
                    break
            if not placed:
                unplaced.append(customer)
        return unplaced

    def best_insertion_in_robot(self, station, order, customer):
        if len(order) >= self.robo_capacity:
            return None
        best = None
        for pos in range(len(order) + 1):
            trial_order = order.copy()
            trial_order.insert(pos, customer)
            trial_tour, dropped = self.build_single_tour(station, trial_order)
            if dropped:
                continue
            trial_time = self.tour_travel_time(trial_tour)
            if trial_time <= self.robot_endurance and (best is None or trial_time < best[0]):
                best = (trial_time, trial_order, trial_tour)
        return best

    def set_robot(self, station, robo, order, tour):
        self.robo_customer_assignment[station][robo] = order
        self.all_robo_tours[station][robo] = {"tour": tour, "order": order.copy(), "length": len(order)}

    def ejection_pass(self, unplaced, feasible_sets):
        still = []
        for c in unplaced:
            placed = False
            for station in feasible_sets[c]:
                for robo, order in list(self.robo_customer_assignment[station].items()):
                    old_order, old_tour = order.copy(), list(self.all_robo_tours[station][robo]["tour"])
                    for d in old_order:
                        rest = [x for x in old_order if x != d]
                        ins = self.best_insertion_in_robot(station, rest, c)
                        if ins is None:
                            continue
                        self.set_robot(station, robo, ins[1], ins[2])
                        if not self.reassign_deferred([d]):
                            placed = True
                            break
                        self.set_robot(station, robo, old_order, old_tour)
                    if placed:
                        break
                if placed:
                    break
            if not placed:
                still.append(c)
        return still

    def construct_initial_solution(self):
        feasible_sets = self.compute_feasible_rdn_sets()
        aggregate_capacity = self.robo_count_limit * self.robo_capacity
        station_assignments = {station: [] for station in self.all_robo_stations}
        used = {station: 0 for station in self.all_robo_stations}
        deferred = []
        ordered_customers = sorted(self.all_customers, key=lambda c: len(feasible_sets[c]))
        for customer in ordered_customers:
            target = None
            for station in feasible_sets[customer]:
                if used[station] < aggregate_capacity:
                    target = station
                    break
            if target is not None:
                station_assignments[target].append(customer)
                used[target] += 1
            else:
                deferred.append(customer)

        self.robo_customer_assignment = {}
        for station in self.all_robo_stations:
            robos = {f"{station}_robo_{p}": [] for p in range(1, self.robo_count_limit + 1)}
            robo_names = list(robos.keys())
            idx = 0
            for customer in station_assignments[station]:
                placed = False
                for _ in range(self.robo_count_limit):
                    name = robo_names[idx % self.robo_count_limit]
                    idx += 1
                    if len(robos[name]) < self.robo_capacity:
                        robos[name].append(customer)
                        placed = True
                        break
                if not placed:
                    deferred.append(customer)
            self.robo_customer_assignment[station] = robos

        self.all_robo_tours = {}
        for station, robos in self.robo_customer_assignment.items():
            tours = {}
            for robo, assigned in robos.items():
                tour, dropped = self.build_single_tour(station, assigned)
                if dropped:
                    deferred.extend(dropped)
                    robos[robo] = [c for c in assigned if c not in dropped]
                order = robos[robo].copy()
                tours[robo] = {"tour": tour, "order": order, "length": len(order)}
            self.all_robo_tours[station] = tours

        if deferred:
            logger.info(f"Deferred customers entering reassignment pass - {deferred}")
            unplaced = self.reassign_deferred(deferred)
            if unplaced:
                unplaced = self.ejection_pass(unplaced, feasible_sets)
            if unplaced:
                logger.error(f"Initial-construction failure: could not place customers {unplaced}")
                raise RuntimeError(f"Initial-construction failure: could not place customers {unplaced}")

        self.assigned_postions = {
            station: [c for assigned in self.robo_customer_assignment[station].values() for c in assigned]
            for station in self.all_robo_stations
        }
        self.active_robo_stations = [s for s in self.all_robo_stations if self.assigned_postions[s]]
        drop_off_order = self.active_robo_stations.copy()
        pickup_order = self.active_robo_stations.copy()
        random.shuffle(drop_off_order)
        random.shuffle(pickup_order)
        self.solution = [self.ware_house_name] + drop_off_order + pickup_order + [self.ware_house_name]
        self.skipped_nodes = {}
        logger.info(f"Active RDNs - {self.active_robo_stations}")
