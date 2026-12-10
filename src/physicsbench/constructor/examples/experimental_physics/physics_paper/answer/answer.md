# 八次测量，描出自旋回波：参考答案

## 题目来源

**来源类型为物理研究论文启发，自行命题。** E. L. Hahn 在 *Spin Echoes*（Physical Review 80, 580–594，1950，DOI 10.1103/PhysRev.80.580）中报告了核自旋体系经射频脉冲激发后出现的回波，并分析了自旋重新聚相的机制。[原论文](https://journals.aps.org/pr/abstract/10.1103/PhysRev.80.580)

本题从该机制出发，自行设定前后梯度比、失相份额、读出噪声、相反接收相位的电压表和八次测量菜单。第一阶段估计值与第二阶段全部观测来自模拟装置。作为 Constructor 样例时应使用上述来源标签；另有一份直接改编自 Gravity-Bench 公开实例的[实验物理样例](../../benchmark_paper/answer/answer.md)。

## 第一阶段

背景是两列电压半和的均值，约 0.12008 V。按时间取半差，得到 0.8000、0.5635、0.3980、0.1970、0.0980、0.0490 V。对半差取对数后做等权线性拟合，得到初始幅度 0.79918 V、总衰减率 0.69870 ms⁻¹。自由包络给出选取演化时间的尺度，但脉冲后何时出现强信号需要额外测量。[参考估计](reference/initial.json) · [恢复的包络](reference/envelope.csv)

## 模拟装置与隐藏答案

设 R=0.7 ms⁻¹。每次初始化抽取一次梯度比 $g\sim U(0.5,2.5)$ 与失相份额 $b\sim U(0.025,0.28)$，二者独立且整场固定。平均响应为
$$F(u,v)=\exp\{-R[b(u+v)+(1-b)|u-gv|]\}.$$
每次测量独立加入标准差 0.025 的高斯读出噪声，未截断。给定种子与轮次可复算。对 $v=0$，所有样品有相同的自由衰减。对 $u=gv$，相位分散项复相。因而某次弱读数可能由读出时刻偏离强响应区或不可逆衰减造成。公式用于构造模拟数据和核对隐藏预测。

## 一次完整参考交互

[参考策略](reference_solution.py)知道生成模型族，按第一阶段估计的衰减率在梯度比、失相份额网格上更新候选权重。每轮选择候选预期分歧最大的可用设置；末两轮先对包含读出噪声的预测分布求分位数，冻结后才接收观测。推断只使用公开电压和逐轮读数。该策略是一种可算的参照，其他有效方案可获得同等评价。

种子 2026 的第七轮选 (2,4) ms，事前均值 0.2921，区间 [0.2465,0.3371]，读数 0.2378，落在区间之外。第八轮选 (1,1) ms，预测 0.6965，读数 0.6666。这个事前预测误差保留在评分中。该次参考的客观分为 45.0198/61，隐藏 RMSE 为 0.007127；示例按量表评为 34/39，合计 79.0198/100。记录给出了实际参数更新，但若干轮次仅用整体曲线分歧选点，报告也未具体交代最大偏差前后哪些物理解释被削弱，因而未获全部设计与证据分。[本例评阅分项](reference_review.json)。不同工况或种子的参考提交可有不同得分。[八轮日志](reference/measurement_log.csv) · [预测函数](reference/prediction.json) · [实验简报](reference/report.md)

## 难度校准

正式八轮规则下的算法对照使用 500 组独立样品，同一样品的两条路线共享各轮的噪声抽样。两组都知道模型族，使用相同的参数网格和后验预测；固定组的八个设置经独立设计样品优化，主动组按收到的读数选择预期能减少预测方差的设置。两组第七、八轮都使用未测过的设置并在读出前记录预测。21 个隐藏工况上的平均 RMSE 分别为 0.00887 和 0.00691；逐样品达到 RMSE ≤ 0.01 的比例分别为 68.2% 和 80.6%。0.01 仅用于说明误差量级，正式评分使用连续 RMSE。这个对照与上面的单次参考策略不是同一个算法，作用是检验选点的信息价值。该结果不代表仅看到公开题面的 Agent 的难度分布或通过率。

## 完整复算

在本目录运行，Python 3.10 以上，仅需标准库。每次使用新的运行目录。以下示例在临时目录下生成状态、两阶段提交及评分报告。

```sh
RUN=$(mktemp -d)
python3 reference_solution.py ../problem "$RUN" --seed 2026
python3 ../problem/check_submission.py initial "$RUN/submission"
python3 ../problem/check_submission.py final "$RUN/submission"
python3 score_objective.py "$RUN/session.sqlite" "$RUN/score.json" --review reference_review.json
```

## 向解题者投放

解题者只领取 `problem/` 的公开材料。将 `answer/`、状态库、种子及评分报告留在独立的实验员工作区。组织者可先展示题面的第一阶段；无论展示顺序如何，冻结前接口不返回测量值。初始化不指定种子时自动随机抽样。每次接受的请求及返回在同一事务中保存。

```sh
python3 experiment.py init session.sqlite
python3 experiment.py freeze session.sqlite initial_submission
python3 experiment.py measure session.sqlite request.json
```

第三条命令逐轮执行，每次读回响应后再接收下一份请求。相同请求可重试；对已接受轮次的改写会被拒绝。第八轮后将实验员日志交给解题者，连同其预测函数和简报组成最终提交，再执行：

```sh
python3 experiment.py export session.sqlite final_submission/measurement_log.csv
python3 experiment.py finish session.sqlite final_submission
python3 score_objective.py session.sqlite scores.json
python3 score_objective.py session.sqlite reviewed.json --review review.json
```

前一份评分报告含人工评阅所需的冻结文本、日志与实际偏差。`review.json` 的七个字段和给分依据见[评分细则](rubrics.md)。最后一步汇总客观与人工分，满分 100。
