# 中心尖峰气体在无力输运下的全动量谱

考虑三维无界空间中的稀薄非相对论 Maxwell–Boltzmann 气体。质量、初始粒子数、尺度半径和温度分别为 \(m,N_0,R_0,T_0>0\)，温度以能量为单位。初始局部平均速度是 \(u_0\mathbf x/R_0\)，其中 \(u_0\) 是带符号的径向流速尺度。初始相空间密度为

\[
f_0(\mathbf x,\mathbf p)=
\frac{N_0}{(2\pi R_0^2)^{3/2}}\frac{R_0^2}{|\mathbf x|^2}
e^{-|\mathbf x|^2/(2R_0^2)}
\frac{e^{-|\mathbf p-mu_0\mathbf x/R_0|^2/(2mT_0)}}{(2\pi mT_0)^{3/2}}.
\]

在原点可任取密度值。尖峰在三维体积元下可积。采用无外力且净碰撞项为零的输运模型，其特征解为

\[
f(t,\mathbf r,\mathbf p)=f_0(\mathbf r-t\mathbf p/m,\mathbf p).
\]

求全空间积分的谱密度 \(\mathcal P=dN/d^3\mathbf p=\int_{\mathbb R^3} f(t,\mathbf r,\mathbf p)\,d^3\mathbf r\)。模型对所有 \(t\ge 0\)、所有 \(\mathbf p\in\mathbb R^3\) 和所有实数 \(u_0\) 使用同一非相对论方程。物理应用要求典型速度处于非相对论尺度。数学积分保留高斯尾部。

## 连续模型的无量纲表示

固定 \(\mathbf p\) 后，以 \(\mathbf x=\mathbf r-t\mathbf p/m\) 为积分变量。这一全空间平移的雅可比行列式为一，因此谱与时间无关。令

\[
a=\frac{mu_0^2}{T_0},\qquad z=\frac{|\mathbf p|^2}{2mT_0},\qquad
\rho=\frac{|\mathbf x|}{R_0},\qquad \chi=\frac{|\mathbf p|u_0}{T_0}.
\]

取 \(\mathbf p\) 的方向为极轴，\(\eta\) 为位置方向与极轴的夹角余弦。零动量时可任取极轴。径向体积元抵消 \(|\mathbf x|^{-2}\)，方位角积分给出 \(2\pi\)，而 \(\chi^2=2az\)。在 \(\eta\) 和 \(-\eta\) 之间取对称平均，得到

\[
\mathcal P=\frac{N_0}{(2\pi mT_0)^{3/2}}e^{-z}S(a,z),\qquad
S(a,z)=\sqrt{\frac{2}{\pi}}\int_0^\infty e^{-(1+a)\rho^2/2}
\left(\int_0^1\cosh(\chi\rho\eta)\,d\eta\right)d\rho.
\]

Lean 使用这个积分的精确矩展开。对 \(w>0\)，令 \(M_n(w)=\sqrt{2/\pi}\int_0^\infty \rho^{2n}e^{-w\rho^2/2}\,d\rho\)。高斯积分及分部积分分别给出 \(M_0(w)=1/\sqrt w\) 和 \(wM_{n+1}(w)=(2n+1)M_n(w)\)。展开双曲余弦后，非负项允许逐项积分，角向偶矩为 \(\int_0^1\eta^{2n}\,d\eta=1/(2n+1)\)。得到

\[
C_n(a)=\frac{M_n(1+a)(2a)^n}{(2n)!\,(2n+1)},\qquad
S(a,z)=\sum_{n=0}^{\infty} C_n(a)z^n.
\]

这里 \(M_n\)、\(C_n\)、\(S\) 分别对应 `cuspGaussianMoment`、`cuspSpectrumCoeff` 和 `cuspSpectrum`。全部物理控制都映射到 \(a,z\ge 0\)，且每对非负 \((a,z)\) 都可实现。带符号的 \(u_0\) 由角平均消去，动量方向由旋转对称性消去。

## 需要证明的结果

1. `spectrum` 要求从初始分布的矩递推求出两个只依赖 \(a\) 的函数 \(A(a)>0\) 和 \(0\le b(a)<1\)。全谱的无量纲部分具有 \(A(a)H(b(a)z)\) 的形式，其中标准函数 \(H(q)=\int_0^1 e^{q y^2}\,dy=\sum_{n=0}^\infty q^n/[n!(2n+1)]\) 在 Lean 中是 `cuspErfiAverage`。证明对任意阶矩的系数匹配，以及对任意实数 \(z\) 的 `HasSum` 等式。物理谱对应其中的 \(z\ge 0\)。
2. `thermal` 要求确定全谱何时能写成静止的各向同性 Maxwell 谱，允许任意正温度及任意正振幅。除去共同因子 \(e^{-z}\) 后，求唯一的三元组 \((a,B,s)\)，使 \(a\ge 0, B>0,s<1\)，并对所有 \(z\ge 0\) 有 \(S(a,z)=Be^{sz}\)。其中 \(B\) 给出谱的归一化，乘回 \(e^{-z}\) 后的温度为 \(T_0/(1-s)\)。`cuspExp` 是实指数的阶乘级数。
