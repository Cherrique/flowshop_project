# Requirement 2：VFR 置换流水车间的 MILP 模型

本目录用于课程 Project A 的要求 2：使用线性规划方法表述 flow shop scheduling。排序决策包含二元变量，因此实际模型为混合整数线性规划（MILP）。后续项目统一使用 **VFR（Vallada–Ruiz–Framinan）数据集**；目前以两个实例验证流程，并非完整基准评测。强化学习及 FCFS/SPT/EDD 的比较留到要求 3、4。

## 1. 问题范围

采用 permutation flow shop：每个 job 都按 M1 → … → Mm 加工，且所有机器采用同一个 job 排列。所有 jobs 在时间 0 可用，机器初始空闲；加工不可中断；每台机器同时至多处理一个 job；一个 job 同时至多占用一台机器；缓冲区无限；换型和运输时间为零；不考虑故障。目标是最小化最后一个 job 在最后一台机器上的完成时间（makespan）。

这是对截图中一般 flow shop 的明确范围限定。数据只有加工时间，不代表真实工厂的分钟或小时；结果使用基准时间单位。要求 2 不需要交期或到达时间字段。

## 2. 集合、参数与变量

- jobs：j ∈ {1,…,n}。
- 序列位置：r ∈ {1,…,n}。
- machines：k ∈ {1,…,m}。
- p[j,k] > 0：job j 在机器 k 上的已知加工时间。
- H = Σ_j Σ_k p[j,k]：安全时间上界；将所有工序完全串行安排即可在 H 内完成。
- x[j,r] ∈ {0,1}：job j 是否位于序列第 r 位。
- C[r,k] ∈ [0,H]：第 r 位 job 在机器 k 上的完成时间。
- q[r,k] = Σ_j p[j,k] x[j,r]：第 r 位的加工时间，是线性表达式，无须新增变量。

**注意：C 的第一个下标是位置，不是 job 编号。** 用同一套 x 决定所有机器的顺序，自动保证 permutation 条件。

## 3. 完整数学模型

目标函数：

```math
\min\quad C_{n,m}
```

每个 job 恰好占据一个位置：

```math
\sum_{r=1}^{n}x_{jr}=1 \qquad j=1,\ldots,n.
```

每个位置恰好安排一个 job：

```math
\sum_{j=1}^{n}x_{jr}=1 \qquad r=1,\ldots,n.
```

机器容量与序列先后：

```math
C_{r,k}\ge C_{r-1,k}+\sum_{j=1}^{n}p_{j,k}x_{j,r}
\qquad r=1,\ldots,n;\ k=1,\ldots,m.
```

job 的工序先后：

```math
C_{r,k}\ge C_{r,k-1}+\sum_{j=1}^{n}p_{j,k}x_{j,r}
\qquad r=1,\ldots,n;\ k=1,\ldots,m.
```

边界定义与变量范围：

```math
C_{0,k}=0,\quad C_{r,0}=0,\quad
x_{j,r}\in\{0,1\},\quad 0\le C_{r,k}\le H.
```

边界 C 是常数，不创建变量。模型有 n² 个二元变量、nm 个连续变量及 2n+2nm 条约束（含边界重复约束，求解器可预处理删除）。

第二类时间约束确保前一道工序完成，第一类确保当前机器上的前一个 job 完成。因此位置 r 在机器 k 上的开始时间 C[r,k]−q[r,k] 不早于这两个完成时间。

所有加工时间都是常数；p×x 是常数乘变量；模型没有变量乘积，也不需要 Big-M。

## 4. 为什么模型正确

两组指派等式使 x 对应一个完整排列。对于任意可行解，取开始时间 S[r,k]=C[r,k]−q[r,k]，两组时间不等式保证机器不重叠、工序不倒置，从而得到合法 PFSP 调度。

反过来，任意排列都可按“机器可用且前工序已完成时立即加工”生成合法时间表，其完成时间满足上述约束且不超过 H。因此模型可以表示所有候选排列的最早调度，最小化 C[n,m] 就得到最优 makespan。

完成时间使用 ≥ 而不是强制等号，允许等待。非末端 C 可能含多余等待，因此输出甘特图使用排列独立解码后的最早时间表；程序核对其 makespan 与 MILP 目标一致。

## 5. 求解与复现

使用现有 `.venv313` 中的 OR-Tools MPSolver，调用 SCIP 求解真正的 MILP。并未用 CP-SAT 或启发式替代要求 2。求解器负责分支、割平面及内部启发式，无须自行编写分支定界。

在项目根目录运行：

```bash
.venv313/bin/python flowshop_milp/solve.py --validate --time-limit 30
```

默认运行本目录两个 VFR 实例。单独指定实例：

```bash
.venv313/bin/python flowshop_milp/solve.py --instance flowshop_milp/data/VFR10_5_1_Gap.txt --time-limit 60
```

单线程，随机种子偏移为 0；时间上限针对每个实例，时间测量仅包含 Solve 调用，不含建模、读取和绘图。即使固定设置，机器性能、求解器版本和时间上限仍可能影响结果。

输出位于 `results/`：

- `.lp`：导出的完整线性模型，可审查实际变量和约束。
- `.json`：状态、排列、makespan、下界、相对 gap、耗时和求解器版本。
- `_schedule.csv`：每个工序的开始、加工和结束时间。
- `_gantt.png`：调度甘特图。
- `validation.json`：独立穷举验证记录。

导出 job、machine、position 编号均从 1 开始。程序内部从 0 开始。

OPTIMAL 表示求解器已在数值容差内证明最优；FEASIBLE 仅表示已有可行解，不能称为最优；其他状态不导出调度。gap 定义为 max(0,(UB−LB)/|UB|)，正加工时间下 UB>0。超时也可能尚未找到可行解，不能默认一定存在 incumbent。

## 6. 验证方案与适用边界

使用独立的最早开始解码器计算给定排列的 makespan；对 8 个极小实例穷举全部排列，与 MILP 对照，包含单 job、单 machine、相同加工时间和固定种子的随机实例。这些是正确性测试，不作为正式 VFR 实验数据。每个正式 VFR 解也进行变量/约束验证和独立 makespan 核对。

本次两个 VFR 实例用于演示运行与验证，不足以判断所有 VFR 实例的难度或算法平均性能。后续要求 4 应固定实例列表和计算预算后进行批量比较。

## 7. 数据与方法来源

原始文献：Vallada, E., Ruiz, R., & Framinan, J. M. (2015). New hard benchmark for flowshop scheduling problems minimising makespan. European Journal of Operational Research, 240(3), 666–677.

GitHub 数据镜像（不是原作者仓库）：

- https://github.com/js-aguiar/permutation-flowshop/tree/master/benchmark%20instances/vrf%20instances/Small
- https://github.com/js-aguiar/permutation-flowshop/blob/master/benchmark%20instances/vrf%20instances/Small/VFR10_5_1_Gap.txt
- https://github.com/js-aguiar/permutation-flowshop/blob/master/benchmark%20instances/vrf%20instances/Small/VFR20_5_1_Gap.txt

文件第一行是 n m，后面每行对应一个 job，内容为机器编号/加工时间对。原文件保存在 data/，未改写加工时间。取得日期：2026-11-21。文件名中的 Gap 不代表本次求解的 MIP gap。

OR-Tools 官方 MIP 文档：https://developers.google.com/optimization/mip/mip_example

## 8. 可用于报告的英文模型说明

We formulate the permutation flow shop scheduling problem as a position-based mixed-integer linear program. Binary variable x[j,r] assigns job j to sequence position r, and continuous variable C[r,k] represents the completion time of the job at position r on machine k. Two sets of assignment constraints ensure a one-to-one correspondence between jobs and positions. Machine-capacity constraints prevent consecutive jobs from overlapping on the same machine, while technological-precedence constraints ensure that each job completes its preceding operation before starting the next one. A common assignment matrix is used across all machines, enforcing the permutation restriction. The objective is to minimize C[n,m], the makespan. All constraints are linear, and no Big-M constants are required. Processing times are taken from the VFR benchmark. The model is implemented using OR-Tools and solved with SCIP; feasible solutions and proven optimal solutions are reported separately.
