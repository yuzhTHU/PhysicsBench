# 球形腔热力学模型解答

来源为 Stefano Viaggiu，arXiv:2612.12710v1。以下页码对应随任务附带的 17 页 PDF。

## 从能级到壁压

离散谱的 $1/R$ 标度取自第 3 节。式 (7) 本身是对腔内引力波模的近似，式 (18)、(20) 也具有这个标度。有限态是在固定粒子数下保留有限个总能级的特化。把第 4 节加在每个单激发频率上的 $\Phi(R)/N$ 累加到总能级，得到各态共有的平移 $w=\hbar\Phi$，以焦耳计。第 4 节的式 (24) 给出相应的总能量分解。 [原文第 6 页，式 (7)](../sources/reference.pdf#page=6) · [第 8 页，式 (18)](../sources/reference.pdf#page=8) · [第 9 页，式 (20)](../sources/reference.pdf#page=9) · [第 10–11 页，式 (21) 前后的模型与式 (24)](../sources/reference.pdf#page=10)

对有限正则系综，在 $T>0$、固定 $T,N$ 时，令 $Z=\sum_j e^{-\beta E_j}$、$F=-k_BT\ln Z$，且 $\beta=1/(k_BT)$。对有限和求导得 $\partial_R F=\sum_j p_j E'_j$。用 $P=-(\partial F/\partial V)_{T,N}$ 与 $V'=3V/R$ 就能计算压强。下列恒等式只用到权重的归一化，故对这种模型中的任意归一化平均均成立。 [原文第 7 页，式 (11) 后的自由能定义与式 (13)](../sources/reference.pdf#page=7)

$$
3PV=-R\langle E'_j\rangle
    =\left\langle \frac{a_j}{R}\right\rangle-Rw'
    =U-w-Rw'.
$$

故 $PV=\gamma U$ 当且仅当 $Rw'+w=(1-3\gamma)U$。在正半径，$V>0$，反向代入同一恒等式即可。原文式 (22) 以 $\Phi=w/\hbar$ 表示这个微分判据。式 (23) 对应独立的能量要求 $U_{\mathrm r}=U-w\ge 0$，在非负未平移谱与非负权重下由能级平均保证。特别地，取 $w=0$ 得 $PV=U/3$，这里直接来自模能量的标度。 [原文第 7 页，式 (14)](../sources/reference.pdf#page=7) · [第 10 页，式 (21)–(23)](../sources/reference.pdf#page=10)

## 第一律与活性质量条件

采用第 2 节的平直热力学体积、ADM 能量约束和含壁功的第一定律。面积律取第 12 页式 (29)、(31) 所示的基准 $k_B A/(4L_P^2)$。第 3–5 页行文中的面积律表达式漏排了 $1/4$。这个归一化与第 3 页给出的 Hawking 温标配合，得到 $T_H S'=\kappa=U'$。 [原文第 3 页，式 (2) 后的几何约束与 Hawking 温标](../sources/reference.pdf#page=3) · [第 4–5 页，式 (3)–(5)](../sources/reference.pdf#page=4) · [第 12 页，式 (29)、(31)](../sources/reference.pdf#page=12)

沿给定状态族，$T_i S'=\alpha\kappa$，所以第一定律等价于

$$
\alpha\kappa=\kappa+P\frac{3V}{R}
\quad\Longleftrightarrow\quad
3PV=(\alpha-1)U.
$$

由此 $\gamma=(\alpha-1)/3$，且 $P=(\alpha-1)c^4/(8\pi G R^2)$。因为 $U/V>0$，$P<0$ 当且仅当 $\alpha<1$，物理范围内即 $0\le\alpha<1$。$\alpha=1$ 为零压，$\alpha=2$ 给出辐射状态方程。平均活性组合 $\varepsilon+3P=\alpha U/V$ 以 $\mathrm{J/m^3}$ 计，除以 $c^2$ 得活性质量密度的单位 $\mathrm{kg/m^3}$。其零点恰是宏观端点 $\alpha=0$，此时 $P=-U/(3V)<0$ 且 $U=\kappa R>0$，平均能量密度与三倍压力恰好抵消。 [原文第 5 页，式 (5) 及紧随其后的活性质量讨论](../sources/reference.pdf#page=5) · [第 13 页，式 (33) 前的零温负压讨论](../sources/reference.pdf#page=13)

## 半径区间上的相容性

联立前两步得到 $(Rw)'=(2-\alpha)\kappa R$。在正半径的连通区间上，固定 $\alpha$ 时，求积分给出整个可微解族

$$
w(R)=\frac{(2-\alpha)\kappa}{2}R+\frac{q}{R}.
$$

Lean 的第三项在题设的两参数族 $w=bR+q/R$ 内核验。直接求导给出 $Rw'+w=2bR$，故相容性固定了 $b=(2-\alpha)\kappa/2$。保留反半径项计算剩余能量，得

$$
U_{\mathrm r}=\frac{\alpha\kappa}{2}R-\frac{q}{R}.
$$

对任一 $R>0$，乘以 $R$ 得 $U_{\mathrm r}\ge 0$ 当且仅当 $q\le\alpha\kappa R^2/2$。当 $\alpha\ge0$ 时，右端在 $[R_{\min},\infty)$ 上的最小值取在 $R_{\min}$，包括 $\alpha=0$ 时的常数情形。因此区间上的充要条件为

$$
b=\frac{(2-\alpha)\kappa}{2},\qquad q\le\frac{\alpha\kappa}{2}R_{\min}^2.
$$

$q=0$ 恢复原文的线性平移与 $U_{\mathrm r}=\alpha U/2$。保留 $q$ 是对原文所写特解的数学扩展，正的 $q$ 使整个区间上的 $\alpha$ 有严格正的下界。在 $\alpha=0$ 的端点能量条件要求 $q\le 0$，原文 $q=0$ 支路在该端点把全部内能分配给共同平移。 [原文第 10 页，式 (22)、(23) 和其后关于 $1/R$ 项的讨论](../sources/reference.pdf#page=10) · [第 11 页，式 (25)、(26)](../sources/reference.pdf#page=11) · [第 12 页，式 (32) 前关于 $U_{\mathrm r}$ 极限的讨论](../sources/reference.pdf#page=12)

这组充要条件的对象是有效热力学模型中的压强相容性与剩余能量非负性。有限能级平均是局部虚功的计算方式，面积律和无化学功路径是宏观约束。把它们实现为一族具体的正则态还需要独立指定其微观统计。本题的零温端点是对宏观代数关系的取值。
