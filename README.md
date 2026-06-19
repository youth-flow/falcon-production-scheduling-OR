# Falcon 压铸厂汽车零部件生产排程优化

_基于 Gurobi 的混合整数规划模型，用于 12 周、5 台设备、5 类汽车零部件的产能分配、加班压缩与生产策略评估。_

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Gurobi](https://img.shields.io/badge/Solver-Gurobi-EE3524)](https://www.gurobi.com/)
[![Model](https://img.shields.io/badge/Model-Mixed--Integer%20Programming-0F766E)](#mip-模型)
[![Scenario](https://img.shields.io/badge/Scenarios-Inventory%20%2B%20Setup%20Memory-7C3AED)](#优化方案)

本项目来自 Falcon Die Casting 生产排程案例：企业需要在 12 周内按周交付 5 种汽车零部件，每台压铸机只能生产部分零件，且不同设备存在不同产能、良品率与换模时间。项目先构建零库存、逐周刚性满足需求的基准 MIP 模型，再围绕两个管理弹性提出优化方案：允许周间库存结转，以及跨周保留设备工装以减少重复换模。

---

## 目录

- [项目亮点](#项目亮点)
- [问题背景](#问题背景)
- [MIP 模型](#mip-模型)
- [优化方案](#优化方案)
- [结果展示](#结果展示)
- [项目结构](#项目结构)
- [快速运行](#快速运行)
- [建模洞察](#建模洞察)

---

## 项目亮点

| 模块 | 内容 |
| --- | --- |
| 基准模型 | 用 Gurobi 建立 3 下标生产时长变量、二元 setup 变量与加班变量 |
| 约束体系 | 覆盖需求满足、良品率折算、设备总工时、加班定义和 Big-M 激活 |
| 不可行诊断 | 通过 IIS 文件定位第 11 周需求峰值导致的容量冲突 |
| 策略 1 | 放宽零库存政策，允许周间库存结转，提前生产来平滑峰值需求 |
| 策略 2 | 放宽每周重新 setup 假设，跨周保留设备工装，减少重复换模时间 |
| 可视化 | 对比原模型、库存策略、setup 连锁、双管齐下四类情景下的加班与库存表现 |

---

## 问题背景

Falcon Die Casting 获得一份 12 周汽车零部件供货合同。客户每周给出 5 种零件需求，企业需要安排 5 台机器完成生产。每台机器具备不同可生产零件组合，且存在如下现实约束：

- 每台机器每周正常工时为 `120` 小时，最多可用工时为 `168` 小时
- 不同机器对不同零件的生产率不同
- 每种零件有不同良品率，产出需按良品率折算
- 机器切换到某零件时需要 setup 时间
- 原始政策不允许 finished-goods inventory 跨周结转

基准模型中，第 11 周出现集中高需求，零库存且逐周刚性满足需求时模型被诊断为不可行。`infeasible_week11.ilp` 保留了 Gurobi IIS 输出，显示冲突集中在第 11 周各零件需求与机器最大工时约束之间。

```mermaid
flowchart LR
    accTitle: Falcon Scheduling Workflow
    accDescr: End-to-end workflow from input demand and machine data through MIP solving, infeasibility diagnosis, strategy relaxation, and visualization

    demand[Weekly demand] --> base_model[Build baseline MIP]
    machine_data[Machine rates and setup] --> base_model
    yield_data[Part yield rates] --> base_model
    base_model --> solve[Optimize with Gurobi]
    solve --> feasible{Feasible?}
    feasible -->|No| iis[Inspect week 11 IIS]
    iis --> inventory[Allow inventory carryover]
    iis --> setup_memory[Reuse setup across weeks]
    inventory --> compare[Compare scenarios]
    setup_memory --> compare
    feasible -->|Yes| compare
    compare --> charts[Overtime and inventory charts]

    classDef input fill:#f3f4f6,stroke:#6b7280,stroke-width:2px,color:#1f2937
    classDef model fill:#dbeafe,stroke:#2563eb,stroke-width:2px,color:#1e3a5f
    classDef decision fill:#fef9c3,stroke:#ca8a04,stroke-width:2px,color:#713f12
    classDef output fill:#dcfce7,stroke:#16a34a,stroke-width:2px,color:#14532d

    class demand,machine_data,yield_data input
    class base_model,inventory,setup_memory model
    class feasible decision
    class solve,iis,compare,charts output
```

---

## MIP 模型

### 集合与参数

| 符号 | 含义 |
| --- | --- |
| `i in W` | 周次，`1..12` |
| `j in J` | 机器编号，`1..5` |
| `k in K` | 零件编号，`1..5` |
| `A` | 合法机器-零件组合集合 |
| `d_ik` | 第 `i` 周零件 `k` 的需求量 |
| `r_jk` | 机器 `j` 生产零件 `k` 的生产率 |
| `theta_k` | 零件 `k` 的良品率 |
| `s_jk` | 机器 `j` 切换到零件 `k` 的 setup 时间 |
| `Treg` | 每台机器每周正常工时，代码中为 `120` |
| `Tmax` | 每台机器每周最大工时，代码中为 `168` |
| `M` | Big-M 常数，代码中为 `1000` |

### 决策变量

| 变量 | 类型 | 含义 |
| --- | --- | --- |
| `x_ijk` | 连续变量 | 第 `i` 周机器 `j` 用于生产零件 `k` 的小时数 |
| `z_ijk` | 二元变量 | 第 `i` 周机器 `j` 是否设置为生产零件 `k` |
| `ot_ij` | 连续变量 | 第 `i` 周机器 `j` 的加班小时数 |
| `I_ik` | 连续变量 | 优化方案 1 中，第 `i` 周零件 `k` 的期末库存 |
| `prev_setup_ijk` | 二元变量 | 优化方案 2 中，上周是否已保留同一机器-零件 setup 状态 |

### 基准目标

最小化所有机器、所有周次的总加班时间：

```math
\min \sum_{i \in W}\sum_{j \in J} ot_{ij}
```

### 关键约束

需求满足约束按良品率折算有效产出：

```math
\sum_{(j,k)\in A} x_{ijk} r_{jk}\theta_k = d_{ik}
```

机器每周总占用时间由加工时间与 setup 时间构成，且不能超过最大可用工时：

```math
\sum_{k:(j,k)\in A} x_{ijk}
+ \sum_{k:(j,k)\in A} s_{jk}z_{ijk}
\leq T_{max}
```

加班变量通过正常工时下界定义：

```math
ot_{ij} \geq
\sum_{k:(j,k)\in A} x_{ijk}
+ \sum_{k:(j,k)\in A} s_{jk}z_{ijk}
- T_{reg}
```

Big-M 约束确保只有设备被 setup 到某零件时，才允许产生对应生产工时：

```math
x_{ijk} \leq M z_{ijk}
```

---

## 优化方案

### 方案 1：允许周间库存结转

对应脚本：[0to1库存策略.py](./0to1库存策略.py)

原模型要求每周产量刚好等于当周需求，无法把低负荷周的剩余产能转移到高负荷周。库存策略引入 `I_ik`，允许期末库存进入下一周：

```math
production_{ik} + I_{i-1,k} = d_{ik} + I_{ik}
```

这使模型可以在需求较平缓的周提前生产，在第 11 周这类峰值周释放设备压力。当前脚本目标函数仍只最小化加班时间，因此该策略更适合作为“政策放宽后的产能可行性与加班敏感性分析”。如果用于生产落地，可继续加入库存持有成本、库存上限或服务水平约束。

### 方案 2：跨周保留设备工装

对应脚本：[setup连锁.py](./setup连锁.py)

PPT 中的业务假设是：周末例行维护不必打乱机器已设置好的工装；如果某台机器连续两周生产同一零件，则下一周不需要重复 setup。脚本通过 `prev_setup_ijk = z_{i-1,j,k}` 表示上一周 setup 状态，并在工时计算中抵扣连续生产时的 setup 时间。

更完整的工业化表达可以引入独立换模触发变量 `change_ijk`，只在本周生产且上周不是同一 setup 时计入 setup：

```math
change_{ijk} \geq z_{ijk} - z_{i-1,j,k}
```

这样能把“是否处于 setup 状态”和“本周是否发生新换模”分开，便于扩展到更复杂的换模序列、周末维护和工装锁定规则。

### 双管齐下：库存 + setup 连锁

PPT 与结果图中还比较了同时应用两项策略的情景。该情景结合了需求平滑与 setup 时间节约：前者解决峰值周产能压力，后者提升设备可用时间和生产连续性。

---

## 结果展示

### 四种情景总加班对比

![四种情况加班时间对比](./可视化结果/四种情况加班时间对比.png)

图中四种情景分别对应：

| 情景 | 说明 | 业务含义 |
| --- | --- | --- |
| 原模型 | 零库存、每周重新考虑 setup | 第 11 周需求峰值下易出现不可行或高加班 |
| 库存策略 | 允许周间库存结转 | 可提前生产以平滑需求，但需管理库存成本 |
| setup 连锁 | 连续周同一工装不重复换模 | 直接释放设备时间，降低重复 setup 损失 |
| 双管齐下 | 同时允许库存结转与 setup 保留 | 兼顾产能平滑和设备连续性，综合表现最好 |

### 加班与正常工时结构

| 原模型 | 库存策略 |
| --- | --- |
| ![原模型时间柱状图](./可视化结果/原模型时间柱状图.png) | ![01库存策略时间柱状图](./可视化结果/01库存策略时间柱状图.png) |

| setup 连锁 | 双管齐下 |
| --- | --- |
| ![setup连锁时间柱状图](./可视化结果/setup连锁时间柱状图.png) | ![双管齐下时间柱状图](./可视化结果/双管齐下时间柱状图.png) |

### 库存策略下的库存变化

| 库存策略 | 双管齐下 |
| --- | --- |
| ![01库存策略库存折线图](./可视化结果/01库存策略库存折线图.png) | ![双管齐下库存折线图](./可视化结果/双管齐下库存折线图.png) |

---

## 项目结构

```text
.
├── Gurobi求解.py
├── 0to1库存策略.py
├── setup连锁.py
├── 4合1可视化.py
├── infeasible_week11.ilp
├── Production Scheduling at Falcon Die Casting final.pptx
├── 可视化结果/
│   ├── 原模型时间柱状图.png
│   ├── 01库存策略时间柱状图.png
│   ├── 01库存策略库存折线图.png
│   ├── setup连锁时间柱状图.png
│   ├── 双管齐下时间柱状图.png
│   ├── 双管齐下库存折线图.png
│   └── 四种情况加班时间对比.png
├── requirements.txt
└── README.md
```

| 文件 | 作用 |
| --- | --- |
| [Gurobi求解.py](./Gurobi求解.py) | 基准 MIP：零库存、每周 setup、最小化加班 |
| [0to1库存策略.py](./0to1库存策略.py) | 优化方案 1：引入库存变量，允许周间结转 |
| [setup连锁.py](./setup连锁.py) | 优化方案 2：引入上周 setup 状态，减少重复换模 |
| [4合1可视化.py](./4合1可视化.py) | 汇总四种情景的每周总加班时间并绘制对比折线 |
| [infeasible_week11.ilp](./infeasible_week11.ilp) | Gurobi IIS 诊断文件，用于定位第 11 周冲突 |
| [Production Scheduling at Falcon Die Casting final.pptx](./Production%20Scheduling%20at%20Falcon%20Die%20Casting%20final.pptx) | 项目汇报 PPT，包含背景、模型、策略与业务含义 |
| [可视化结果](./可视化结果) | 已导出的柱状图、折线图与四情景对比图 |

---

## 快速运行

### 1. 准备环境

项目依赖 Gurobi Python API。请先安装 Gurobi Optimizer 并配置有效 license，然后安装 Python 依赖：

```bash
pip install -r requirements.txt
```

如需单独安装：

```bash
pip install gurobipy pandas matplotlib openpyxl
```

> 说明：如果本机没有 Gurobi license，可以先阅读 README、PPT 和 `可视化结果/` 中的已导出图片；模型脚本需要可用的 Gurobi 环境才能重新求解。

### 2. 运行基准模型

```bash
python Gurobi求解.py
```

该脚本会建立 `Falcon_Scheduling` 模型；如果模型不可行，会调用 `computeIIS()` 并写出 `infeasible_week11.ilp`。

### 3. 运行库存策略

```bash
python 0to1库存策略.py
```

运行后会生成每周总加班 Excel，并绘制工作时间柱状图与库存趋势图。

### 4. 运行 setup 连锁策略

```bash
python setup连锁.py
```

运行后会生成 setup 连锁情景下的每周总加班 Excel，并绘制工作时间柱状图。

### 5. 绘制四情景对比

```bash
python 4合1可视化.py
```

该脚本需要以下 Excel 文件均已存在：

- `weekly_overtime_summary.xlsx`
- `weekly_overtime_summary_01库存.xlsx`
- `weekly_overtime_summary_setup连锁.xlsx`
- `weekly_overtime_summary_双管齐下.xlsx`

当前仓库已保留导出的 `可视化结果/` 图片，可直接查看最终汇报图。

---

## 建模洞察

1. 第 11 周是核心瓶颈周。IIS 文件显示该周多类零件需求同时升高，在零库存和每周重复 setup 的设定下，机器可用时间不足。
2. 库存结转本质上是时间维度的产能转移。它把低负荷周的闲置产能提前转化为库存，用来缓冲峰值周。
3. setup 连锁本质上是提升有效产能。减少重复换模不会改变需求，但会释放原本被 setup 占用的设备时间。
4. 双管齐下适合管理层决策讨论。库存策略解决需求波动，setup 策略解决设备连续性，两者组合比单独策略更接近可执行的生产改善方案。

---

_项目作者：杨炎新、胡耀芝、王磊、Chimiruk Tomiris_
