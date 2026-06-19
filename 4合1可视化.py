# 四策略加班折线图对比（支持中文 + 全部刻度）
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib
matplotlib.rcParams['font.sans-serif'] = ['SimHei']
matplotlib.rcParams['axes.unicode_minus'] = False

# 加载四个策略下的加班数据
df0 = pd.read_excel("weekly_overtime_summary.xlsx")  # 原模型
df1 = pd.read_excel("weekly_overtime_summary_双管齐下.xlsx")
df2 = pd.read_excel("weekly_overtime_summary_01库存.xlsx")
df3 = pd.read_excel("weekly_overtime_summary_setup连锁.xlsx")

# 合并为一张表
merged = pd.DataFrame()
merged['Week'] = df0['Week']
merged['原模型'] = df0['Total Overtime']
merged['双管齐下'] = df1['Total Overtime']
merged['01库存'] = df2['Total Overtime']
merged['setup连锁'] = df3['Total Overtime']

# 绘制加班对比图
plt.figure(figsize=(12, 6))
for col in ['原模型', '双管齐下', '01库存', 'setup连锁']:
    plt.plot(merged['Week'], merged[col], label=col, marker='o')

plt.title("每周总加班时间对比")
plt.xlabel("周次")
plt.ylabel("总加班时间（小时）")
plt.xticks(range(1, 13))
plt.grid(True)
plt.legend()
plt.tight_layout()
plt.show()