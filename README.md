# 带交期 PFSP：MILP 项目

当前正式数据已改为用户提供的 **75 个带交期实例**，位于 `data/due_dates/`。原始 `Datasets/` 位于课程目录；这里保留其文本副本，使 GitHub 仓库可独立运行。旧 VFR 数据和结果仍保留作为历史记录，不再参与默认批量求解。

- [description.md](description.md)：更新后的中英文问题描述。
- [MILP.md](MILP.md)：两种目标的完整公式、约束、正确性与结果解释。
- [solve.py](solve.py)：读入加工时间和交期，分别求解 makespan / 总拖期并同时评价两种指标。

## 数据格式与范围

每个文件格式：

```text
20 5
0 42 1 47 2 2 3 15 4 30
...（共 20 行加工时间，每行一个 job）
Duedate
390
...（共 20 个交期，与 job 行顺序对应）
```

共 75 个实例：n∈{20,40,60,80,100}，m∈{5,10,20}，每组 5 个。文件名形式为 `编号_n_m_重复编号.txt`。机器编号从 0 开始，输出编号从 1 开始。读取器核对维度、机器路线、正加工时间及交期数量，不重新生成交期。数据没有释放时间字段，统一假设时间 0 可用。

此前讨论的发布页：https://data.mendeley.com/datasets/n3bp2nx26c/1 。本地包未附说明，尚未独立核实来源对应关系及交期生成机制。不可将其描述为原始 VFR 或真实工厂交期。

## 在你的电脑上运行

以下命令在 **flowshop_milp 文件夹**的终端执行，使用已有课程环境：

```bash
../.venv313/bin/python solve.py --instance data/due_dates/1_20_5_1.txt --objective both --time-limit 30
```

如果已激活具有依赖的环境，可以将 `../.venv313/bin/python` 换成 `python`。

分别选择目标：

```bash
python solve.py --instance data/due_dates/1_20_5_1.txt --objective makespan --time-limit 30
python solve.py --instance data/due_dates/1_20_5_1.txt --objective total_tardiness --time-limit 30
```

不指定 `--objective` 时默认 makespan。`both` 表示两次独立求解，不是两个目标的加权和。

## 协作者安装

下载仓库后，在仓库根目录运行：

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python solve.py --instance data/due_dates/1_20_5_1.txt --objective both --time-limit 30
```

依赖版本沿用已验证的课程环境；需使用支持这些版本的 Python（当前为 Python 3.13）。

## 验证与批量运行

只检查默认目录所有文件，不求解：

```bash
python solve.py --check-data
```

只做 16 项模型穷举核对，不运行正式实例：

```bash
python solve.py --validate-only
```

批量运行正式数据：

```bash
python solve.py --objective both --time-limit 30
```

**不指定 `--instance` 时，读取 `data/due_dates/` 下所有 `.txt`，不递归。** 当前 75 个文件×2 个目标×30 秒，求解部分最多约 75 分钟，另加建模输出时间。建议先运行一个实例。可用 `--data-dir 路径` 更换批量目录。`--validate` 表示先做小实例验证再正式求解；`--validate-only` 才只验证。

## 输出

新结果写入 `results/due_dates/`，文件名包含 `makespan` 或 `total_tardiness`，避免两种目标互相覆盖；同实例、同目标重跑会覆盖旧结果。

- JSON：主目标、状态、解码后目标值、求解器目标值、下界、gap、耗时、排列，以及 makespan / total_tardiness / tardy_jobs / maximum_lateness。
- CSV：每个工序的开始结束时间，以及该 job 的交期、最终完成时间和拖期（同一 job 的字段会在各工序行重复，不能直接对所有行累加拖期）。
- PNG：排列的最早开始甘特图。
- LP：实际提交给 SCIP 的线性模型。
- inventory.json：`--check-data` 生成的文件清单。
- validation.json：小实例核对结果。

最大延误 maximum_lateness=max_j(F[j]−d[j]) 可以是负数；总拖期只累加正的延期部分。makespan 方案和总拖期方案分别报告自己目标的下界与 gap，不能交叉使用。某种目标有多个最优解时，辅助指标未必也是最优。

MILP 与必要验证已完成；FCFS/SPT/EDD 基线见下文。RL 及其完整对照评价留到要求 3、4。

求解接口依据：https://developers.google.com/optimization/mip/mip_example

## 要求 4 的排序规则基线：FCFS、SPT、EDD

`baselines.py` 共用 `solve.py` 的读取器和最早开始解码器，保持同一排列在全部机器上执行：

- FCFS：无到达时间字段且所有 jobs 在时间 0 可用，使用文件中的 job 行顺序作为到达并列时的顺序。这是静态 FCFS 基线，不声称文件记录了真实到达先后。
- SPT：按每个 job 在全部机器上的总加工时间 Σk p[j,k] 升序。这里不是每台机器独立执行局部 SPT，否则可能破坏共同排列假设。
- EDD：按文件给定交期升序。
- SPT/EDD 同值时按原 job 编号升序，保证可复现。

在项目文件夹内运行：

```bash
python baselines.py --instance data/due_dates/1_20_5_1.txt --plot
python baselines.py
```

第一条运行一个实例并绘图；第二条默认批量运行 75 个实例的三种规则，不运行 MILP。可以用 `--rules FCFS SPT` 只选部分规则，或 `--data-dir` 更换批量目录。

输出在 `results/baselines/`：每种规则的 JSON、工序 CSV、可选甘特图，以及 `batch_summary.csv` 批量汇总；单实例运行使用独立的 `实例名_summary.csv`。每个方案都报告 makespan、总拖期、延期 job 数和最大延误。规则是确定性算法，不需要训练或求解器，也不报告 MIP gap。

计时分别报告排序时间，以及排序加解码/指标计算时间，均不含读写和绘图。它们与 MILP 的 Solve-only 耗时边界不同，不能直接描述为严格相同口径；正式耗时比较应统一测量边界并多次重复，尤其微秒级排序时间容易受系统噪声影响。

实例 `1_20_5_1` 的已运行结果：

| 方法 | Makespan | 总拖期 |
|---|---:|---:|
| FCFS | 1587 | 8871 |
| SPT（总加工时间） | 1548 | 6540 |
| EDD | 1546 | 7157 |
| MILP-makespan（已证明最优） | 1263 | 7102 |
| MILP-total_tardiness（15 秒可行解） | 1522 | 4496 |

MILP 结果来自此前保存的独立运行，不是基线脚本重新求解。该表仅说明单实例差异，不代表全部数据的结论。RL 尚未实现，要求 4 的完整比较仍待后续完成。
