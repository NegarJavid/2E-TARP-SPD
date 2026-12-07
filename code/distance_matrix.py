import numpy as np
import pandas as pd
import random
import matplotlib.pyplot as plt


def loc_gen(cus, rob, seed_num, half_width=2.5):
    tot_customers=cus
    rnd=np.random
    np.random.seed(seed_num)
    tot_rob=rob

    xc=np.random.uniform(size=tot_customers+1,low=-half_width,high=half_width)
    yc=np.random.uniform(size=tot_customers+1,low=-half_width,high=half_width)
    xc[0]=0
    yc[0]=0
    xr=np.random.uniform(size=tot_rob,low=-half_width,high=half_width)
    yr=np.random.uniform(size=tot_rob,low=-half_width,high=half_width)


    plt.plot(xc[0],yc[0], c='r', marker='s')
    plt.scatter(xc[0:],yc[0:],c='g')
    plt.scatter(xr[0:],yr[0:],c='b')  
    plt.xlim(-1.2*half_width,1.2*half_width);
    plt.ylim(-1.2*half_width,1.2*half_width);

    for i in range(1,tot_customers+1):
        plt.annotate('C%i'%(i),(xc[i],yc[i]))
    for i in range(tot_rob):
        plt.annotate('R%i'%(i+1),(xr[i],yr[i]))

    coordinates = pd.DataFrame(xc, yc)
    coordinates.to_csv("coordinates.csv")

    coordinates_robot = pd.DataFrame(xr, yr)
    coordinates_robot.to_csv("coordinates_robot.csv")

    def rect_dist(x1,x2,y1,y2):
         return abs(x1-x2)+abs(y1-y2)

    all_loc={0 : [xc[0],yc[0]]}
    all_loc.update({"S"+str(i): [xc[i],yc[i]] for i in range(1,tot_customers+1)})
    all_loc.update({"R"+str(i+1):[xr[i],yr[i]] for i in range(tot_rob)})
    all_loc.update({"R"+str(i+1):[xr[i-tot_rob],yr[i-tot_rob]] for i in range(tot_rob, 2*tot_rob)})
    locations=list(all_loc.keys())

    dist_matrix={(i,j):rect_dist(all_loc[i][0],all_loc[j][0],all_loc[i][1],all_loc[j][1]) for i in locations for j in locations}
    df = pd.DataFrame(columns=[i for i in locations])

    for i in locations:
     data=[]
     for j in locations:
        data.append(dist_matrix[i,j])
     df.loc[len(df)]=data

    df.to_csv("Dist_matrix5.csv", float_format="%.4f")
    return dist_matrix
