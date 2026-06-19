import gurobipy as gp
from gurobipy import GRB
import matplotlib.pyplot as plt
import pandas as pd

weeks = list(range(1, 13))
machines = [1, 2, 3, 4, 5]
parts = [1, 2, 3, 4, 5]

rjk = {
    (1, 1): 40, (1, 4): 60,
    (2, 1): 35, (2, 2): 25,
    (3, 2): 30, (3, 5): 45,
    (4, 2): 35, (4, 3): 50,
    (5, 4): 60, (5, 5): 50
}
rjk_keys = list(rjk.keys())

theta = {1: 0.60, 2: 0.55, 3: 0.75, 4: 0.65, 5: 0.60}

sjk = {
    (1, 1): 8, (1, 4): 8,
    (2, 1): 10, (2, 2): 8,
    (3, 2): 10, (3, 5): 24,
    (4, 2): 8, (4, 3): 12,
    (5, 4): 8, (5, 5): 20
}

demand_data = [
    [3500, 3000, 4000, 4000, 2800],
    [3000, 2800, 4000, 4300, 2800],
    [3000, 2000, 4000, 3500, 3000],
    [3000, 3000, 4000, 3800, 2800],
    [3000, 3000, 4000, 4000, 2800],
    [3500, 2500, 4000, 3800, 2500],
    [3500, 2500, 3800, 4000, 2500],
    [3300, 3400, 3700, 4200, 2500],
    [3300, 3400, 0,    4500, 3000],
    [3200, 3000, 0,    4500, 3000],
    [4500, 4000, 5000, 5000, 3800],
    [3000, 2800, 4000, 4300, 2800]
]
demand = {(i+1, k+1): demand_data[i][k] for i in range(12) for k in range(5)}

Treg = 120
Tmax = 168
M = 1000

model = gp.Model("Falcon_Scheduling_with_Inventory")

x = model.addVars(((i, j, k) for i in weeks for (j, k) in rjk_keys), lb=0.0, name="x")
z = model.addVars(((i, j, k) for i in weeks for (j, k) in rjk_keys), vtype=GRB.BINARY, name="z")
ot = model.addVars(((i, j) for i in weeks for j in machines), lb=0.0, name="ot")
s = model.addVars(((i, k) for i in weeks for k in parts), lb=0.0, name="inventory")

# 目标函数：仅最小化总加班时间
model.setObjective(
    gp.quicksum(ot[i, j] for i in weeks for j in machines),
    GRB.MINIMIZE
)

# 1. 需求满足考虑跨一周库存（允许跨一周，不清零）
for i in weeks:
    for k in parts:
        prod = gp.quicksum(x[i, j, k] * rjk[j, k] * theta[k] for (j, k2) in rjk_keys if k2 == k)
        if i == 1:
            model.addConstr(prod == demand[i, k] + s[i, k])  # 初始无库存
        else:
            model.addConstr(prod + s[i - 1, k] == demand[i, k] + s[i, k])


# 2. 每台机器总工作时间约束（加工 + setup）
for i in weeks:
    for j in machines:
        total_time = gp.quicksum(x[i, j, k] for (jj, k) in rjk_keys if jj == j) + \
                     gp.quicksum(sjk[j, k] * z[i, j, k] for (jj, k) in rjk_keys if jj == j)
        model.addConstr(total_time <= Tmax, f"time_limit_week{i}_machine{j}")
        model.addConstr(ot[i, j] >= total_time - Treg, f"overtime_week{i}_machine{j}")

# 3. Big-M 绑定 x 和 z
for i, j, k in x:
    model.addConstr(x[i, j, k] <= M * z[i, j, k], f"bigM_{i}_{j}_{k}")

# 求解
model.optimize()

# 输出结果
if model.status == GRB.INFEASIBLE:
    print("\n模型不可行，开始诊断...")
    model.computeIIS()
    model.write("infeasible_week11.ilp")
    for c in model.getConstrs():
        if c.IISConstr:  # 如果该约束在 IIS 中
            print(f"冲突约束: {c.ConstrName}")
else:
    print("模型状态:", model.Status)
    print("目标函数值:", model.ObjVal)
    
# 可视化模块

# 提取每台机器每周正常工时和加班工时
reg_ot_df = pd.DataFrame([{
    'Week': i,
    'Machine': j,
    'Regular': min(120, sum(x[i, j, k].X for (jj, k) in rjk_keys if jj == j)),
    'Overtime': ot[i, j].X
} for i in weeks for j in machines])

# 输出每周总加班时间到 Excel
weekly_ot = reg_ot_df.groupby('Week')['Overtime'].sum().reset_index()
weekly_ot.columns = ['Week', 'Total Overtime']
weekly_ot.to_excel("weekly_overtime_summary_01库存.xlsx", index=False)

# 1. 每周工作时间柱状图（正常 vs 加班）
fig1, ax1 = plt.subplots(figsize=(12, 6))
weekly_total = reg_ot_df.groupby('Week')[['Regular', 'Overtime']].sum()
ax1.bar(weekly_total.index, weekly_total['Regular'], label='Regular Time', color='skyblue')
ax1.bar(weekly_total.index, weekly_total['Overtime'], bottom=weekly_total['Regular'], label='Overtime', color='orange')
ax1.set_title("Total Work Time per Week (Regular vs Overtime)")
ax1.set_xlabel("Week")
ax1.set_ylabel("Hours")
ax1.legend()

# 2. 库存趋势图（每个零件一条折线）
fig2, ax2 = plt.subplots(figsize=(12, 6))
for k in parts:
    stock_line = [s[i, k].X for i in weeks]
    ax2.plot(weeks, stock_line, label=f'Part {k}')
ax2.set_title("Inventory Trend per Part")
ax2.set_xlabel("Week")
ax2.set_ylabel("Inventory Units")
ax2.legend()

plt.tight_layout()
plt.show()
