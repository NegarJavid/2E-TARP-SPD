import pandas as pd
import sys
from gurobipy import *
import gurobipy as gp
from gurobipy import GRB
import random
from random import randrange  as rr
import numpy as np
from time import process_time
from distance_matrix import loc_gen
import math

def travel_minutes(distance, speed):
    return math.ceil(round(distance / speed, 6))


seed_num = 308
np.random.seed(seed_num)
random.seed(seed_num)
S=[]
S_num=10
for i in range(S_num):
    S.append("S"+str(i+1))

R=[]
R_num=5
for i in range(R_num):
    R.append("R"+str(i+1))


P=[]
P_num=2
for i in range(P_num):
    P.append("P"+str(i+1))

dist_mat=loc_gen(S_num,R_num,seed_num)

_labels = ["0"] + [f"S{i+1}" for i in range(S_num)] + [f"R{i+1}" for i in range(2*R_num)]
_k = lambda l: 0 if l == "0" else l
pd.DataFrame([[float(dist_mat[(_k(a), _k(b))]) for b in _labels] for a in _labels],
             columns=_labels, index=range(len(_labels))
             ).to_csv(f"EXACT_{S_num}cust_{R_num}station_seed{seed_num}.csv",
                      float_format="%.10f")
print(f"exact matrix written: EXACT_{S_num}cust_{R_num}station_seed{seed_num}.csv")

S_T=[]
S_R=S.copy()
S_TR=[]


R_max=[]
for i in range(R_num*2):
    R_max.append("R"+str(i+1))

R_D=R_max[:R_num]
R_P=R_max[R_num:]


SS=[]
for i in S:
    for j in S:
     if i!=j:
      c=(i,j)
      SS.append(c)


RR=[]
for i in R_max:
    for j in R_max:
      if i!=j and (int(i.lstrip("R")) - int(j.lstrip("R"))) != R_num:
       c=(i,j)
       RR.append(c)
RR_set = set(RR)
print("RR size:", len(RR), "(must be", 2*R_num*(2*R_num-1) - R_num, "for the fixed model)")

RS=[]
SR=[]
SRP = []
SR_max=[]

for i in R_max:
    for j in S:
        c=(i,j)
        RS.append(c)
        c=(j,i)
        SR_max.append(c)
        if i in R:
         c=(j,i)
         SR.append(c)

for i in R_max:
    for j in S:
        for k in P:
            if i in R:
             c=(j,i,k)
             SRP.append(c)

RP = []
for i in R_max:
    for k in P:
        if i in R:
            c=(i,k)
            RP.append(c)


Robo_pairs=[]
for i in range(R_num):
    c=(R_D[i],R_P[i])
    Robo_pairs.append(c)


speed_t=0.41667
speed_r=0.08333

K_r={i:5 for i in R}
E_r={i:120 for i in R}

T_0r={}
T_r0={}
for i in R:
    T_0r[0,i]=travel_minutes(dist_mat[0,i], speed_t)
    T_r0[i,0]=T_0r[0,i]
    T_r0["R"+str(int(i.lstrip("R"))+R_num),0]=T_r0[i,0]

T_rr={}
for i in R_max:
    for j in R_max:
          if i!=j and abs(int(i.lstrip("R"))-int(j.lstrip("R")))!=R_num:
              if int(i.lstrip('R'))>R_num:
                  c="R"+str(int(i.lstrip("R"))-R_num)
              else:
                  c=i
              if int(j.lstrip('R'))>R_num:
                  d="R"+str(int(j.lstrip("R"))-R_num)
              else:
                  d=j
              T_rr[i,j]=travel_minutes(dist_mat[c,d], speed_t)
              T_rr[j,i]=T_rr[i,j]
          elif i!=j:
              T_rr[i,j] = 0
              T_rr[j,i] = 0


TR_ii={}
for i in S:
    for j in S:
        if S.index(j)>=S.index(i):
         TR_ii[i,j]=travel_minutes(dist_mat[i,j], speed_r)
         TR_ii[j,i]=TR_ii[i,j]
         if i==j:
              TR_ii[i,i]=0

TR_ri={}
TR_ir={}
for i in R:
    for j in S:
        TR_ri[i,j]=travel_minutes(dist_mat[i,j], speed_r)
        TR_ir[j,i]=TR_ri[i,j]

C_r={i:[] for i in R_max}
for i in Robo_pairs:
  for j in S:
        if TR_ri[i[0],j]<E_r[i[0]]:
            C_r[i[0]].append(j)
            C_r[i[1]].append(j)

R_i={i:[] for i in S}
for i in S:
    for j in R:
        if (TR_ir[i,j]<E_r[j]):
            R_i[i].append(j)

SR_i = {}
for i in S:
    SR_i[i] = 3

U_r = {}
for i in Robo_pairs:
    U_r[i[0]] = 1
    U_r[i[1]] = 0

max_truck_leg = max(
    list(T_rr.values())
    + list(T_0r.values())
    + list(T_r0.values())
)

increments = [0.0]
increments += list(T_0r.values())
increments += list(T_r0.values())
increments += [U_r[r] + T_rr[r, q] for r, q in RR]
increments += [U_r[r] + TR_ri[r, i] for r in R for i in C_r[r]]
increments += [SR_i[i] + TR_ir[i, r] for r in R for i in C_r[r]]
increments += [U_r[r] + TR_ri[r, i] + SR_i[i] + TR_ir[i, r]
               for r in R for i in C_r[r]]
increments += [SR_i[i] + TR_ii[i, j] for i, j in SS]

M = (
    (2 * R_num + 1) * max_truck_leg
    + sum(U_r.values())
    + sum(E_r.values())
    + max(increments)
)

print("Big-M:", M)
df = pd.DataFrame(data=T_r0, index=[0])
df = (df.T)

df2 = pd.DataFrame(data=T_rr, index=[0])
df2 = (df2.T)

df3 = pd.DataFrame(data=T_0r, index=[0])
df3 = (df3.T)

df4 = pd.DataFrame(data=TR_ii, index=[0])
df4 = (df4.T)

df5 = pd.DataFrame(data=TR_ir, index=[0])
df5 = (df5.T)

df6 = pd.DataFrame(data=TR_ri, index=[0])
df6 = (df6.T)

df7 = pd.DataFrame(data=U_r, index=[0])
df7 = (df7.T)

df8 = pd.DataFrame(data=SR_i, index=[0])
df8 = (df8.T)


timedata_file = f"TimeData_{R_num}Stations_seed{seed_num}.xlsx"
modeloutput_file = f"ModelOutput_{R_num}stations_seed{seed_num}.csv"

with pd.ExcelWriter(timedata_file) as writer:
    df.to_excel(writer,sheet_name='TruckTime_r0')
    df2.to_excel(writer,sheet_name='TruckTime_rr')
    df3.to_excel(writer,sheet_name='TruckTime_0r')
    df4.to_excel(writer,sheet_name='RobotTime_ii')
    df5.to_excel(writer,sheet_name='RobotTime_ir')
    df6.to_excel(writer,sheet_name='RobotTime_ri')
    df7.to_excel(writer,sheet_name='UnloadTime_r')
    df8.to_excel(writer,sheet_name='CustomerServiceTime_i')


def build_route_report():
    on = lambda v: v.X > 0.5
    phys = lambda node: "R" + str(int(node.lstrip("R")) - R_num) if node in R_P else node
    fmt = lambda x: f"{x:g}"
    lines = []

    route = []
    cur = next(r for r in R_D if on(u_0r[r]))
    route.append(cur)
    while not on(u_r0[cur]) and len(route) <= 2 * R_num:
        cur = next(j for j in R_max if (cur, j) in RR_set and on(u_rr[cur, j]))
        route.append(cur)

    labels = ["Depot"]
    for node in route:
        if node in R_D:
            labels.append(f"{node} (drop-off)")
        else:
            labels.append(f"{phys(node)} (pickup) [{node}]")
    labels.append("Depot")
    lines.append("FINAL TRUCK ROUTE")
    lines.append("  " + "\n  -> ".join(labels))
    lines.append("")

    def station_tours(r, release):
        custs = [j for j in C_r[r] if on(delta_ir[j, r])]
        tours = []
        for k in P:
            mine = [j for j in custs if on(deltaP_irp[j, r, k])]
            if not mine:
                continue
            preds = {j: [q for q in mine if q != j and on(y_ii[q, j])] for j in mine}
            order = sorted(mine, key=lambda j: len(preds[j]))
            arr = {}
            for j in order:
                arr[j] = max([release + TR_ri[r, j]] +
                             [arr[q] + SR_i[q] + TR_ii[q, j] for q in preds[j]])
            back = max(arr[j] + SR_i[j] + TR_ir[j, r] for j in order)
            tours.append((k, order, arr, back))
        return tours

    lines.append("TRUCK TIMETABLE (minutes)")
    lines.append(f"  {'Stop':<8}{'Visit':<10}{'Arrive':>8}{'Wait':>7}{'Leave':>8}  Note")
    lines.append(f"  {'Depot':<8}{'start':<10}{'':>8}{'':>7}{'0':>8}")
    t, prev = 0, 0
    release, robot_info = {}, {}
    total_wait = 0
    for node in route:
        travel = T_0r[0, node] if prev == 0 else T_rr[prev, node]
        arrive = t + travel
        if node in R_D:
            leave = arrive + U_r[node]
            release[node] = leave
            robot_info[node] = station_tours(node, leave)
            lines.append(f"  {node:<8}{'drop-off':<10}{fmt(arrive):>8}{'0':>7}{fmt(leave):>8}"
                         f"  handling {fmt(U_r[node])} min, robots released at {fmt(leave)}")
        else:
            r = phys(node)
            ready = max(info[3] for info in robot_info[r])
            wait = max(0, ready - arrive)
            total_wait += wait
            leave = arrive + wait
            lines.append(f"  {r:<8}{'pickup':<10}{fmt(arrive):>8}{fmt(wait):>7}{fmt(leave):>8}"
                         f"  all robots back at {fmt(ready)}")
        t, prev = leave, node
    completion = t + T_r0[prev, 0]
    lines.append(f"  {'Depot':<8}{'end':<10}{fmt(completion):>8}")
    lines.append(f"  Completion time: {fmt(completion)}   |   Total truck waiting: {fmt(total_wait)}"
                 f"   |   MILP objective t_max: {fmt(model.objVal)}")
    if abs(completion - model.objVal) > 1e-6:
        lines.append("  NOTE: the recomputed completion time differs from the objective value.")
    lines.append("")

    lines.append("ROBOT TOURS (stations used only)")
    for r in R_D:
        if r not in robot_info:
            continue
        lines.append(f"  Station {r} (pickup node {r[0]}{int(r.lstrip('R')) + R_num}), "
                     f"robots released at {fmt(release[r])}")
        for k, order, arr, back in robot_info[r]:
            lines.append(f"    Robot {k}: {r} -> " + " -> ".join(order) + f" -> {r}")
            lines.append("      arrivals: " + ", ".join(f"{j}@{fmt(arr[j])}" for j in order))
            lines.append(f"      customers {len(order)}, duration {fmt(back - release[r])} min, "
                         f"back at {fmt(back)}")
    return "\n".join(lines)


try:
    model = gp.Model('Mixed pickup-delivery VRP with truck and robots')


    del_r=model.addVars(R_max,vtype=GRB.BINARY,name="truck_robot_visit_var")
    u_rr=model.addVars(RR,vtype=GRB.BINARY, name="truck_travel_r2r")
    u_0r=model.addVars(R_max,vtype=GRB.BINARY,name="truck_travel_02r")
    u_r0=model.addVars(R_max,vtype=GRB.BINARY,name="truck_travel_r20")
    delta_ir=model.addVars(SR,vtype=GRB.BINARY, name="i_served_by_r")
    deltaP_irp=model.addVars(SRP,vtype=GRB.BINARY, name="i_served_from_r_by_p")
    eta_rp=model.addVars(RP,vtype=GRB.BINARY, name="p_serves_1cust_from_r")
    y_ii=model.addVars(SS,vtype=GRB.BINARY,name="robot_travel_i2i")

    t_r=model.addVars(R_max,name="truck_arr@r")
    t_0 = model.addVar(lb=0, ub=0, name="truck_arr@0")
    tr_i=model.addVars(SR,name="robot_arr@i")
    tr_r=model.addVars(R,name="robot_arr@r")
    t_max=model.addVar(name="tot_trip_completion_time")


    model.addConstrs(delta_ir.sum(i,"*")==0 for i in S_T)

    model.addConstrs(delta_ir[i]==0 for i in SR
                                    if i[0] in (S_R+S_TR) and i[1] not in R_i[i[0]])

    model.addConstrs(delta_ir[i]==0 for i in SR
                                    if i[0] in (S_R+S_TR) and i[0] not in C_r[i[1]])


    model.addConstrs(u_0r[i]==0 for i in R_P)

    model.addConstrs(u_r0[i]==0 for i in R_D)

    model.addConstrs(u_r0[i]<=del_r[j] for i in R_P
                                       for j in R
                                       if int(i.lstrip("R"))==int(j.lstrip("R"))+R_num)

    model.addConstrs(u_0r[i]<=del_r[i] for i in R_D)

    model.addConstrs(gp.quicksum(delta_ir[i,j] for j in R_i[i])==1 for i in S_R)

    model.addConstrs( gp.quicksum(delta_ir[j,i] for j in C_r[i])<= len(C_r[i])*del_r[i] for i in R)

    model.addConstrs(del_r[i]<=gp.quicksum(delta_ir[j,i] for j in C_r[i])for i in R)

    model.addConstrs(del_r[i[1]]-del_r[i[0]]==0 for i in Robo_pairs)

    model.addConstrs(u_0r[i] + gp.quicksum(u_rr[j,i] for j in R_max if (j,i) in RR_set) == del_r[i] for i in R_max)

    model.addConstrs(u_r0[i] + gp.quicksum(u_rr[i,j]for j in R_max if (i,j) in RR_set)==del_r[i] for i in R_max)

    model.addConstrs(deltaP_irp[j,i,k] <= delta_ir[j,i]  for i in R
                                                         for j in  C_r[i]
                                                         for k in P)

    model.addConstrs(gp.quicksum(deltaP_irp[j,i,k] for k in P) == delta_ir[j,i]  for i in R
                                                                                 for j in C_r[i])

    model.addConstrs(gp.quicksum(deltaP_irp[j,i,k]for j in C_r[i])<=K_r[i] * eta_rp[i,k] for i in R for k in P)

    model.addConstrs(eta_rp[i,k] <= gp.quicksum(deltaP_irp[j,i,k]for j in C_r[i]) for i in R for k in P)

    model.addConstrs(2*(u_rr[i]+u_rr[i[1],i[0]])<=del_r[i[0]]+del_r[i[1]] for i in RR
                     if int(i[1].lstrip("R"))>int(i[0].lstrip("R")) and (i[1],i[0]) in RR_set)

    model.addConstrs(tr_i[i]>=t_r[i[1]] + U_r[i[1]]+TR_ri[i[1],i[0]]-M*(1-delta_ir[i])for i in SR if i[0]in C_r[i[1]])

    model.addConstrs(t_r[i]>=t_0+T_0r[0,i]-M*(1-u_0r[i])for i in R)

    model.addConstrs(t_r[i[1]]>=t_r[i[0]]+U_r[i[0]]+T_rr[i]-M*(1-u_rr[i])for i in RR)

    model.addConstrs(tr_r[i]>=tr_i[j,i]+SR_i[j]+TR_ir[j,i]-M*(1-delta_ir[j,i])for i in R for j in C_r[i])

    model.addConstrs(t_r[i[1]]>=t_r[i[0]]+U_r[i[0]]+TR_ri[i[0],j]+SR_i[j]+TR_ir[j,i[0]]-M*(1-delta_ir[j,i[0]])for i in Robo_pairs for j in C_r[i[0]])

    model.addConstrs(t_r[i[1]]>=tr_r[i[0]]for i in Robo_pairs )

    model.addConstrs(tr_r[i]-(t_r[i]+U_r[i])<=E_r[i] for i in R)

    model.addConstrs(t_max>=t_r[i]+T_r0[i,0]-M*(1-u_r0[i])for i in R_max)

    model.addConstr(gp.quicksum(u_0r[i] for i in R)==1)

    model.addConstr(gp.quicksum(u_r0[i] for i in R_P)==1)

    model.addConstrs(deltaP_irp[j,i,k] - deltaP_irp[jpr,i,k] <= 1 - (y_ii[j,jpr]+y_ii[jpr,j])   for i in R
                                                                                                for j in C_r[i]
                                                                                                for jpr in C_r[i]
                                                                                                for k in P
                                                                                                if jpr > j)

    model.addConstrs(deltaP_irp[j,i,k] + deltaP_irp[jpr,i,k] <= 1 + (y_ii[j,jpr]+y_ii[jpr,j])   for i in R for j in C_r[i] for jpr in C_r[i] for k in P if jpr > j)

    model.addConstrs(tr_i[j,i]>=tr_i[jpr,i] + SR_i[jpr] +TR_ii[jpr,j]-M*(1-y_ii[jpr,j]) for i in R for j in C_r[i] for jpr in  C_r[i] if j != jpr)


    model.addConstrs((t_max >= gp.quicksum(
                          (T_0r[0,r] + U_r[r] + TR_ri[r,i] + SR_i[i] + TR_ir[i,r] + T_r0[r,0]) * delta_ir[i,r]
                          for r in R_i[i]))
                     for i in S_R)

    global_floor = max(min(T_0r[0,r] + U_r[r] + TR_ri[r,i] + SR_i[i] + TR_ir[i,r] + T_r0[r,0]
                           for r in R_i[i])
                       for i in S_R)
    model.addConstr(t_max >= global_floor, name="cut_global_floor")
    print("global floor cut: t_max >=", global_floor)

    min_stations = int(np.ceil(len(S_R) / (P_num * max(K_r.values()))))
    model.addConstr(gp.quicksum(del_r[r] for r in R_D) >= min_stations,
                    name="cut_min_stations")

    model.addConstr(t_max >= gp.quicksum(T_0r[0,r] * u_0r[r] for r in R_D)
                           + gp.quicksum(T_r0[r,0] * u_r0[r] for r in R_P),
                    name="cut_depot_legs")

    model.setObjective(t_max,GRB.MINIMIZE)

    model.write("Truck_robot.lp")

    model.setParam('TimeLimit', 3600)
    model.setParam('MIPFocus', 3)
    model.setParam('Cuts', 2)
    model.setParam('Heuristics', 0.05)
    model.setParam('MIPGap', 1e-4)


    model.optimize()

    status = model.getAttr(GRB.Attr.Status)

    if status in (GRB.INF_OR_UNBD, GRB.INFEASIBLE, GRB.UNBOUNDED):
        print("The model cannot be solved because it is infeasible or unbounded")
        model.computeIIS()
        model.write("model.ilp")
        sys.exit(1)

    if model.SolCount > 0:
        if status == GRB.OPTIMAL:
            print(f"[seed {seed_num}] OPTIMAL. total trip completion time:", model.objVal)
        else:
            print(f"[seed {seed_num}] stopped with status {status}.")
            print(f"   best solution : {model.objVal}")
            print(f"   best bound    : {model.ObjBound}")
            print(f"   gap           : {100*model.MIPGap:.2f}%")

        var_names = []
        var_values = []
        for var in model.getVars():
            if var.X > 0:
                var_names.append(str(var.varName))
                var_values.append(var.X)

        ModelOutput = pd.DataFrame({'Variable Name': var_names, 'Value': var_values})
        ModelOutput.to_csv(modeloutput_file, index=False)
        print("solution written to:", modeloutput_file)

        print("\n" + "=" * 70 + "\n" + build_route_report() + "\n" + "=" * 70)
    else:
        print("No feasible solution found within the time limit.")

except GurobiError as e:
    print('Error code: ' + str(e.errno) + ": " + str(e.message))

except AttributeError as e:
    print('Encountered an attribute error: ' +  str(e))
