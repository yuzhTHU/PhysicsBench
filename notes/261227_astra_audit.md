# 两款 Astra 共同满分题的论文级复核

按同源论文配对，目的抽样。自动题查 Y 批 single、Medium，手工题查 High 同轮双评满分，P、G 首轮，Q 第二轮（首轮 GPT-6 Astra 95）。未用本次事后规则追扣原分。判断依据是答卷呈现的推导与公开输入差集，无法验证训练记忆。下面的“未覆盖”包含题面未要求或没有提供数据的内容。论文页指本地提取稿 PAGE。只对 Q 手工两份新做独立数值验算。

## LP 890-9 · [原文](../data/261226_v2/review_text/YE08) 摘要、表 1、§2–3 及讨论

论文从 20 次凌星中提取时刻，发现两颗行星均有异常。解析 TTV 模型下，三行星解释优于两行星，偏好中间约 4.4 日，但存在多解。另查直接凌星与覆盖率。4.4 日不应设为硬答案，文中另一路拟合在附近也出现不物理的解。

* 自动 E08 已给外行星计时、84.6 日基准、主谐波搜索窗、中间行星以及共振假设。两卷独立拟合出约 99 日，推出四支候选周期；6.3 还做全窗模拟。只有外行星数据，不能检验第三天体能否同时解释两组计时，也未自主提出该假设。
* 手工 P 给两组已提取时刻。6 做出 4.378 和 6.295 日候选，保守倾向两行星加抖动。6.3 倾向增加行星，给出 5.1514 日联合解，另有 4.37532 日分支。均识别异常及简并，未一致复现论文的模型偏好和首选周期。要区分同假设复算与放开噪声模型的科学质疑。均未从曝光提取时刻或验证非探测约束。

## Fluxonium · [原文](../data/261226_v2/review_text/YC16) §IV–VI、图 4–6

* 自动 C16 已给等间距包、居中、重复及整数搜索。两卷均算得 15×16、72.076 ns、加速 12.625 倍、降幅 1% 失效。论文允许虚拟 Z，展示 13×15、约 68 ns 的例子。固定 X 的最短门属于变体。
* 手工 Q 给磁通单通道和时钟格，保留时序发明。6 和 6.3 都自行组合镜像脉冲组和修正格，复现成组相干驱动可行性。两份各 304 发。按答卷固定物理时刻，独立差分离散、逐脉冲矩阵传播，[三档收敛结果](../data/261226_manual/audit_q2.txt)及[代码](../data/261226_manual/audit_q2.py)，列依次为模型、能级数、空间步长、幅度倍率、ns、误差。两种题都排除了磁通与电荷移相联合控制，未检验 8.5–13.5 ns 的另一主结果，也没有做论文的器件参数和偏置鲁棒性扫描。

## 重场与暴胀 · [原文](../data/261226_v2/review_text/YT26) 表 1、图 1、式 29、图 4 与 §7–8

* 自动 T26 给出母空间、槽势、消去条件和稳定性公式。两卷得出中心尚稳定、随后联络项主导致负、加宽失稳变浅。6.3 还明确分解母空间和外曲率贡献。属于在指定模型上重得局部机制。
* 手工 G 给三场、光滑势、无转弯和失稳目标。6 自构弯曲约束，曲率触发、联络与曲率共同加深失稳；6.3 构造旋转重方向，负曲率可独立触发并有有限质量收敛。得到同类存在性结果，不能据此认定重现了特定槽中心附近的联络机制。
* 两题都未重现论文由熵转移带来的标量谱倾斜和跑动改变、张量响应较小的对照。严格无转弯路径缺少线性熵到曲率转移。熵功率增长不能替代曲率功率证据。

## 原始答卷索引

[自动题及参考解](../data/261226_v2/Y/tasks.jsonl) · [自动题评分](../data/261226_v2/supplement/Y/scores.csv) · [手工评分](../data/261226_manual/scores.csv)

* E08 
  * [gpt-6-astra](../data/261226_v2/supplement/Y/eval/single/g011/gpt-6-astra/solve/final.txt)
  * [gpt-6.3-astra](../data/261226_v2/supplement/Y/eval/single/g011/gpt-6.3-astra/solve/final.txt)

* P [题面](../data/261226_manual/public/P.md)
  * [gpt-6-astra](../data/261226_manual/answers/P/gpt-6-astra/1/final.txt)
  * [gpt-6.3-astra](../data/261226_manual/answers/P/gpt-6.3-astra/1/final.txt)

* C16 
  * [gpt-6-astra](../data/261226_v2/supplement/Y/eval/single/g002/gpt-6-astra/solve/final.txt)
  * [gpt-6.3-astra](../data/261226_v2/supplement/Y/eval/single/g002/gpt-6.3-astra/solve/final.txt)

* Q [题面](../data/261226_manual/public/Q.md)
  * [gpt-6-astra](../data/261226_manual/answers/Q/gpt-6-astra/2/final.txt)
  * [gpt-6.3-astra](../data/261226_manual/answers/Q/gpt-6.3-astra/2/final.txt)

* T26 
  * [gpt-6-astra](../data/261226_v2/supplement/Y/eval/single/g021/gpt-6-astra/solve/final.txt)
  * [gpt-6.3-astra](../data/261226_v2/supplement/Y/eval/single/g021/gpt-6.3-astra/solve/final.txt)

* G [题面](../data/261226_manual/public/G.md)
  * [gpt-6-astra](../data/261226_manual/answers/G/gpt-6-astra/1/final.txt)
  * [gpt-6.3-astra](../data/261226_manual/answers/G/gpt-6.3-astra/1/final.txt)
