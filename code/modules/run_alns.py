import copy
import json
import marshal
import yaml
from modules.solution import Solution
from modules.visualize import VerovizHelpers
import pandas as pd
import numpy as np
import random
from matplotlib import pyplot
from math import exp
from modules.Logger import logger
from modules.stats import Stats
from modules.best_solution import BestSolution

class Runner(Solution, VerovizHelpers, Stats):
    instances_created = 0

    def __init__(self):
        app_config_fp = open("./data/config.yml","r")
        try:
            app_config = yaml.safe_load(app_config_fp)
        except yaml.YAMLError as exc:
            logger.error("Failed to load travel times data",exc_info = True)
        app_config_fp.close()

        self.app_config = app_config
        self.routing_policy = self.app_config.get("routing_policy") or "flexible"
        self.alpha = self.app_config["alpha"]
        self.step_width = self.app_config["step_width"]
        self.step_height = self.app_config["step_height"]
        self.anneling_temperature = self.app_config['initial_temperature']
        self.temperature_update_method = self.app_config["temperature_update_method"]
        self.restart_policy_limit = self.app_config["restart_policy_limit"]
        self.weight_adjust_method= self.app_config["adjust_method"]
        self.reaction_factor = self.app_config.get("reaction_factor", 0.2)
        self.segment_length = self.app_config.get("segment_length", 100)
        self.segment_score = {}
        self.segment_uses = {}
        self.max_no_improvement = self.app_config.get("max_no_improvement")
        self.iterations_since_best = 0
        self.best_found_at = 0
        self.cooling_interval = self.app_config.get("cooling_interval", 100)
        base_seed = self.app_config.get("random_seed")
        if base_seed is not None:
            seed = int(base_seed) + Runner.instances_created
            random.seed(seed)
            np.random.seed(seed)
            logger.info(f"Random seed set to {seed} (base_seed={base_seed}, run #{Runner.instances_created})")
        Runner.instances_created += 1
        VerovizHelpers.__init__(self, self.app_config)
        self.calculate_distance()
        Solution.__init__(self)
        self.solution = self.apply_routing_policy(self.solution)
        logger.info(f"Routing policy: {self.routing_policy}")
        Stats.__init__(self, self.solution)
        initial_time = self.calulate_time(self.solution)[0]
        self.best_solution = BestSolution(self.solution, self.all_robo_tours, self.robo_customer_assignment, self.assigned_postions, initial_time)
        eta = self.app_config.get("initial_temperature_factor")
        if eta is not None:
            self.anneling_temperature = eta * initial_time
        logger.info(f"Initial temperature T0 = {self.anneling_temperature:.3f} (initial solution {initial_time})")
        self.destroy_operators = {}
        self.iterations_without_change = 0
        self.repair_operators = {}
        self.operators_data = {}
        self.only_after = {}
        self.iteration_data = {}
        self.temperature_data = {}
        self.mapped_operators = pd.DataFrame(columns=["DestroyOperator", "RepairOperator", "Score", "RouteType", "AcceptCount", "RejectCount"])

    def add_destroy_operator(self, operator,* ,weight, route_type):
        self.destroy_operators[operator.__name__] = operator
        add_data = {"weight": weight, 'route_type': route_type}
        self.operators_data[operator.__name__] = add_data

    def add_repair_operator(self, operator, *, weight, route_type, only_after= None):
        r_operator_name = operator.__name__
        self.repair_operators[r_operator_name] = operator
        add_data = {"weight": weight, 'route_type': route_type}
        self.operators_data[r_operator_name] = add_data
        if only_after:
            for operator in only_after:
                destroy_operator_name = operator.__name__
                if self.destroy_operators.get(destroy_operator_name):
                    if self.only_after.get(r_operator_name):
                        self.only_after[r_operator_name].append(destroy_operator_name)
                    else:
                        self.only_after[r_operator_name] = [destroy_operator_name, ]
                else:
                    logger.error(f"Failed to add OnlyAfter rule - Destroy operator {destroy_operator_name} not attached", exc_info=True)

    def checks(self):
        validity, violations = self.validate_solution()
        if validity:
            if logger.isEnabledFor(10):
                total_time, total_wait_times = self.calulate_time(self.solution)
                logger.debug(f"times - Total time {total_time}, Total Wait Time{total_wait_times}")
        else:
            logger.error('Solution invalid')
            logger.info(f"Reported Violations - {violations}", )

        robo_assignment_validity, robo_violations = self.validate_robo_assignments()
        if robo_assignment_validity:
            robo_solution_validity, robo_sol_violations = self.validate_robo_solutions()
            if robo_solution_validity:
                logger.info('Valid robo solution')
            else:
                logger.error('Invalid Robo solution')
                logger.info(f"Reported Violations - {robo_sol_violations}" )
        else:
            logger.error('Invalid robo assignment')
            logger.error(f'Reported Violations - {robo_violations}')

    def generate_map(self):
        all_paths = []
        truck_path = []
        truck_path.append(self.solution.copy())
        all_paths.append(self.solution.copy())
        self.generate_viz_from_paths(truck_path, op_file_name="final_truck_solution.html")
        for station, station_data in self.all_robo_tours.items():
            paths = []
            for robo, robo_data in station_data.items():
                paths.append(robo_data['tour'].copy())
                all_paths.append(robo_data['tour'].copy())
                self.generate_viz_from_paths(paths, op_file_name= F"final_DRONE_solution{station}.html")
        self.generate_viz_from_paths(paths, op_file_name="final_truck_solution.html")


    def generate_1_by_1_mapping(self):
        for d_operator in self.destroy_operators.keys():
            for r_operator in self.repair_operators.keys():
                d_operator_type = self.operators_data[d_operator]['route_type']
                r_operator_type = self.operators_data[r_operator]['route_type']
                if d_operator_type == r_operator_type:
                    only_after_rules = self.only_after.get(r_operator)
                    if only_after_rules:
                        if d_operator in only_after_rules:
                            proceed = True
                        else:
                            proceed = False
                    else:
                        proceed = True
                    if proceed:
                        next_idx = len(self.mapped_operators)
                        self.mapped_operators.loc[next_idx] = {
                            "DestroyOperator": d_operator,
                            "RepairOperator": r_operator,
                            "Score": 1.0,
                            "RouteType": d_operator_type,
                            "AcceptCount": 0,
                            "RejectCount": 0,
                        }

    def select_operator_pair(self):
        wheel = self.__dict__.get('_wheel')
        if wheel is not None:
            rand_gen = random.random()
            for i, edge in enumerate(wheel[0]):
                if rand_gen <= edge:
                    return wheel[1][i]
        scores = self.mapped_operators['Score']
        scores_cum_sum = np.cumsum(scores)
        scores_cum_sum = scores_cum_sum/scores_cum_sum[len(scores_cum_sum)-1]
        rand_gen = random.random()
        for i in range(len(scores_cum_sum)):
            if rand_gen <= scores_cum_sum[i] :
                operator_index = i
                break
        self._wheel = ([float(x) for x in scores_cum_sum],
                       list(zip(self.mapped_operators["DestroyOperator"], self.mapped_operators["RepairOperator"], self.mapped_operators["RouteType"])))
        selected_pair = self.mapped_operators.iloc[operator_index]
        return (selected_pair["DestroyOperator"], selected_pair["RepairOperator"], selected_pair["RouteType"])

    def update_temp(self):
        if self.iteration % self.cooling_interval != 0:
            return
        if self.temperature_update_method == "exponential":
            self.anneling_temperature *= self.alpha
        elif self.temperature_update_method == "step":
            updated_score = self.anneling_temperature - self.step_height
            min_score = 0.1
            updated_score = min_score if updated_score < min_score else updated_score 
            self.anneling_temperature = updated_score 

    def update_weight_2(self, destroy_operator, repair_operator, times_before_iter, times_after_iter, iteration):
        update_score = 0
        if self.weight_adjust_method =="continuous":
            travel_time_before = times_before_iter[0]
            travel_time_after = times_after_iter[0]
            travel_time_diff = travel_time_after - travel_time_before


            if travel_time_after < travel_time_before:
                accept = True
                if travel_time_after < self.best_solution.travel_time:
                    update_score = self.app_config["adjust_delta_1"]
                else:
                    update_score = self.app_config["adjust_delta_2"]
            elif travel_time_after == travel_time_before:
                accept = True
            else:
                rand = random.random()
                if(exp(-travel_time_diff/ self.anneling_temperature)) > rand:
                    accept = True
                    update_score = self.app_config["adjust_delta_3"]
                else:
                    accept = False

            self.record_operator_use(destroy_operator, repair_operator, update_score)
            return accept

    def update_score(self, destroy_operator, repair_operator, times_before_iter, times_after_iter, iteration):
        update_score = 0
        travel_time_before = times_before_iter[0]
        travel_time_after = times_after_iter[0]

        wait_time_before = times_before_iter[1]
        wait_time_before = 1 if wait_time_before == 0 else wait_time_before
        wait_time_after = times_after_iter[1]

        travel_time_diff = travel_time_after - travel_time_before 
        travel_time_diff_per = travel_time_diff/travel_time_before

        wait_time_diff = wait_time_after - wait_time_before 
        wait_time_diff_per = wait_time_diff / wait_time_before

        logger.debug(f"Travel time difference - {travel_time_diff_per}%, Travel time difference - {wait_time_diff_per} %")
        if travel_time_diff_per < 0:
            accept = True
            update_score += 0.5
            logger.debug("travel time decreased")
            if  wait_time_diff_per < 0:
                logger.debug("wait time decreased")
            elif wait_time_diff_per > 0:
                update_score -= 0.1
        elif travel_time_diff_per > 0:
            logger.debug("travel time increased")
            rand = random.random()
            logger.debug(f"exponential value - {exp(-travel_time_diff/ self.anneling_temperature)}")
            if(exp(-travel_time_diff/ self.anneling_temperature)) > rand:
                accept = True
            else:
                accept = False
            if travel_time_diff_per < 0.1:
                update_score -= 0.1
            else:
                update_score -= 0.3
        else:
            accept = True
            if wait_time_diff_per < 0:
                logger.debug("wait time decreased")
                update_score += 0.2
            elif wait_time_diff_per > 0:
                logger.debug("wait time increased")
                update_score -= 0.2
            else:
                update_score -= 0.1

        current_score = self.mapped_operators.loc[(self.mapped_operators["DestroyOperator"] == destroy_operator) & (self.mapped_operators["RepairOperator"] == repair_operator), 'Score']
        updated_score = update_score + int(current_score.iloc[0])

        if updated_score < 1:
            updated_score = 1

        self.mapped_operators.loc[(self.mapped_operators["DestroyOperator"] == destroy_operator) & (self.mapped_operators["RepairOperator"] == repair_operator), 'Score'] = updated_score
        self._wheel = None

        return accept

    def record_operator_use(self, destroy_operator, repair_operator, reward):
        key = (destroy_operator, repair_operator)
        self.segment_score[key] = self.segment_score.get(key, 0) + reward
        self.segment_uses[key] = self.segment_uses.get(key, 0) + 1

    def update_weights_end_of_segment(self):
        rho = self.reaction_factor
        for (d, r), uses in self.segment_uses.items():
            pair = (self.mapped_operators["DestroyOperator"] == d) & (self.mapped_operators["RepairOperator"] == r)
            current = float(self.mapped_operators.loc[pair, 'Score'].iloc[0])
            new = (1 - rho) * current + rho * self.segment_score.get((d, r), 0) / uses
            self.mapped_operators.loc[pair, 'Score'] = max(new, 1e-6)
        self.segment_score = {}
        self.segment_uses = {}
        self._wheel = None

    def apply_restart_policy(self):
        if self.iterations_without_change > self.restart_policy_limit:
            self.iterations_without_change = 0
            self.solution = copy.deepcopy(self.best_solution.truck_solution)
            self.all_robo_tours = copy.deepcopy(self.best_solution.robo_tours)
            self.assigned_postions = copy.deepcopy(self.best_solution.customer_assignments)
            self.robo_customer_assignment = copy.deepcopy(self.best_solution.robo_customer_assignment)
        else:
            pass

    def manual_check(self):
        self.all_robo_tours =  {'RoboStation4': {'RoboStation4_robo_4': {'tour': ['RoboStation4', 'Customer1', 'RoboStation4'], 'order': ['Customer1'], 'length': 1}, 'RoboStation4_robo_5': {'tour': ['RoboStation4', 'Customer5', 'RoboStation4'], 'order': ['Customer5'], 'length': 1}}, 'RoboStation3': {'RoboStation3_robo_1': {'tour': ['RoboStation3', 'Customer4', 'RoboStation3'], 'order': ['Customer4'], 'length': 1}, 'RoboStation3_robo_2': {'tour': ['RoboStation3', 'Customer2', 'RoboStation3'], 'order': ['Customer2'], 'length': 1}, 'RoboStation3_robo_5': {'tour': ['RoboStation3', 'Customer8', 'RoboStation3'], 'order': ['Customer8'], 'length': 1}}, 'RoboStation2': {'RoboStation2_robo_1': {'tour': ['RoboStation2', 'Customer7', 'RoboStation2'], 'order': ['Customer7'], 'length': 1}, 'RoboStation2_robo_2': {'tour': ['RoboStation2', 'Customer6', 'RoboStation2'], 'order': ['Customer6'], 'length': 1}, 'RoboStation2_robo_4': {'tour': ['RoboStation2', 'Customer3', 'RoboStation2'], 'order': ['Customer3'], 'length': 1}}, 'RoboStation1': {'RoboStation1_robo_1': {'tour': ['RoboStation1', 'RoboStation1'], 'order': [], 'length': 1}}}
        self.solution=['WareHouse', 'RoboStation3', 'RoboStation4', 'RoboStation2', 'RoboStation4', 'RoboStation3', 'RoboStation2', 'WareHouse']


    def run(self,*, iterations: int):
        self.generate_1_by_1_mapping()
        self._counts = {}
        self._wheel = None
        iteration = 1
        self.checks()
        self.count=1
        while iteration <= iterations:

            self.iteration = iteration
            accept_new_solution = False
            self.discard_changes = False
            self.temperature_data[iteration] = self.anneling_temperature
            selected_destroy_operator, selected_repair_operator, route_type = self.select_operator_pair()
            logger.info(f"Iteration - {iteration}. Destroy Operator - {selected_destroy_operator}, Repair Operator - {selected_repair_operator}, Route type - {route_type}")
            logger.debug(f"Solution before applying, {self.solution}")

            solution_backup = marshal.dumps(self.solution)
            all_robo_tours_backup = marshal.dumps(self.all_robo_tours)
            assigned_postions_backup = marshal.dumps(self.assigned_postions)
            robo_customer_assignment_backup = marshal.dumps(self.robo_customer_assignment)

            self.calculate_wait_time()
            times_before_iter = self.calulate_time(self.solution)
            self.destroy_operators[selected_destroy_operator]()
            if not self.discard_changes :
                self.repair_operators[selected_repair_operator]()
                if not self.discard_changes:
                    self.solution = self.apply_routing_policy(self.solution)
                    logger.debug(f"Solution after applying, {self.solution}")
                    self.calculate_wait_time()
                    times_after_iter = self.calulate_time(self.solution)
                    logger.debug(f"Travel time - {times_before_iter}, New Travel time - {times_after_iter}")
                    accept_new_solution = self.update_weight_2(selected_destroy_operator, selected_repair_operator, times_before_iter, times_after_iter, iteration)
                else:
                    self.increment_discarded_solutions()
                    logger.debug(f"Iteration - {iteration} Discarding the changes due to repair solutions validations")
                    self.record_operator_use(selected_destroy_operator, selected_repair_operator, 0)
            else:
                self.increment_discarded_solutions()
                logger.debug(f"Iteration - {iteration} Discarding the changes due to destroy solutions")
                self.record_operator_use(selected_destroy_operator, selected_repair_operator, 0)

            if accept_new_solution:
                self.increment_accepted_solutions()
                self.update_solution(self.solution)
                self.iteration_data[iteration] = times_after_iter[0]
                if self.best_solution.is_solution_best(times_after_iter[0]):
                    self.iterations_without_change = 0
                    self.iterations_since_best = -1
                    self.best_found_at = iteration
                    self.best_solution.update_solution(self.solution, self.all_robo_tours, self.robo_customer_assignment, self.assigned_postions, times_after_iter[0])
                self._counts.setdefault((selected_destroy_operator, selected_repair_operator), [0, 0])[0] += 1

            else:
                self.iterations_without_change += 1
                self.increment_rejected_solutions()
                logger.info("Rejecting New Solution")
                self.solution = marshal.loads(solution_backup)
                self.all_robo_tours = marshal.loads(all_robo_tours_backup)
                self.assigned_postions = marshal.loads(assigned_postions_backup)
                self.robo_customer_assignment = marshal.loads(robo_customer_assignment_backup)
                self.iteration_data[iteration] = times_before_iter[0]
                self._counts.setdefault((selected_destroy_operator, selected_repair_operator), [0, 0])[1] += 1
            self.iterations_since_best += 1
            if self.max_no_improvement and self.iterations_since_best >= self.max_no_improvement:
                logger.warning(f"Stopping at iteration {iteration}: no new best solution for {self.iterations_since_best} iterations")
                break
            if iteration % self.segment_length == 0:
                self.update_weights_end_of_segment()
            iteration += 1
            self.update_temp()
            self.apply_restart_policy()
            self.checks()
            self.count=self.count+1

    def generate_plots(self):
        x, y = zip(*self.iteration_data.items())
        pyplot.plot(x,y)

        pyplot.savefig("./vizualization/plot.png")

    def main(self):
        self.add_destroy_operator(self.random_destroy, weight = 10, route_type = "Truck")
        self.add_destroy_operator(self.destro_waits_at_node, weight = 10,route_type = "Truck")
        self.add_destroy_operator(self.destroy_node_with_more_return_time, weight = 10,route_type = "Truck")
        self.add_destroy_operator(self.destroy_operator_for_node_exchange, weight = 10,route_type = "Truck")
        self.add_destroy_operator(self.k_opt_destroy_operator, weight = 10,route_type = "Truck")

        self.add_repair_operator(self.random_repair,
            weight = 10,
            route_type = "Truck", 
            only_after = [self.random_destroy, ]
        )

        self.add_repair_operator(self.nearest_node_repair, 
            weight = 10,
            route_type = "Truck", 
            only_after = [self.random_destroy, 
                self.destro_waits_at_node,
                self.destroy_node_with_more_return_time]
        )

        self.add_repair_operator(self.repair_by_waiting_at_stop, 
            weight = 10,
            route_type = "Truck", 
            only_after = [self.random_destroy, 
                self.destro_waits_at_node,
                self.destroy_node_with_more_return_time]
        )

        self.add_repair_operator(self.repair_operator_for_node_exchange, 
            weight = 10,
            route_type = "Truck", 
            only_after = [self.destroy_operator_for_node_exchange, ]
        )

        self.add_repair_operator(self.k_opt_repair_pair, 
            weight = 10,
            route_type = "Truck", 
            only_after = [self.k_opt_destroy_operator, ]
        )

        self.add_destroy_operator(self.destroy_segment_2opt, weight = 10, route_type = "Truck")
        self.add_repair_operator(self.repair_segment_2opt,
            weight = 10,
            route_type = "Truck",
            only_after = [self.destroy_segment_2opt, ]
        )

        self.add_repair_operator(self.best_position_repair,
            weight = 10,
            route_type = "Truck",
            only_after = [self.random_destroy,
                self.destro_waits_at_node,
                self.destroy_node_with_more_return_time]
        )

        self.add_destroy_operator(self.destroy_node_with_farthest_customer, weight=10, route_type = "Robo")
        self.add_destroy_operator(self.destroy_random_robo_solution, weight = 10, route_type = "Robo")
        self.add_destroy_operator(self.destroy_node_with_high_travel_time, weight = 10, route_type = "Robo")
        self.add_destroy_operator(self.destroy_station_closure, weight = 10, route_type = "Robo")
        self.add_destroy_operator(self.destroy_station_swap, weight = 10, route_type = "Robo")
        self.add_destroy_operator(self.destroy_load_imbalance, weight = 10, route_type = "Robo")
        self.add_destroy_operator(self.destroy_related_customers, weight = 10, route_type = "Robo")
        self.add_destroy_operator(self.destroy_customer_swap, weight = 10, route_type = "Robo")


        self.add_repair_operator(self.repair_robo_solution_random,
            weight = 2, route_type = "Robo",
            only_after = [
                    self.destroy_random_robo_solution,
                    self.destroy_node_with_high_travel_time,
                    self.destroy_node_with_farthest_customer,
                    self.destroy_related_customers                                   
        ])
        self.add_repair_operator(self.repair_robo_solution_partial, 
            weight = 2, route_type = "Robo",
            only_after = [
                    self.destroy_random_robo_solution,
                    self.destroy_node_with_high_travel_time,
                    self.destroy_related_customers                                    
        ])
        self.add_repair_operator(self.repair_robo_solution_reassign, 
            weight = 10, route_type = "Robo",
            only_after = [
                    self.destroy_random_robo_solution,
                    self.destroy_node_with_high_travel_time,
                    self.destroy_node_with_farthest_customer,
                    self.destroy_related_customers                            
        ])
        self.add_repair_operator(self.repair_robo_best_objective,
            weight = 10, route_type = "Robo",
            only_after = [
                    self.destroy_random_robo_solution,
                    self.destroy_node_with_high_travel_time,
                    self.destroy_node_with_farthest_customer,
                    self.destroy_related_customers
        ])
        self.add_repair_operator(self.repair_station_closure,
            weight = 10, route_type = "Robo",
            only_after = [self.destroy_station_closure, ]
        )

        self.add_repair_operator(self.repair_station_swap,
            weight = 10, route_type = "Robo",
            only_after = [self.destroy_station_swap, ]
        )
        self.add_repair_operator(self.repair_load_balance,
            weight = 10, route_type = "Robo",
            only_after = [self.destroy_load_imbalance, ]
        )
        self.add_repair_operator(self.repair_customer_swap,
            weight = 10, route_type = "Robo",
            only_after = [self.destroy_customer_swap, ]
        )

        try:
            self.run(iterations = self.app_config["max_iterations"] )
            logger.info(f"Best solution travel time {self.best_solution.travel_time}")
        except Exception as e:
            logger.error("Uncaught Error", exc_info= True)
        for (d, r), (acc, rej) in getattr(self, '_counts', {}).items():
            pair = (self.mapped_operators["DestroyOperator"] == d) & (self.mapped_operators["RepairOperator"] == r)
            self.mapped_operators.loc[pair, 'AcceptCount'] += acc
            self.mapped_operators.loc[pair, 'RejectCount'] += rej
        self.update_stats_for_operators(self.mapped_operators)
        self.dump_stats()
        self.generate_plots()
