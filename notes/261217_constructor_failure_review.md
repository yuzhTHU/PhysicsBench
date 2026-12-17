# 构造失败复盘

样本固定为北京时间 2026 年 12 月 17 日 08:15:28 前的 44 条终止记录。每篇论文按最后一次失败归一类，中途的 429 单列。失败草稿随临时目录回收，逐题归类依据终止日志，典型案例再核对 PDF、本地附件或用临时样例复现。表中的日志类别记录构造器在哪一步停下，论文是否确实缺证据由案例复核区分。

[逐题分类 CSV](../data/261217_constructor_batch/failure-review-0815.csv) · [原始失败快照](../data/261217_constructor_batch/failure-review-0815.json)

## 44 次终止原因

| 最后一次失败类型 | 理论 | 计算 | 实验 | 合计 |
| --- | ---: | ---: | ---: | ---: |
| 公开范围、证据或公式冲突未解 | 5 | 9 | 2 | 16 |
| 题包缺可用的原始观测 | 0 | 0 | 11 | 11 |
| 附件路径或打包失败 | 0 | 0 | 5 | 5 |
| JSON 字段、测量表或题面文本检查失败 | 1 | 5 | 3 | 9 |
| 构造阶段超时 | 0 | 1 | 2 | 3 |
| 总计 | 6 | 15 | 23 | 44 |

30 篇在中途至少遇到一次 429，其中无问 23 篇、Intern 29 篇，两家都触发的有 22 篇。最终明确以 429 终止的有 0 篇。3 篇超时均在主、备网关限流后转到 TokRouter，最终只能确认超时，其中一篇同时出现图片工具找不到文件的错误。例如 A long-period transient with a Sun-like companion 依次遇到两家 429，TokRouter 在研究阶段 540.41 秒超时，还没走到材料或题面检查。

## 原论文和附件复核

- **确有复现材料缺口。** 太极拖曳补偿与姿态控制仿真论文第 16 页明确说明没有公开研究数据或软件，进一步数据需联系作者。本批也没有附件。为论文中的全系统数值收敛和精度定义可独立复查的交付，需要更多原始输入。异常点处共振隧穿论文第 7 页也将数值结果及所用代码列为向作者索取。 [太极论文](<../data/physics_papers/2026/10/Physical Review Applied_Ke An_Taiji drag-free and attitude control system Modeling and end-to-end simulation for the science mode.pdf>)
- **本批没取齐材料。** 液体中的阿秒电子回碰干涉论文第 9 页给出 ETH 数据仓库 DOI `10.3929/ethz-c-000807811`，本地仅有补充 PDF。系外行星成像论文第 8 页给出 JWST 观测的 MAST 来源，本地压缩包为 FLIP 代码，里面的 NumPy 文件是掩膜。这两条报错说明当前封装缺观测，论文均提供了数据来源。 [电子回碰论文](<../data/physics_papers/2026/12/Nature_Angana Mondal_Attosecond interferometry of electron recollision in solutions.pdf>) · [系外行星论文](<../data/physics_papers/2026/11/Nature_Rodrigo Ferrer-Chavez_Imaging exoplanets below the telescope stability limit.pdf>)
- **公式被题面检查误判。** MeerKAT 等离子体湍流题的日志把 `1+βᵢ^(−1/2` 报成找不到的输入。我用临时题面复现了同一报错。数学式中相邻的方括号和圆括号匹配到了 Markdown 链接的正则。给两者加间隔后通过检查，科学内容没有变化。 [文本检查代码](../src/physicsbench/core/public_materials.py)
- **附件校验与打包看了不同的源目录。** 液滴摩擦论文第 7 页指向补充数据，本地 `SI6.xlsx` 确实含 16 个作图数据工作表。失败选用的 `footprints.png` 在原附件里不存在。我用临时文件复现了 agent 工作目录校验通过、正式题包从 `sources/` 复制时失败的行为。日志足以定位路径问题，工作表能否满足那道题所需的原始图像仍需按交付项核对。 [液滴论文](<../data/physics_papers/2026/09/Communications Physics_Youhua Jiang_Self-similar effective-to-apparent contact line length ratio in droplet friction on textured surfaces.pdf>) · [公开附件复制代码](../src/physicsbench/constructor/construction_plan.py)
- **原文有冲突，但可保留同一个理论问题。** Oldroyd-B 电对流论文第 6 页文字中阈值写作 `(TcN/κ)(1−β)`，代入论文参数得约 0.0218。直接从同页式 (3.6) 的括号为零推得约 2.179，与第 9 页数例 2.1791 一致。构造器识别了真冲突，但修复机会只回到公开材料阶段。可把有方程及数例支持的勘误写入私有记录，题面仍请解题者从原方程自主发现阈值。另一个自相似理论案例也能用缩放变量独立核验原文时间指数的符号。 [Oldroyd-B 论文](<../data/physics_papers/2026/10/Journal of Fluid Mechanics_Yong-Hao Huang_Oscillatory onset and scaling laws of electroconvection in Oldroyd-B fluid at high Weissenberg numbers A reduced analytical theory.pdf>) · [大偏差论文](<../data/physics_papers/2026/11/Physical Review Research_Vittoria Sposini_Dynamical large deviations, self-similarity, and criticality.pdf>)

同一条公开范围错误可以同时涉及原文缺数据和构造器锁错目标。当前的 16 条只能作为复核清单。值得保留原始证据要求，优先处理可复现的数学文本和附件校验问题。对能由独立方程和文中例值相互印证的原文勘误，可以保留原始研究问题，同时修正私有依据。

派发已暂停。暂停标记覆盖构造阶段，最初 3 个已启动作业可继续当前论文，自动接手的调度器保持暂停状态并处理已有题包的下游工作。 [暂停标记](../data/261217_constructor_batch/construct.pause.json)
