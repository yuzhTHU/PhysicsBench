# 理论物理构造器七步试跑

## 私有研究图

`ResearchGraph[Kind]` 是构造器共享的冻结 dataclass。图字段是 `main_question`、`main_result_id` 和 `nodes`。每个 `ResearchNode[Kind]` 记录节点 ID、类型、内容、原文位置、原文证据和前置节点 ID。主结论保存在 `main_result_id` 所指的节点中。

理论图的类型是 `TheoreticalResearchGraph`。其 `kind` 取值为 `required_prior`、`contextual_prior`、`research_judgment` 或 `result`。从 `construct/research.json` 读入时检查唯一 ID、前置引用、节点入度、无环和唯一汇点。其他构造器可以使用相同的字段布局，分别定义自己的节点类型。

## 试跑设计

取本地 2026 年论文中的含表面活性剂液柱、双球流体相互作用和胶子质量生成，后来用一篇较短的零张力弦论文复测。每篇先用无问 `deepseek-v4.1-flash`。胶子论文在公开边界阶段遇到 Responses 流提前断开，随后按工作区约定用 Intern `deepseek-v4.1-flash-1017`。双球对照重用同一张已通过结构检查的研究图，观察公开材料和出题指令变化的效果。各次调用的 provider、模型、耗时及可用的 token 统计保存在题包的 `construct/activity.json`。原始试跑记录位于 [试验目录](../data/261217_theoretical_constructor_pilot/)。

## 按环节核对

### 1. 论文抽取与建图

第一次液柱试跑在研究图阶段用时约 10 分钟后超时。胶子图的一次 Agent 自检把前置依赖的方向读反，误报了本来可以从主结论回溯到的节点。现有实现给 PDF 生成临时的按页文本，提示从主结论沿 `depends_on` 反向遍历，格式重试可读取同一步上次写出的草稿。

传输失败仍会清理临时题包。胶子和零张力弦切到 Intern 时重新读了论文，双球则通过试验脚本复用了已通过格式检查的依赖图。可以按阶段保存已校验的私有产物，使后备服务只续跑出错的阶段。

图通过结构检查仍可能忠实度不足。Intern 的胶子图把原文 PDF 第 2 页式 (5) 的动能函数 $J(p^2)$ 抄成 $P(p^2)$。这个记号沿 `research.json`、`public.json`、题面一路传到了 `derivation.json`。同一张图还把色禁闭要求出现质量尺度写成系统先验，使题面在询问动力学质量生成的同时已给出接近肯定的提示。

液柱重跑的唯一汇点 `r_D_second_order` 和主问题只覆盖稳态形变。论文摘要和 PDF 第 24 页结论还将表面活性剂参数对界面输运与液柱内部环流的影响作为主要贡献。图将这些贡献保留在 `r_marangoni_pes` 与 `r_B_effect` 等下游推导可见的节点中，但出题 Agent 只收到主问题和先验，题面只追问形变。第 1 步需要逐条对照摘要和结论中的核心主张，并检查主问题及主结论是否覆盖这些贡献。已产生的推导讨论了环流，题面依然缺少相应的交付要求。

零张力弦题暴露了主问题措辞的另一类问题。它直接问“相对局域重标度”是否应当被规范化，并把“一个额外的第一类约束”写进了主问题。原文摘要把这项额外约束作为结果。更开放的问法可以从零张力极限的理论是否完整体现内在世界面的冗余开始，再要求给出对约束和物理构型分类的影响。Intern 续跑的图还将有限张力阻碍作为先验，题面第 72 行转写式 (2.15) 时丢失括号。原式的 $T^2$ 乘在整项上，题面只把它乘到第一项，直接改变了待研究的零张力极限。该节点的 `source_evidence` 其实正确记录了括号，错误从同一节点的 `statement` 传入题面。

### 2. 公开边界与出题

双球初稿两项接触标定值 $0.645$ 和 $-0.2373$ 分别可追溯到 PDF 第 9 页和第 12 页。初稿已经保留作者的应力中心插值公式为私有，但第 33 行出现了“流体动力学应力中心”这个关键概念。公开材料还漏掉了第 7 页式 (23) 前约定长度以半径 $a$ 无量纲化的条件，导致题面把同一个 $r_i$ 同时用于有量纲位置矢量和孤立球流场公式。

双球初稿把旧方法在近场常需额外加入润滑修正的背景，改写成了所有解法都必须显式并入短程润滑阻力。提交规范还禁止使用题面未给的算法。原文的贡献恰恰是构造无需另加润滑项的统一近似。初稿也把只对同半径、平移不转动球体做定量示范的第 III 节扩展为任意输入角速度都须给出全间距定量结果。

针对上述问题，公开材料现区分 `premise`、`calibration`、`context`，并将用途与材料正文一起交给出题 Agent。出题指令明确允许解题者自行提出并论证假设、近似和方法。标定条件用于检验推导，题面背景不应转化为对解法的硬性限制。

双球对照稿确实把接触值改成给定的校验锚点，取消了强制显式叠加润滑，并允许选择解析、渐近或数值路线。它仍遗漏式 (23) 的无量纲约定，且进一步要求绕连心线和垂直连心线的同向、反向转动系数及耦合项，超出了原文第 III 节的定量示范。公开材料给了候选前提和主问题，却没有把原论文分别计算了哪些物理量、哪些构型交给出题 Agent。下一步可在 `public.json` 中加一份公开交付清单，把目标量、构型和适用范围一并锁定，再交给出题 Agent 组织语言。

液柱重跑还把原论文采用的 Taylor–Melcher 框架、Langmuir 状态方程和一阶清洁液柱的形变符号判据都列为必需的研究先验。题面同时给出了 $B_\infty=B_{\kappa\infty}+B_{\mu\infty}$，提示哪两个黏性作用会合并。此处有必要把“该工具在论文发表前已知”和“该工具在本研究中已经选定”分开记录。公开清单可以保留物性、几何和确需提供的观测，并将方法选择留给解题者。

- [初稿题面](../data/261217_theoretical_constructor_pilot/two-body-revised/baseline/problem/statement.md)
- [对照稿题面](../data/261217_theoretical_constructor_pilot/two-body-revised/preview/problem/statement.md)
- [对照稿提交规范](../data/261217_theoretical_constructor_pilot/two-body-revised/preview/problem/submission_spec.md)

### 3. 推导与评分的后续改进

推导产物应能逐条关联公开前提、对应的论文位置和计算结果。目前的结构检查能检查每个图结果和研究判断是否有条目，胶子例子表明它还无法识别式 (5) 之类的原文与题面冲突。可以让推导 Agent 把遇到的前提冲突连同原文位置和题面原句返回给公开边界，修订后再写参考解。缺观测或需要更正的公式属于题包材料问题，近似、模型与求解路线属于研究判断。

双球重写稿的推导已经明确记录，一般的角速度驱动与纯扭矩驱动没有原文的定量结果，完整阻力曲线也未随题提供。它仍通过了图节点覆盖检查，因为图中只要求计算四种平动示例。参考解第 148 行明确写出缺少定量转动系数，评分规则的 `rotational_and_coupling_functions` 却给同一要求分配了 10 分。下游需要把参考解与题面逐项对齐，发现越界的任务要求时把它退回出题环节修改。该修订可在构造流程内处理，独立的质量判决仍由 Task Validation 执行。

评分只应奖励对主问题的科学论证和结果。一条事先给出的标定值，可以作为检查一个新模型的工具。题面若直接要求复述该数值，它本身不构成值得独立计分的发现。

## 已核对题包

胶子题的 Intern 运行耗时 271 秒，已包含七步产物。题包的 `reference.pdf` 与输入原文哈希一致，公开文件引用与 100 分评分规则均通过程序检查。评分中的阈值推导仍要求真正给出 $\alpha_c=\pi/(3C_A)$，而“会产生质量尺度”和格点证据相关分项部分复用了题面所给的信息。

- [胶子题面](../data/261217_theoretical_constructor_pilot/tasks/theoretical_physics-pilot-gluon-7704dfd3/problem/statement.md)
- [胶子研究图](../data/261217_theoretical_constructor_pilot/tasks/theoretical_physics-pilot-gluon-7704dfd3/construct/research.json)
- [胶子推导](../data/261217_theoretical_constructor_pilot/tasks/theoretical_physics-pilot-gluon-7704dfd3/construct/derivation.json)

双球首轮在推导阶段超时。重用已完成的研究图后，无问完成其余六个构造阶段，耗时约 930 秒，其中推导耗时 333 秒。重写保留了原论文中的两个真实标定值，也兑现了解题方法的开放性。题面、参考解和评分出现的转动范围冲突仍待处理。

- [双球参考解](../data/261217_theoretical_constructor_pilot/two-body-revised/tasks/theoretical_physics-pilot-two-body-fd402b59/solution/answer.md)
- [双球评分规则](../data/261217_theoretical_constructor_pilot/two-body-revised/tasks/theoretical_physics-pilot-two-body-fd402b59/grading/rubric.json)

液柱使用无问重跑，约 1,365 秒后完成。题面已经给出形变方向的符号判据，rubric 仍给该判据分配了 14 分。另有 20 分的变形幅值项接受正确的一阶首项，论文原创的二阶修正只作为可选扩展。推导虽然算到了二阶并讨论了流动环流，这两类研究成果在公开交付和评分中都没有得到同等覆盖。

- [液柱题面](../data/261217_theoretical_constructor_pilot/tasks/theoretical_physics-pilot-liquid-column-d5e12ff3/problem/statement.md)
- [液柱推导](../data/261217_theoretical_constructor_pilot/tasks/theoretical_physics-pilot-liquid-column-d5e12ff3/construct/derivation.json)
- [液柱评分规则](../data/261217_theoretical_constructor_pilot/tasks/theoretical_physics-pilot-liquid-column-d5e12ff3/grading/rubric.json)

零张力弦在无问上推进到推导阶段后超时，Intern 从论文重新构造，约 342 秒后完成。rubric 的 `zero_tension_limit_and_obstruction` 给了 14 分，同时沿用了丢括号的公式，要求求解者从该式得出“整体正比于 $T^2$”。这项冲突应由公开材料修正后再生成参考解及评分规则。

- [零张力弦题面](../data/261217_theoretical_constructor_pilot/tasks/theoretical_physics-pilot-null-string-353b72a0/problem/statement.md)
- [零张力弦研究图](../data/261217_theoretical_constructor_pilot/tasks/theoretical_physics-pilot-null-string-353b72a0/construct/research.json)
- [零张力弦评分规则](../data/261217_theoretical_constructor_pilot/tasks/theoretical_physics-pilot-null-string-353b72a0/grading/rubric.json)

四个成题的研究图均能反序列化并通过图结构检查，题面引用和题包布局均通过程序检查，原文 PDF 哈希一致，评分规则均合计 100 分。现有本地测试 73 项通过，最后一次定向复核的理论构造器测试 5 项通过。
