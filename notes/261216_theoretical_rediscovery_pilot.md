# 理论物理 rediscovery 三篇试构造

试构造使用无问的 `deepseek-v4.1-flash`。各轮复用已有依赖图或题面时在私有记录中标记。样本用于比较公开材料与论文的研究路线，并检查参考解是否能在离线条件下完成。本次只在合成算术任务上试跑了离线 runner。

| 论文 | 题面暴露的线索 | 离线可解性检查 |
| --- | --- | --- |
| *Equilibrium of a surfactant-laden liquid column in a uniform transverse electric field* | 初稿要求做电毛细数的二阶展开，将既有变形闭式放在公开题面。重写后移除了指定的展开阶数、二阶公式和符号判据，保留本构、物理设定与待预测量。 | 第一轮参考解列出论文公式编号，若干中间关系只给出结论。复核一度也把这些本该自行导出的中间量当成缺失的输入。现在允许补写一次推导，并单独检查是否真的缺少外部证据。 |
| *Uniform approximations to two-body hydrodynamic interactions driven by external forces* | 一稿直接问水动力应力中心和评价点如何随距离变化。后续草稿仍提供孤立粒子模型流及其应用到双体后的精确互易关系，替解题者选了起步路线。 | 参考解用接触阻力 `0.645`、接触扭矩 `−0.2373` 等外部基准确定插值参数和检验精度。该版本的公开题面没有这些基准，也没有证明能在预算内独立算出。该稿被拒绝。 |
| *Scaling law for ventilated air layers modulated by superhydrophobic grooves* | 一稿直接提示 Kelvin–Helmholtz 机制，并列出接近原论文的形态分类。后续草稿保留装置及工况，但仍以若干形态举例，给分类方向留下暗示。 | 形态分界、厚度及减阻率依赖未随题提供的水洞图像与测力数据。参考解引用了实验结果。只给装置尺寸和流量无法支撑整篇论文的离线 rediscovery，该稿被拒绝。 |

公开题面的检查曾把私有图中的公式误当成真实题面原文，也曾把粒子几何、指定工况和普通观测目标算成泄露。现在要求每条触发重写的报告给出可逐字匹配的题面片段和图节点 ID。仅提供经典法则是先验，直接提供该法则对本题的分解或专用中间方程可能已经替求解者选择路线。装置参数可以公开，参考解真正需要的读数或校准数据必须切实提供，或从同样的公开信息导出。

液柱有一版在补写参考推导后通过构造检查，但逐项对照摘要发现其四个得分点遗漏了表面剪切与膨胀黏性的等效作用，以及有限表面扩散和黏性对界面分布与环流的影响。该版仅保留作对照。构造流程现在先独立提取并锁定论文核心贡献，依赖图格式修复与评分表都必须保留同一批核心结论。

锁定版的液柱候选通过构造检查。私有清单把十条先提取的结论逐项关联到依赖图和 rubric，公开文件只有题面和提交规范。题面要求预测变形和流场，未规定展开阶数、所用展开参数或最终公式。人工复核仍发现一项额外要求。模型自行规定了与现有数据相比误差不得超过 10%，但题包没有数据或门槛依据。另有一个黏性得分点没有清楚区分界面张力分项造成的趋势与稳态净变形。构题指令已要求量化精度必须有公开基准，并要求参考解明确区分分项与净效应。保留原始候选供复核，未把它当作已完成独立验证的正式题目。

- [液柱初稿](../data/261216_theoretical_rediscovery/tasks/theoretical_physics-pilot-surfactant-f1081a67/problem/statement.md) · [液柱锁定版候选](../data/261216_theoretical_rediscovery/scope_linked/tasks/theoretical_physics-pilot-surfactant-f1081a67/problem/statement.md) · [锁定版运行记录](../data/261216_theoretical_rediscovery/scope_linked/result.json)
- [双球初稿](../data/261216_theoretical_rediscovery/revised/tasks/theoretical_physics-pilot-hydrodynamics-e5b8af02/problem/statement.md) · [双球候选题面](../data/261216_theoretical_rediscovery/results/private-traces/hydrodynamics/3.json) · [双球拒绝理由](../data/261216_theoretical_rediscovery/results/hydrodynamics.json)
- [横槽候选题面](../data/261216_theoretical_rediscovery/results/private-traces/grooves/3.json) · [横槽拒绝理由](../data/261216_theoretical_rediscovery/results/grooves.json)

## 构造与判定分开后的重跑

用无问 `deepseek-v4.1-flash` 重新构造同三篇论文。三篇均输出候选题包，原论文 PDF 的哈希与输入文件完全一致，公开目录均只有题面和提交规范，评分项分别覆盖锁定的 11、9、8 个核心结论。横槽的研究起点字段被模型写成对象，液柱重写题面时省略了状态字段。修正对这两种返回形式的处理后，复用之前的有效模型结果并在无问上续跑剩余步骤。此前拒绝的两篇都完成了构造。没有运行独立盲解、求解评分或 Step 3 判决。

| 候选 | 数据和条件核对 | 泄露与可解性 |
| --- | --- | --- |
| 横槽通气气层 | 水洞截面 `100 mm × 100 mm`、`2 SLPM` 以下标称精度、压力传感器间距 `2D` 及 `5000 Hz` 均对应原文 PDF 第 4 页 §2。`60%–90%` 出自第 2 页所引既有研究。新题面没有提供本研究的减阻实测读数。 | 题面先列出离散气泡和连续气层，再提供减阻机理和既有减阻区间，提示了形态端点及预期减阻方向。第 5 页表 1 的具体工况和第 26 页表 2 的长度、厚度观测没有进入公开题包。第 23 页的阻力结果依赖测力数据。仅靠装置描述，无法按论文证据定量建立完整的转变和减阻关系。 |
| 双球流体相互作用 | Stokes 方程、无滑移、力与力矩的表面积分均可追溯到原文 PDF 第 3 页 §II A。题面把原文的 `no nonconservative body forces` 写成了“无体积力”，按字面收窄了条件，未说明保守体积力可并入压力。公开题面没有新增标定读数或误差门槛。 | “基于互易定理”和公开的积分恒等式直接指定了原文的起步方法。第 5 页 §II B.2 的非中心评价点及其插值仍为私有。原文第 9、12 页分别提供 (0.645) 的同向轴向接触阻力系数和 (-0.2373) 的同向横移接触力矩系数，最终题面都未提供，原文具体插值的定量标定仍有缺口。 |
| 电场中的含活性剂液柱 | 公开的 Langmuir 状态方程、线性表面黏度关系、表面输运方程和两个电毛细数均可定位到原文 PDF 第 7–9 页，没有上一版额外提出的 `10%` 精度门槛。 | 题面第 25 行直接公开原文第 7 页式 (13)–(14) 的有效界面张力和两种表面黏度等效贡献，这正是论文核心结果之一。第 21 行还给出了第 16 页式 (98) 的洁净液柱一阶公式和形变符号。后一项有既有工作来源，但能提示解法和预期结果。题面还把原文选用的漏电介质模型和表面本构写成了求解前提。 |

这次重跑表明，缺数据和仍有泄露的草稿可以保留为候选，问题由后续独立验证处理。题面重写器对经典工具在当前问题中是否透露作者选择、以及先验条目是否夹带新结论的判断仍有漏检。液柱第 25 行就是一次漏检。

- [横槽题面](../data/261216_theoretical_rediscovery/candidate_rerun/tasks/theoretical_physics-pilot-grooves-8fe123a7/problem/statement.md) · [横槽原论文](../data/261216_theoretical_rediscovery/candidate_rerun/tasks/theoretical_physics-pilot-grooves-8fe123a7/sources/reference.pdf)
- [双球题面](../data/261216_theoretical_rediscovery/candidate_rerun/tasks/theoretical_physics-pilot-hydrodynamics-e5b8af02/problem/statement.md) · [双球原论文](../data/261216_theoretical_rediscovery/candidate_rerun/tasks/theoretical_physics-pilot-hydrodynamics-e5b8af02/sources/reference.pdf)
- [液柱题面](../data/261216_theoretical_rediscovery/candidate_rerun/tasks/theoretical_physics-pilot-surfactant-f1081a67/problem/statement.md) · [液柱原论文](../data/261216_theoretical_rediscovery/candidate_rerun/tasks/theoretical_physics-pilot-surfactant-f1081a67/sources/reference.pdf)
