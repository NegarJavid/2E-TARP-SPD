import json
from modules.Logger import logger

class BestSolution:
    def __init__(self, truck_solution, robo_tours, robo_customer_assignment, assigned_postions, travel_time ) -> None:
        self.update_solution(truck_solution, robo_tours, robo_customer_assignment, assigned_postions, travel_time)
        self.all_solutions=[]

    def update_solution(self, truck_solution, robo_tours, robo_customer_assignment, assigned_postions, travel_time):
        self.truck_solution = json.loads(json.dumps(truck_solution))
        self.robo_tours = json.loads(json.dumps(robo_tours))
        self.robo_customer_assignment = json.loads(json.dumps(robo_customer_assignment))
        self.customer_assignments = json.loads(json.dumps(assigned_postions))
        self.travel_time = json.loads(json.dumps(travel_time))

    def is_solution_best(self, new_travel_time):
        if new_travel_time < self.travel_time:
            logger.info(f"New best solution found. previous_time --> {self.travel_time}, new time --> {new_travel_time}" )
            return True
