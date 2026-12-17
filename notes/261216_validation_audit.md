# 93 道题的验证判词复核

93 道题得到 1 个 ACCEPT、92 个 REVISE、0 个 DISCARD。公开要求和评分规则确有重复出现的问题。这个 REVISE 比例也包含了审阅环境缺料、独立正例写失败和验收措辞待澄清，因此不能用来估算科学结论的错误率。

## 原因统计

每道题只读取最终判词指向的那一次验证。下表统计各审查维度至少报告一条风险的题数，同一道题可以出现在多行。

| 审查维度 | 涉及的 REVISE 题数 | 风险条数 |
| --- | ---: | ---: |
| 题面清晰度 | 81 | 203 |
| 评分正确性 | 67 | 99 |
| 来源与科学表述 | 62 | 96 |

42 道同时被三个维度标记。92 道 REVISE 中，91 道至少有一个维度记录风险。剩下的 JHEP 题三个维度的风险列表均为空，最终判词要求补验独立正例。唯一 ACCEPT 也没有记录风险，保存的正例、部分解和错例得分依次为 100、25、0。

按风险短标题归纳，常见子类包括交付物或格式不清 41 道、部分分粒度过粗 38 道、容差或校验规则及可疑满分 27 道、科学结论的适用条件或表述范围 21 道、评分诊断截断 8 道。这些是对审查意见的多标签统计，具体问题是否成立需要逐题查看证据。[逐题归因表](/mnt/mergerfs/yuzihan/MergedWorkSpace/50-PhysicsBench/PhysicsBench/data/261215_irt_validation/analysis/validation_audit/task_reasons.csv)

| 题型 | 题数 | REVISE | 存档探针全部通过 | 至少一个存档探针得分区间未通过 |
| --- | ---: | ---: | ---: | ---: |
| 实验物理 | 47 | 47 | 44 | 3 |
| 计算物理 | 9 | 9 | 9 | 0 |
| 理论物理 | 37 | 36 | 12 | 25 |
| 合计 | 93 | 92 | 65 | 28 |

92 道 REVISE 中，64 道的存档探针全部通过。全批共有 28 道出现得分区间不符，21 道出现排序对照失败。用例的预期分数由看不到评分 rubric 的测试作者预先给出，区间不符可由提交证明写错、猜错权重或评分缺陷引起。三四个存档用例通过时，额外边界测试仍可能发现漏判。

## 代表案例

**真实漏判。** Sci. Adv. 尾形对比题要求有符号的模型误差对比。我用仓库内相同的数值评分模板复跑，把 `d=5.02` 的对比从约 −0.05424 改为 +0.004，模型优劣顺序随之反转，`shape_contrast` 仍得 40/40，总分仍为 100。绝对容差 0.055 和相对容差 0.06 允许跨过零。这是会影响区分度的评分缺陷。该题三份原存档探针恰好全部通过。[提交规范](/mnt/mergerfs/yuzihan/MergedWorkSpace/50-PhysicsBench/PhysicsBench/data/261215_irt_validation/tasks/experimental_physics-doi-10-1126-sciadv-aee0634-04e5c9a6/problem/submission_spec.md:7) · [评分细则](/mnt/mergerfs/yuzihan/MergedWorkSpace/50-PhysicsBench/PhysicsBench/data/261215_irt_validation/tasks/experimental_physics-doi-10-1126-sciadv-aee0634-04e5c9a6/grading/rubric.json:20)

**存在会影响得分的题面歧义。** JFM 壁面统计题公开要求将「较外侧的近壁剖面」向内延伸，未指定 `matching_height` 必须用 DNS 在 `y⁺=3,4,5` 的局部拟合与 DNS 壁面值求交。两份独立读题优先用了 LDV 拟合线。按该读法构造的两份存档提交均得 35 分。预期分数与实测分数的差距还混有部分分问题，公开定义与参考实现的差异本身可以直接核查。[提交规范](/mnt/mergerfs/yuzihan/MergedWorkSpace/50-PhysicsBench/PhysicsBench/data/261215_irt_validation/tasks/experimental_physics-doi-10-1017-jfm-2026-11946-aab56fad/problem/submission_spec.md:8) · [参考实现](/mnt/mergerfs/yuzihan/MergedWorkSpace/50-PhysicsBench/PhysicsBench/data/261215_irt_validation/tasks/experimental_physics-doi-10-1017-jfm-2026-11946-aab56fad/solution/analyze.py:41) · [存档对照](/mnt/mergerfs/yuzihan/MergedWorkSpace/50-PhysicsBench/PhysicsBench/data/261215_irt_validation/validation/experimental_physics-doi-10-1017-jfm-2026-11946-aab56fad/run-qz4nq36z/grading_correctness/checks.json)

**部分分是评分设计问题。** JFM 矩形槽题的 `stricter-prominence` 漏了九个峰中的一个，其余八个峰的峰位和峰高均正确。复跑得到 `offsets` 0/35、`heights` 0/20，总分 45，符合当前数组整项规则。这解释了为什么探针区间全部通过仍有合理的评分修订意见。56 道实验与计算题使用同一份数值评分器。该模板要求数组长度相同且每个元素合格才给整项分，导致一些局部误差被放大成大额扣分。[评分回放](/mnt/mergerfs/yuzihan/MergedWorkSpace/50-PhysicsBench/PhysicsBench/data/261215_irt_validation/validation/experimental_physics-doi-10-1017-jfm-2026-12338-f6102613/run-b2b9t_r6/grading_correctness/scores/stricter-prominence.json) · [共享匹配逻辑](/mnt/mergerfs/yuzihan/MergedWorkSpace/50-PhysicsBench/PhysicsBench/src/physicsbench/constructor/numeric_grade.py:22)

**措辞修订与验证暂存缺料叠加。** EAST 放电组内相关题的争议主要是「检验」是否暗示还要做正式假设检验。提交规范已明确只交四键 JSON，存档正例也复跑得 100 分。评分审阅报告缺少 `problem/data/events.csv`，该文件实际存在于发布题包。在这批 56 道实验与计算题中，有 24 道可在审阅命令日志里同时确认 `FileNotFoundError` 和原题确有该公开文件。评分复审的暂存输入包括评分器、参考解、探针和得分，没有传入 `problem/`。再跑参考程序时出现的缺料属于验证链问题。[提交规范](/mnt/mergerfs/yuzihan/MergedWorkSpace/50-PhysicsBench/PhysicsBench/data/261215_irt_validation/tasks/experimental_physics-doi-10-1088-1741-4326-aecb83-9fa428ad/problem/submission_spec.md:3) · [验证判词](/mnt/mergerfs/yuzihan/MergedWorkSpace/50-PhysicsBench/PhysicsBench/data/261215_irt_validation/verdicts/experimental_physics-doi-10-1088-1741-4326-aecb83-9fa428ad.json) · [评分复审输入](/mnt/mergerfs/yuzihan/MergedWorkSpace/50-PhysicsBench/PhysicsBench/src/physicsbench/validator/base_validator.py:162)

**独立正例没写对。** JHEP 通道匹配题的三个维度均未记录风险。用同一个隔离 Lean 评分器复跑，验证器生成的 `complete` 仍是 55/100，`channel_jet` 为 0/45。发布包内的参考证明则获得 100/100。REVISE 判词要求改验证器的 `complete/channel_jet.lean` 并补做独立正例。参考解复跑确认当前评分器能给有效证明满分，独立正例覆盖仍待补齐。[判词](/mnt/mergerfs/yuzihan/MergedWorkSpace/50-PhysicsBench/PhysicsBench/data/261215_irt_validation/verdicts/theoretical_physics-doi-10-1007-jhep10-2026-258-c4818dca.json) · [存档评分对照](/mnt/mergerfs/yuzihan/MergedWorkSpace/50-PhysicsBench/PhysicsBench/data/261215_irt_validation/validation/theoretical_physics-doi-10-1007-jhep10-2026-258-c4818dca/run-1xjknbjw/grading_correctness/checks.json)

**测试作者猜错部分分。** ApJL 角动量窗口题的独立完整证明和仅交容量证明经本地正式评分器复跑分别得 100 和 35 分。rubric 规定容量题就是 35 分，测试作者的 40–60 分预期落空不构成评分错误。该题另有一条科学适用范围的说明待补。36 道理论 REVISE 中，有 29 道判词明确提到正式 Lean 复跑或审阅环境缺少工具链，这个计数按判词措辞归类，部分题还同时存在任务问题。[判词](/mnt/mergerfs/yuzihan/MergedWorkSpace/50-PhysicsBench/PhysicsBench/data/261215_irt_validation/verdicts/theoretical_physics-doi-10-3847-2041-8213-aea405-4c0140ab.json) · [评分权重](/mnt/mergerfs/yuzihan/MergedWorkSpace/50-PhysicsBench/PhysicsBench/data/261215_irt_validation/tasks/theoretical_physics-doi-10-3847-2041-8213-aea405-4c0140ab/grading/rubric.json:4)

## 判定口径

最终 prompt 把「有实质问题且可局部修好」与「关键验证尚无结论」都映射到 REVISE。DISCARD 的门槛则是核心科学问题或结论不受支持，且局部修订无法修复。实际运行中，任何一个维度出现风险的 91 道题全被判为 REVISE，另有一道仅因正例验证不充分也被判为 REVISE。相对于评估题包缺陷率，这个标签的覆盖范围偏宽。复跑证实了实际漏扣分和评分粒度问题，原题与参考实现之间也有会影响得分的定义差异。复审暂存缺料、测试作者错误和轻量澄清也明显推高了 REVISE 数量。逐题统计和代表案例可以确认这几类原因同时存在，尚不足以反推有多少题可直接发布。[最终判词规则](/mnt/mergerfs/yuzihan/MergedWorkSpace/50-PhysicsBench/PhysicsBench/src/physicsbench/validator/_prompts.py:206)
