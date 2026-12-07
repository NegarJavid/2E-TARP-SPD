import time
import math
import veroviz as vrv
import warnings
warnings.simplefilter(action='ignore', category=FutureWarning)
import pandas as pd
import ast

nodesArray = []
with open("./data/nodes_data.txt", "r") as f:
  for line in f:
    nodesArray.append(ast.literal_eval(line))

class VerovizHelpers():
    def __init__(self, app_config):
        nodes_data = nodesArray
        nodes_data_df = pd.DataFrame(nodes_data)
        nodes_data_df['index'] = nodes_data_df['nodeName']
        nodes_data_df['id'] = nodes_data_df['nodeName']
        self.nodes_data_df = nodes_data_df.set_index('index') 
        self.data_source = app_config["route_service_provider"]
        self.api_key = app_config["route_service_provider_api_key"]
        self.land_model_file = "veroviz/models/ub_truck.gltf"
        self.truck_speed = app_config['truck_speed']
        self.robot_speed = app_config['robot_speed']

    def calculate_distance_and_time(self):
        [truck_time, truck_dist] = vrv.getTimeDist2D(nodes =self.nodes_data_df,
                        matrixType   = 'all2all',
                        routeType    = 'fastest',
                        speedMPS     = self.truck_speed,
                        outputTimeUnits = 'seconds',
                        outputDistUnits = "meters",
                        dataProviderArgs = {'APIkey': self.api_key},
                        dataProvider = self.data_source)
        truck_time_arr_split = []     
        truck_dist_arr_split = []        
        len_ = len(self.nodes_data_df)
        time_values = list(truck_time.values())
        dist_values = list(truck_dist.values())
        cust_keys = list(truck_time.keys())
        columns = [cus[1]  for cus in cust_keys[:len_]]
        for i in range(len_):
            t_vals = time_values[i * len_ : (i * len_) + len_]
            truck_time_arr_split.append(t_vals,)

            d_values = dist_values[i * len_ : (i * len_) + len_]
            truck_dist_arr_split.append(d_values,)

        truck_time_matrix = pd.DataFrame(columns=columns, data = truck_time_arr_split)
        truck_time_matrix.index = columns
        truck_time_matrix.to_csv(f"./data/outputs/truck_time_matrix_{int(time.time())}.csv")

        truck_dist_matrix = pd.DataFrame(columns=columns, data = truck_dist_arr_split)
        truck_dist_matrix.index = columns
        truck_dist_matrix.to_csv(f"./data/outputs/truck_dist_matrix_{int(time.time())}.csv")

        self.node_travel_times = truck_time

    def calculate_distance(self):
        dist={}
        t_time={}
        robot_travel_times={}
        a={'0': 'WareHouse','R': 'RoboStation', 'S': 'Customer'}
        df = pd.read_csv("./data/Seed88-(50,15).csv", index_col=0)
        df.index = df.index.map(str)
        cols=list(df.columns)
        n_R = sum(c.startswith('R') for c in cols) // 2
        cols = cols[:len(cols) - n_R]
        cols1=cols.copy()
        for i in range(0,len(cols)):
            x=cols[i]
            if x[0]=='0':
                cols1[i]=a[x[0]]
            else:
                cols1[i]= a[x[0]]+x[1:]
        for i in range(len(cols)):
            for j in range(len(cols)):
                cell_value = float(df.iloc[i, j])
                dist[(cols1[i],cols1[j])] = cell_value
                t_time[(cols1[i],cols1[j])] = math.ceil(round(cell_value / self.truck_speed, 6))
                if (cols[i][0]=='R' and cols[j][0]=='S') or (cols[i][0]=='S' and cols[j][0]=='R') or (cols[i][0]=='S' and cols[j][0]=='S') or (cols[i]==cols[j]):
                    robot_travel_times[(cols1[i],cols1[j])] = math.ceil(round(cell_value / self.robot_speed, 6))

        self.node_cols=cols1
        self.node_travel_times = t_time
        self.robot_traveling_times = robot_travel_times

    def generate_viz_from_paths(self, paths_to_draw, op_file_name = "viz_op.html"):
        assignment_arcs = vrv.initDataframe('assignments')
        for path in paths_to_draw:
            for i in range(0, len(path)-1):
                start_time = 0
                start = path[i]
                start_lat = self.nodes_data_df.loc[start]['lat']
                start_lon = self.nodes_data_df.loc[start]['lon']

                stop = path[i+1]
                stop_lat = self.nodes_data_df.loc[stop]['lat']
                stop_lon = self.nodes_data_df.loc[stop]['lon']

                arc = vrv.getShapepoints2D(
                    objectID         = f"{start}_{stop}",
                    modelFile        =  self.land_model_file,
                    startLoc         = [start_lat, start_lon],
                    endLoc           = [stop_lat, stop_lon],
                    startTimeSec     = start_time,
                    dataProvider     =  self.data_source,
                    dataProviderArgs = {'APIkey': self.api_key},
                    speedMPS         = 1,
                    useArrows        = True ,
                    leafletColor     = 'orange',
                    leafletWeight    = 5,
                    leafletCurveType = 'straight',
                    leafletStyle     = 'dotted',

                    cesiumColor      = 'red')
                assignment_arcs = pd.concat([assignment_arcs, arc], ignore_index=True, sort=False)

        vrv.createLeaflet(mapBackground="arcGIS Aerial",nodes = self.nodes_data_df, arcs = assignment_arcs,  
            mapFilename = "./vizualization/" + op_file_name, arrowsPerArc=4, arcCurveType = 'Bezier', arcCurvature = 15, 
        )
