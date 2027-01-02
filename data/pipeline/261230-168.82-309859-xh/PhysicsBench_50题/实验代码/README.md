# 实验代码

## 1. 本地复核

在 `PhysicsBench_50题` 目录运行。复核从封存的匿名评分、答卷附件及物理参数开始，使用临时目录计算并对照原始成绩。

| 任务 | 命令 |
|---|---|
| 复算分数、核对题组、匿名包、会话和 token | `python3 -B 实验代码/复核.py` |
| 追加候选、两套参考算法和全部删项对照 | `python3 -B 实验代码/复核.py --physics` |
| 单独核对 token 台账 | `python3 -B 实验代码/token统计.py --check` |
| 从原始台账重新生成 token 报告和三份 CSV | `python3 -B 实验代码/token统计.py` |

本机复核使用 Python 3.12.16 与 Node.js 24.24.0。物理计算另用 NumPy 2.5.4、SciPy 1.18.1，版本见 [requirements.txt](requirements.txt)。基础复核只需 Python 标准库和 Node.js。Python 请保留断言检查。

## 2. 测试实际使用的源码

[engine](engine/) 和 [design](design/) 中的 37 个原始文件逐字节对应[封存源码包](../统计与复核/实验流程源码.zip)。另附 [group.js](engine/group.js)、[复核.py](复核.py) 和 [token统计.py](token统计.py)，供当前 50 题目录独立复算。

| 环节 | 代码与输入 |
|---|---|
| 分轮与每轮主控 | [campaign.py](engine/campaign.py) · [wave.py](engine/wave.py) |
| 候选生成、题面构造、物理删项 | [physics.py](engine/physics.py) · [题面模板](design/blueprint.base) · [推导模板](design/math.base) |
| 部分解与难度筛查 | [difficulty_screen.py](engine/difficulty_screen.py) · [screen.py](engine/screen.py) |
| 参考程序生成与双路计算 | [codegen.py](design/codegen.py) · [傅里叶法](design/fourier.py) · [格点法](design/position.py) |
| 隔离运行与会话检查 | [run.py](engine/run.py) · [direct.py](engine/direct.py) · [audit.py](engine/audit.py) · [incident.py](engine/incident.py) |
| 题面封存、作答与匿名评卷 | [exam.py](engine/exam.py) · [验包](engine/verify_packs.py) · [解题提示](engine/base/frozen/solver.txt) · [评卷提示](engine/base/frozen/rater.txt) |
| 原评分与拟合 | [评阅规则](engine/base/frozen/rule.md) · [评分程序](engine/base/measure.js) · [拟合器](engine/base/frozen/grading.js) · [复算](engine/rescore.js) |
| 结果与核验 | [snapshot.py](engine/snapshot.py) · [analysis.py](engine/analysis.py) · [evidence.py](engine/evidence.py) · [complete50.py](engine/complete50.py) |
| 原运行计量与调度状态 | [account.py](engine/account.py) · [quota.py](engine/quota.py) · [watch.py](engine/watch.py) |

原始调度程序会启动 Codex CLI，依赖运行时账户、本机沙箱路径和当时的会话状态。原始收尾脚本还引用历史对照目录。归档保留这些源文件的原貌。复核本次结果请使用本页第一节的命令，无需旧目录、登录凭据或模型调用。

## 3. 从代码追到原始记录

[岗位与提示词](运行依据/岗位与提示词.csv)列出 825 个正式会话和 1 次 W52 选文无效输出。路径从 50 题文件夹开始，完整指令取自每个任务的 `job.json`，同一岗位的输入与运行事件可追溯至对应目录。

- 每轮 `options.json` 保存三组候选，`config.json` 记录选中方案。[初始去重配置](运行依据/初始去重.json)仅保留进入 W50 前用过的结构、反射与标定组合。
- 每轮 `inbox/`、`jobs/` 分别保留岗位输入、过程、答卷和计算附件。Solve0、1、2、3 依次代表 Luna、Sol、Astra 和 6.3 Astra。末尾 A、B 对应两道题。
- 题目目录下的 `frozen/details/` 含这道题对应的两套已配置计算脚本和运行日志。双评映射见 `anon.json`，原始档码见各评卷人的 `output/marks.tsv`。
- [续跑前 44 题快照](运行依据/前44题复核.json)用于检查补齐最后六题前后的分数。历史运行汇总和日志见 `运行依据/account.json`、`运行依据/report.log`，其中包含前期校准。正式 50 题的消耗按[直接台账](../实验记录/records/响应.csv)单独统计，共用开销按[共用台账](../实验记录/records/全程调度与开发.csv)单列。
