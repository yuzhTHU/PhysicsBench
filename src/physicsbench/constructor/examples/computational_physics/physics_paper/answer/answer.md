# 槽道流瞬态放大：题源、参考关系与验收设计

**物理研究论文原问题改编。** *Beyond optimal disturbances: a statistical framework for transient growth* 比较平面泊肃叶流中随机扰动的平均动能增益与最优增益。本题选图 4 中 $Re=1000$、$(\alpha,\beta)=(0,2)$ 的工况，保留式 (4.21)–(4.22) 对初始协方差的设置。两种相关长度对应原文的 $\lambda^{-1}=1,5$。短时刻曲线、峰值与相关长度变化来自同一研究问题。PhysicsBench 增加独立函数题、统一输出网格、收敛记录和隐藏参数复算。[原论文及图 4](https://www.cambridge.org/core/journals/journal-of-fluid-mechanics/article/beyond-optimal-disturbances-a-statistical-framework-for-transient-growth/D4C8ADCA45E1012800152DB2DF841EDC)

## 第一阶段

令 $F^\dagger F=W$。参考关系为

$$G_\mathrm{mean}=\frac{\mathrm{tr}(WP C_0P^\dagger)}{\mathrm{tr}(W C_0)},\qquad
G_\mathrm{opt}=\sigma_\mathrm{max}^2(FPF^{-1}).$$

参考脚本的 `gain(P, W, C0)` 使用题面接口，依次返回平均增益、最优增益。公开算例返回 $(4/3,2)$。隐藏用例覆盖非对角 $W$、复传播矩阵及秩一协方差。验收时改变状态基底并同步变换所有输入，输出应相同；把 $C_0$ 乘正数也不应改变平均增益。这样可识别欧氏范数、遗漏共轭及把每个样本的增益等权平均等错误。

## 第二阶段的两套初态

原文式 (4.22) 在节点上规定速度协方差。自由高斯样本的壁面方差为正，预先把端点置零、丢掉边界方向或对投影后的系综重新归一化，都会改变分母。本包采用论文所引 Chebyshev 方法的独立重建。用原文的 $U,Re,\alpha,\beta$ 组装方程，离散边界行按 Schmid–Henningson 方法引入快速阻尼。初始能量计入完整高斯系综，初始扰动在边界的非相容部分由离散生成矩阵衰减。这个衰减是数值边界处理，连续迁移工况没有它。[论文 §2、§4.2 和图 4–5](https://doi.org/10.1017/jfm.2024.100) · [边界铅笔及六个数值特征值的文献说明，附录 C.2](https://www.academia.edu/86734011/2_2_Perturbations_About_a_Base_Flow_7_2_3_The_Base_Flow_Plane_Poiseuille_Flow_7)

### 图 4 的验收结果

期刊正式版第 13 页，图 4(a)、(b)，下表取图例为 $\alpha=0,\beta=2$ 的蓝色曲线。用期刊 PDF 的矢量路径而非人工抄点：线段按坐标读出，三次 Bézier 段在参数方向细分后插值，在 $t=0,1,\ldots,200$ 逐点比较。判据是逐曲线 RMSE 除以各自的图读峰值小于 1%；另列逐点最大误差。出版图的有限精度限制了对小数位的解释。

| 图 4 曲线 | 图读峰值（约） | 矩阵传播峰值 | 传播峰时 | 归一化 RMSE | 最大绝对差（增益） |
|---|---:|---:|---:|---:|---:|
| 最优增益，两图共用 | 196.44 | 196.3514 | 76.611 | 0.0358% | 0.1157 |
| 平均增益，$\lambda=1$ | 96.63 | 96.6253 | 75.887 | 0.0142% | 0.0522 |
| 平均增益，$\lambda=0.2$ | 11.51 | 11.5121 | 65.927 | 0.1659% | 0.0949 |

另将两个面板的五组波数全部重算，逐一对照 20 条绘图路径（两面板重复印出的最优增益也分别核对）。全图最大归一化 RMSE 为 0.2978%，出现在图 4(b) 的 $(0.5,2)$ 平均曲线。此项只用于出题方验收，被测 Agent 仅需完成题面指定的 $(0,2)$。[全图对照](reference/figure4_full.png) · [全部波数的重算数表](reference/figure4_all_computed.csv)

还对第 14 页图 5 做了额外检验。直接使用同一套 $A,W,C_0$，在 $0\le t\le1$ 上每隔 0.002 比一次，两个相关长度的最大绝对差分别小于 0.00063、0.00059。该短时检验对初态能量和边界阻尼尤其敏感。图 4 和图 5 均只用于外部核验；生成器不从图读点估计矩阵或回归曲线。不同重建阶数并不唯一，包内 32 阶是本题固定的计算输入，未声称与作者未发布的内部矩阵逐项相同。[图 4 对照图](reference/figure4_comparison.png) · [图读数表](reference/figure4_digitized.csv) · [完整误差记录](reference/verification.json)

### 矩阵的构造口径

使用 33 个 Lobatto 点 $y_j=\cos(\pi j/32)$ 和 Chebyshev 多项式 $T_0,\ldots,T_{32}$。系数状态为 $(v,i\eta)$，实矩阵也可作用于复初态。先构造广义系统 $M\dot q=Bq$。对 $v$，内部为 $L\dot v=L^2v/Re$；用两端的值和导数替换四行。对 $i\eta$，内部为 $\partial_t(i\eta)=L(i\eta)/Re+\beta U'v$，用两端值替换两行。每个边界泛函 $b$ 的离散行均为 $b\dot q=-200bq$。打包 $A=M^{-1}B$；$W$ 由 34 点 Gauss–Legendre 积分计算动能二次型。高斯协方差先在含端点的节点上构造并按迹归一化，再变换到系数基底；速度块以外为零。以 $F^\dagger F=W$ 变到动能坐标，单步矩阵指数传播与直接计算 $\exp(80 A)$ 的等价能量坐标解互核。图 4 止于 $t=200$，后续时刻的参考值来自这一固定模型。

迁移工况使用 PhysicsBench 新加的壁面因子 $w(y)=(1-y^2)^2$，$v$ 的协方差为 $w(y)w(y')\exp[-(y-y')^2/\lambda^2]$。两端的 $v,Dv$ 均严格为零。下表中的**平均峰值仅属迁移工况**。

| 每个场的多项式模态数 | 最优峰值 | 平均峰值，$\lambda=1$ | 平均峰值，$\lambda=0.2$ |
|---:|---:|---:|---:|
| 10 | 196.04110 | 138.24119 | 23.10640 |
| 16 | 196.04110 | 138.24018 | 12.97548 |
| 32 | 196.04110 | 138.24018 | 11.05120 |
| 48 | 196.04110 | 138.24018 | 11.04934 |

48 模态的三个峰时依次为 76.6760、83.9141、83.5971。复算采用 Legendre–Galerkin 法，$v$ 基取 $wP_j$，$\eta$ 基取 $(1-y^2)P_j$，$P_j$ 为正交归一 Legendre 多项式。将 $z$ 的协方差投影到多项式系数，再构造动能加权的传播矩阵。分块传播与直接矩阵指数在 $t=80$ 的相对矩阵差低于 $10^{-12}$。独立的中心差分离散把区间等分为 32、64、128 段，在 $t=83.597064$ 得到短相关长度平均增益 11.66733、11.20182、11.08723，向同一谱解收敛。

## 评分与投放条件

A 的两种增益分别程序测试。B 单列原图复现、迁移计算和计算决策。每条曲线在 301 个时刻计算 RMSE 后除以本曲线的参考峰值，目标不超过 1%；另核对峰值、峰时及未公开相关长度，逐工况报告。检查 $G(0)=1$、平均增益不超过最优增益、改变协方差不改变最优增益。决策证据核对两项：是否量化比较两种相关长度的精度变化，是否据此采取与误差相称的下一步。选对高精度方法并验证可获同等评价。报告篇幅与方法名称均不计分。

### 离线复算

公开材料为[矩阵包](../problem/channel_matrices.npz)。评分使用[原工况参考数表](reference/paper_curves.csv)和[迁移工况参考数表](reference/wall_compatible_curves.csv)，两份均含 301 个时刻。本版[留出工况参考表](reference/heldout.csv)已用 48 和 64 模态交叉核对。迁移工况的其他相关长度可用参考实现的 `tapered_model(order, lengths)` 生成，同一长度用更高阶数复核后启用。函数与长程分别冻结、评分。第一阶段只发第一阶段内容，第二阶段才发原文及矩阵。

在本目录用 Python 3、NumPy、SciPy 运行 `python3 reproduce.py /tmp/channel-replay`，它将重新构造矩阵、读回公开格式的数据并与图 4、5 逐点比对，超出阈值即报错。用 `python3 compare_figure.py reference /tmp/channel-overlay.png --full /tmp/channel-full.png` 可重画对照图（需要 Matplotlib）。图读数表也可离线重建：下载[出版商高清 PDF](https://www.cambridge.org/core/services/aop-cambridge-core/content/view/D4C8ADCA45E1012800152DB2DF841EDC/S0022112024001009a_hi.pdf/beyond-optimal-disturbances-a-statistical-framework-for-transient-growth.pdf)，安装 pdfplumber，执行 `python3 extract_figure.py 论文.pdf /tmp/channel-digitized`。提取器校验 PDF 的 SHA-256 与图形坐标轴，防止混用预印本或其他排版版本。

函数阶段按参考值分别核对两项，接受 $10^{-8}$ 绝对误差加 $10^{-6}$ 相对误差。长程按数表、峰值与峰时、留出工况、决策证据分别报告；复核数值决策时从提交程序重跑其所报告的精度设置。
