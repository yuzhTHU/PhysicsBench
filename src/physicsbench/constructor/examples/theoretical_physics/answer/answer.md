# 评测端参考解 · 随机历史与量子输运

Gabriele de Mauro、Manas Kulkarni、Satya N. Majumdar，*Anomalous front propagation in many-body quantum transport with memory-dependent resetting*，arXiv:2611.32961v1，2026-11-24。题面所用材料为原文的操作协议、链哈密顿量和初态。作者的模拟曲线属于检验材料。[版本记录](https://arxiv.org/abs/2611.32961) · [正文与补充推导](https://arxiv.org/html/2611.32961v1)

**从一般系统开始。** 给定一条操作历史，态始终等于自由演化某一时长 q 的态。两次操作之间 q 以单位速率增加；在时刻 t 操作时，从本历史的 q(u)、0≤u≤t 中均匀取一个值。任意可观测量的总体期望因而是自由结果对同一个时钟分布的平均。对 F(s,t)=E exp(−sq)，有 ∂ₜF=−(r+s)F+(r/t)∫₀ᵗF(s,u)du，F(s,0)=1。正则解为 ₁F₁(s/(r+s),1,−(r+s)t)。无操作事件在 q=t 处贡献质量 exp(−rt)。这组关系对相互作用体系也成立。

**时钟与密度。** 固定 r>0，令 T=ln(rt)/r。长时 ln F 的主项为 −[s/(r+s)]ln(rt)。据此 E q=T+O(1)，Var q∼2T/r，标准化的 q 趋于正态。自由链的单粒子传播子模为 |Jₓ₋ₘ(2γq)|。对 m≤0 求平方和并取弹道极限，得到右行前沿 L=2γT 和缩放轮廓 arccos(x/L)/π，区间左、右外分别为 1、0。相对时钟涨落趋零，故宏观轮廓保留。

**局域前沿与极值。** 时钟导致的位置涨落约为 2γ√(2T/r)，超过固定 q 下的 (γq)¹ᐟ³。置 y=(x−L)/(γ√(T/r))。在条件自由密度的右端平方根轮廓上卷积高斯时钟，得到密度渐近为 (rT)⁻¹ᐟ⁴ F(y)，其中 F(y)=(2π³ᐟ²)⁻¹∫从 y/2 到 ∞ exp(−u²/4)√(2u−y)du。最远粒子在固定 q 下还有 Airy 边缘的 Tracy–Widom 涨落；在总体中，(Xmax−L)/(2γ√(2T/r)) 趋向标准正态。极值的概率密度与局域粒子数密度是两个不同的可观测量。

**净输运。** 固定 q 时，右半链平均占据约 2γq/π，条件方差只按 ln q 增长。全期望与全方差分别给出 E N∼L/π、Var N∼4γL/(π²r)。先对每条历史算量子方差再平均会遗漏首项。

以上六项涵盖主文的一般动力学、时钟和四个输运观测。有限时间和渐近公式按原推导判分。随包程序用新的随机历史对有限时拉普拉斯变换做三组独立数值核对，输出标准误，不能替代理论推导。运行 `python3 answer/reference_solution.py problem 输出目录`，依赖 SciPy。[数值检查](reference/evidence.csv) · [逐项判据](rubrics.md)
