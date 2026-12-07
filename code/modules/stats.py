from modules.Logger import logger
import pandas as pd

class Stats:

    def __init__(self, initial_truck_solution):
        self.initial_truck_solution = initial_truck_solution.copy()
        self.final_truck_solution = []
        self.rejected_solutions = 0
        self.accepted_solutions = 0
        self.discarded_solutions = 0

    def dump_stats(self):
        logger.info(f"Initial Truck Solution - {self.initial_truck_solution}\n")
        logger.info(f"\nAccepted Solutions -  {self.accepted_solutions}. \nRejected Solution - {self.rejected_solutions}\n \nDiscarded Solutions - {self.discarded_solutions}\n")
        logger.info(f" Final Solution - {self.final_truck_solution}\n")
        logger.info(f"\n{self.operators_data.to_markdown()}\n")

    def increment_rejected_solutions(self):
        self.rejected_solutions +=1

    def increment_accepted_solutions(self):
        self.accepted_solutions +=1

    def increment_discarded_solutions(self):
        self.discarded_solutions +=1

    def update_solution(self, solution):
        self.final_truck_solution = solution.copy()

    def update_stats_for_operators(self, operators_data:pd.DataFrame):
        self.operators_data = operators_data
