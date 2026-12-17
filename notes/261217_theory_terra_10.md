# GPT-6.1-Terra 理论物理构造试跑

北京时间 09:29–09:49 完成 10 篇。用固定随机种子从尚未尝试的理论候选中抽样，按论文首页核对是否有独立的理论物理贡献，开跑前固定名单。全程使用 TokRouter `gpt-6.1-terra`，推理强度为 `low`，沿用原构造器和证据门槛。三个构造槽位在原有任务收尾后全部切给这轮试跑。常规派发仍暂停。

6 篇生成题包，4 篇构造失败，本轮成题率为 60%。每篇构造用时中位数为 5 分 42 秒。各论文均只走 Terra 路线，构造日志无 429。六个题包均通过目录及公开文件引用检查，题包内论文 PDF 的 SHA-256 与本地原件一致。本轮统计截止于构造，题包单独保存。

| 论文 | 结果 | 终态原因 |
| --- | --- | --- |
| The Mysterious Inspiral of WASP-12 b | 失败 | 理论公开计划在 `tables` 中提交了 `data/local/observations.csv`，触发测量表契约检查。 |
| Evaluating criteria for bubbling in coupled chaotic oscillators | 失败 | Rössler 方程的印刷形式与论文报告的动力学结果不一致。正文只给振子参数失配幅度，没有各分量相对符号或各图所用配置。论文的数据可用性声明也确认数据和软件未公开。 |
| Endpoint obstructions to upper bounds on Wilsonian thresholds from finite positive effective field theory moments | 成题 | |
| Inertial gravity currents released from a lock in frames under horizontal oscillations | 成题 | |
| Entropic chronology protection from local generalized entropy dynamics | 成题 | |
| Theory of magneto-electrokinetics in unidirectional electrolyte flow | 成题 | |
| Intrinsic pressure anisotropy in spherical Proca stars | 成题 | |
| Active Jurin’s law | 成题 | |
| Enhanced ionic diffusion by intrinsic liquid–gas slippage | 失败 | 理论公开计划在 `tables` 中提交了 `d| Complex Zeros of the Wave Function | 失败 | 主文定理 8 的根间距写法存在歧义，判据涉及的系数在正文允许为复数。试跑包内缺少补充证明，构造阶段无法独立确定修正。 |
ata/observations.csv`，触发同一测量表契约检查。 |

两篇测量表失败属于作者输出和理论公开契约的格式冲突。另两篇失败于论文原文冲突或复现输入不足。该结果描述这 10 篇预筛选后的论文。

固定名单、逐篇日志、题包和结构化汇总位于 `data/261217_constructor_batch/theory_terra_10/`。
