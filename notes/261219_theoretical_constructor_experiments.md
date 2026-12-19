# TheoreticalPhysicsConstructor 多批次实验汇总

日期范围为 2026 年 12 月 18 日至 19 日。本记录整理三次连续实验，从最初使用 OpenAI 订阅模型完成的 20 题基线，到审阅校准后的 9 题批次，再到最后停止构造时已有的 7 道题。所有 IRT-fixed 结果均使用固定 ECI 快照拟合，EDI 与 slope 只能在相同 ECI 快照、模型覆盖和评分口径下比较。

## 实验总览

| 批次 | 数据目录 | 代码版本与模型 | 构造结果 | run / grade | IRT-fixed |
| --- | --- | --- | --- | --- | --- |
| 20 题基线 | `data/261218_astra_merged_20` | 校准前的 `TheoreticalPhysicsConstructor`。构造和部分 run 使用 TokRouter，包含 GPT-6.3 Astra、GPT-6.2 Sol、GPT-6.1 Terra、GPT-6 Luna、DeepSeek | `construct_log.jsonl` 记录 35 次尝试，其中 ready 19、rejected 10、error 6。最终有 20 个题包进入 IRT | 20 题 × 5 模型，共 100 份评分 | 20 题全部 fitted |
| 审阅校准批次 | `data/261218_calibrated_9` | 审阅提示词和拒绝审核逻辑校准后的版本，对应提交 `79e9dd3` 的改动。构造主要使用 TokRouter GPT-6.3 Astra，run 使用 Astra、Sol、DeepSeek | 74 次记录，其中 ready 8、rejected 9、error 57。原计划约 9 题，最终 8 题可用于比较 | 8 题 × 3 模型，共 24 份评分。另与基线合并为 124 条评分 | 8 题全部 fitted |
| 最后 7 题 | `data/261219_theory_30` | 以 `79e9dd3` 为基础冻结的本地包，并加入数值题提示、额外 review 约束、API usage 记录和一次 review 重试。构造采用 KapeStack GPT-6.3 Astra，部分早期尝试使用无问、Intern | 59 次 attempt 记录，其中 ready 7、rejected 4、error 48。按用户要求停止后不再继续构造 | 7 题 × 3 模型，共 21 份评分 | 7 题全部 fitted |

最后一批的 7 道题是当时已生成的可用题包。用户原先要求约 30 题且包含 5 道天文题，暂停构造后没有达到该目标。严格天体物理题没有形成可用题包，现有题目中有 4 道宇宙学或暴胀题。

## 代码版本

### 20 题基线

这批使用审阅校准前的构造器。构造产物中的 `construct/activity.json` 保存了当时的 provider、模型、阶段和 token usage。五个求解模型的固定 ECI 为 DeepSeek 156.82、GPT-6 Luna 156.65、GPT-6.1 Terra 166.77、GPT-6.2 Sol 168.18、GPT-6.3 Astra 175.08。

### 9 题校准批次

这批对应提交 `79e9dd3`，提交信息为 `Calibrate construction reviews and record the 28-task fixed-ECI comparison`。主要改动包括加强题面归一化、比较方向和统计口径的构造自检，区分阻断性风险与轻微风险，校准 `REVIEW_PROBLEM_CLARITY`，并明确“摘录未提及、无法确认”不能单独构成 blocking 风险。比较报告位于 `data/261218_calibrated_9/comparison/report.md`。

### 最后 7 题

最后一批在 `data/261219_theory_30/physicsbench` 中冻结了构造包，并应用 `data/261219_theory_30/version.patch`。补丁增加了数值题的公开材料和正反例提示，要求 review 检查数据文件的 shape、单位、顺序、标定及硬编码结果，并在构造和运行期间记录 API usage。该批次还使用 `instrument.py` 记录构造阶段、review 决策和审阅 Agent 的 token usage。

## 构造成功率与路径

### 20 题基线

`construct_log.jsonl` 中的 35 条记录为包含重试在内的 attempt 记录。

- ready 19/35，**54.3%**
- rejected 10/35，**28.6%**
- error 6/35，**17.1%**
- 最终题包目录有 20 道题。这里的 20 道题是最终基线题组规模，不能直接与 35 次含重试 attempt 相除后解释为“20 题的单次成功率”。

构造 token usage 从 20 个题包的 `construct/activity.json` 汇总。每题平均约 **1,389,642 tokens**，中位数约 **1,377,784 tokens**，20 题合计约 **27,792,840 tokens**。这些是返回 usage 的完整构造阶段之和。

### 9 题校准批次

- `construct_log.jsonl` 共 74 条 attempt 记录
- ready 8/74，**10.8%**
- rejected 9/74，**12.2%**
- error 57/74，**77.0%**
- 8 个最终题包的构造 token 平均约 **956,815 tokens**，中位数约 **846,416 tokens**，合计约 **7,654,523 tokens**

校准批次中，公开的比较报告以“成功成题中的 problem 修订率”作为主要指标。题面修订率从基线的 **20/20** 降到校准批次的 **1/8**。按构造审阅事件统计，校准批次的 Problem 审阅事件为 ACCEPT 23 次、REVISE 1 次，说明校准后的 problem 审阅更少触发修订。该批次仍有大量服务或构造错误，因此不能把 10.8% 当作仅由题面质量决定的成功率。

### 7 题批次

`attempts.csv` 和 `paths.csv` 记录了含重试的 59 次 attempt。

- ready 7/59，**11.9%**
- rejected 4/59，**6.8%**
- error 48/59，**81.4%**
- 进入 DAG 的 59 次中，DAG 通过 41 次，**69.5%**，错误 18 次，**30.5%**
- 进入 Problem 的 41 次中，通过 24 次，**58.5%**，错误 17 次，**41.5%**
- 进入 Solution 的 24 次中，通过 11 次，**45.8%**，拒绝 4 次，**16.7%**，错误 9 次，**37.5%**
- 进入 Grading 的 11 次中，通过 8 次，**72.7%**，错误 3 次，**27.3%**
- 进入 Final review 的 8 次中，通过 7 次，**87.5%**，错误 1 次，**12.5%**

`usage.csv` 的精确汇总为：ready 7 题总计 **41,634,936 tokens**，按所有 7 个 ready 题计算平均 **5,947,848 tokens/题**。其中 6 个题有完整 turn usage，完整记录的均值约 **6,374,098 tokens/题**。rejected 4 题总计 **13,614,843 tokens**，平均 **3,403,711 tokens/题**。error 48 题的已观测总量为 **76,294,879 tokens**，平均 **1,589,477 tokens/attempt**。全部 59 次 attempt 的已观测总量为 **131,544,658 tokens**，平均 **2,229,570 tokens/attempt**。错误 attempt 可能在服务断开前未返回完整 usage，因此错误组均值是下界。

## ACCEPT、REVISE、DISCARD 与拒绝审核

### 20 题基线

基线题包的 validation 产物中共记录 60 个阶段审阅决策事件。

- ACCEPT 18/60，**30.0%**
- REVISE 42/60，**70.0%**
- 这批记录中没有可直接计数的 DISCARD 阶段决策事件
- 有 13 个 rejection audit，均为 **OVERRULE**。审阅 Agent 驳回后，负责审核的 Agent 将这些拒绝全部驳回，允许继续修订或接受。因此“审核 Agent 接受拒绝”的观测比例为 0/13，审核 Agent 驳回拒绝的比例为 **13/13 = 100%**。

该批次的高 REVISE 率是校准前问题的一部分，主要原因包括题面暴露研究思路、定量交付项超过论文证据、公开输入边界不足和评分样例覆盖不完整。

### 9 题校准批次

校准批次的关键指标是 Problem 审阅显著收紧，同时构造侧加强了公开边界与数值输入检查。

- Problem 审阅事件：ACCEPT 23/24，**95.8%**
- Problem 审阅事件：REVISE 1/24，**4.2%**
- 题面修订率按成功题统计为 **1/8 = 12.5%**，相比基线 20/20 明显下降
- 现有校准产物没有形成可与最后一批完全同构的全阶段 DISCARD 事件表，因此不把“无记录”解释为 0 概率
- rejection audit 中可见 1 个 OVERRULE。审核 Agent 对该拒绝进行了驳回并要求修订

### 7 题批次

`paths.csv` 中的 review decision 统计按阶段进入数计数。

| 阶段 | ACCEPT | REVISE | DISCARD |
| --- | ---: | ---: | ---: |
| Problem | 15/26 = **57.7%** | 11/26 = **42.3%** | 0 |
| Solution | 10/12 = **83.3%** | 2/12 = **16.7%** | 0 |
| Grading | 7/8 = **87.5%** | 1/8 = **12.5%** | 0 |
| Final review | 5/7 = **71.4%** | 0 | 2/7 = **28.6%** |

最后一批共有 18 次 rejection audit：OVERRULE 17 次，**94.4%**；UPHOLD 1 次，**5.6%**。因此负责审核拒绝的 Agent 大多数时候认为拒绝理由不足，允许流程继续；只有 1 次拒绝被接受并最终保留。这里的 audit 是按审核事件计数，不是按最终题目计数。

## Run 与评分 token usage

### 20 题基线

20 题基线完成 20 题 × 5 模型的 100 份评分。模型平均分为：GPT-6 Luna **35.925**，GPT-6.1 Terra **66.325**，GPT-6.2 Sol **86.750**，GPT-6.3 Astra **83.296**，DeepSeek V4.1 Flash **20.800**。该批次运行 token 以当时的 run metadata 为准，当前汇总文件没有像最后一批那样统一导出 `runs.csv`，因此本 note 不伪造一个跨模型平均 token 数字。

### 9 题校准批次

校准批次完成 8 题 × 3 模型，共 24 份评分。其主要用途是与基线做 IRT-fixed 比较。该批次的运行归档和 grade 文件保留在 `data/261218_calibrated_9/runs` 与 `grades`，但没有统一、完整的 run token 汇总表，因此只报告可复现的分数和 IRT 指标，不将缺失 usage 当作零。

### 7 题批次

最后一批共有 21 份评分记录。按 `runs.csv` 的已观测 token：

- DeepSeek V4.1 Flash：7 个评分 run 中 6 个有 token，均值 **1,049,085 tokens/run**。只有 2 个 run 正常 finished，finished run 均值 **666,959**。4 次 timeout、1 次 call limit 使该均值受失败重试影响。
- GPT-6.2 Sol：7 个评分 run，均值 **240,837 tokens/run**。6 个 finished run 的均值 **185,513**。
- GPT-6.3 Astra：7 个评分 run，均值 **188,219 tokens/run**。6 个 finished run 的均值 **137,086**。

最后一批评分平均分为 DeepSeek **25.357**、Sol **77.429**、Astra **78.571**。非 finished 运行保留在归档中，评分结果按现有 grader 输出记录，不能与完整提交的 finished run 混为同一质量结论。

## IRT-fixed 结果

### 20 题基线

使用 5 个模型的 100 份评分和固定 ECI。20 题全部拟合。

- EDI 均值 **167.182**，中位数 **162.660**，范围 **147.734–207.620**
- slope 均值 **0.311**，中位数 **0.339**，范围 **0.025–0.683**

### 校准批次与基线共同三模型比较

为控制模型覆盖，报告使用 Astra、Sol、DeepSeek 三个共同模型。基线 20 题、校准 8 题，共 84 条评分。

| 题组 | 题数 | EDI 均值 | EDI 中位数 | slope 均值 | slope 中位数 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 基线 | 20 | 166.52 | 162.75 | 0.335 | 0.310 |
| 校准 | 8 | 172.43 | 163.87 | 0.373 | 0.453 |
| 基线与校准合并 | 28 | 见 `irt_fixed_common_84.json` | 见文件 | 见文件 | 见文件 |

校准批次相对基线的共同三模型变化为 EDI 均值 **+5.91**，中位数 **+1.13**；slope 均值 **+0.039**，中位数从 **0.310** 增至 **0.453**。但校准批次不同论文，且部分模型缺交，不能将变化单独归因于 review 校准。

### 7 题批次

使用 3 个模型的 21 份评分和同一 ECI 快照。7 题全部拟合。

- EDI 均值 **164.422**，中位数 **164.728**，范围 **133.638–203.829**
- slope 均值 **0.277**，中位数 **0.236**，范围 **0.088–0.509**
- 每题都有 3 个模型、3 个 distinct ECI，fit status 均为 `fitted`

7 题逐题 EDI 和 slope 见 `data/261219_theory_30/irt-fixed.json`。最后一批相对校准批次的 EDI、slope 变化不应直接解释为构造器改动，因为题目集合、服务、失败样本和缺交情况均发生变化。

## 结论

1. 审阅校准最明显的效果体现在 Problem 的 REVISE 率。基线成功题中几乎每题都经历修订，校准批次成功题的修订率降至 12.5%。
2. 最后一批的整体成题率不能代表构造器科学质量。81.4% 的 attempt 以 error 结束，主要受到服务连接、并发限制、超时和回退模型可用性影响。
3. 最后一批中 rejection audit 的 OVERRULE 比例为 94.4%，表明拒绝审核 Agent 经常认为拒绝理由不足。需要进一步校准 rejection 证据门槛，减少“先拒绝、后驳回”的循环。
4. 校准后共同三模型的 EDI 和 slope 均值上升，但这些变化同时受选题和缺交影响。最后 7 题的 EDI 均值为 164.42，slope 均值为 0.277，处于基线和校准批次的混合范围内。
5. 当前最可靠的比较是固定 ECI、共同模型、同一评分配置下的 IRT-fixed 结果。跨批次绝对 EDI 与 slope 仍需结合题目组成、缺交率和服务状态解读。

## 主要数据文件

- 基线构造：`data/261218_astra_merged_20/construct_log.jsonl`
- 基线 IRT：`data/261218_astra_merged_20/irt_fixed.json`
- 校准比较：`data/261218_calibrated_9/comparison/report.md`
- 校准 IRT：`data/261218_calibrated_9/comparison/irt_fixed_common_84.json`
- 最后一批构造路径：`data/261219_theory_30/paths.csv`
- 最后一批构造 token：`data/261219_theory_30/usage.csv`
- 最后一批 run token：`data/261219_theory_30/runs.csv`
- 最后一批 IRT：`data/261219_theory_30/irt-fixed.json`
