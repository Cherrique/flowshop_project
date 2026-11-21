# Problem description

## 中文

本项目研究带交期的置换流水车间调度（PFSP）。给定 n 个 jobs 和 m 台机器，每个 job 都按 M1 → … → Mm 的相同路线加工。加工时间 p[j,k] 和交期 d[j] 从同一个实例文件读取。所有 jobs 在时间 0 可用，所有机器初始空闲；加工不可中断，每台机器同时最多加工一个 job，每个 job 同时最多占用一台机器。允许在工序间等待，缓冲区无限，换型及运输时间为零，不考虑故障。所有机器必须采用同一个 job 排列。

研究比较两种目标：①最小化 makespan Cmax，即整批 jobs 的最后完成时间；②最小化总拖期 Σj max(0,F[j]−d[j])，其中 F[j] 是 job j 在最后一台机器上的完成时间。交期是软交期，允许延期但计入拖期，不施加 F[j]≤d[j] 的硬约束。

对两种目标分别求解，并对每个返回的排列同时报告 makespan、总拖期、延期 job 数及最大延误。两个目标可能存在取舍，不将某一指标的优胜解释为整体优胜。RL 和 FCFS/SPT/EDD 的后续比较也应使用相同实例和调度假设，并注明各方法实际优化的目标。EDD 依据文件交期排序；FCFS 在无释放时间数据时以文件行顺序作为静态基线；SPT 按 job 的总加工时间排序。

正式数据采用用户提供的 Datasets/New_data.zip 对应的 75 个文本实例，已复制至 data/due_dates/。规模组合为 n∈{20,40,60,80,100}、m∈{5,10,20}，每组 5 个实例。每个实例包含加工时间和 n 个交期。不再默认使用原来的 VFR makespan 实例，也不额外随机生成交期。原始交期的生成机制不能仅从数值推断，更不能将其称为真实订单交期。

此前讨论的数据发布页为 https://data.mendeley.com/datasets/n3bp2nx26c/1 。本地压缩包未附来源说明，尚未独立核对其与发布页附件的对应关系，报告正式引用前应补充下载来源确认。

## English report draft

This project studies the permutation flow shop scheduling problem with job due dates. Each of n jobs must visit m machines in the same fixed order. Processing times and due dates are read directly from each benchmark instance. All jobs and machines are available at time zero. Processing is non-preemptive, each machine handles at most one job at a time, and each job occupies at most one machine at a time. Intermediate buffers are unlimited, setup and transportation times are zero, and machine breakdowns are excluded. A common job permutation is enforced on all machines.

Two objectives are considered separately: minimizing makespan and minimizing total tardiness. The completion time of job j on the last machine is F[j], and its tardiness is max(0,F[j]−d[j]). Due dates are soft targets rather than hard feasibility constraints. Each returned schedule is evaluated using both makespan and total tardiness, with the number of tardy jobs and maximum lateness reported as supplementary measures. This enables an explicit assessment of the trade-off between batch completion and delivery performance.

The supplied dataset contains 75 instances, with 20–100 jobs and 5, 10, or 20 machines. Due dates are used as supplied, without regeneration. Solver status, bounds, and objective-specific optimality gaps are reported alongside computation times. The provenance and original due-date generation procedure require confirmation from the dataset source before final citation.
