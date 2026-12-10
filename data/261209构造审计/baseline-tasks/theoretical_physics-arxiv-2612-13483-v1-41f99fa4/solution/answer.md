# 双端口波导结的互易检验与端接响应

依据 Arthur D. Yaghjian 的 *General Electromagnetic Reciprocity Theorems in the Frequency and Time Domains*（arXiv:2612.13483v1）。以下页码对应 PDF 页码，亦为文中的印刷页码。[论文 PDF](../sources/reference.pdf)

## 场方程到端口关系

取论文第 8–9 页第 IV-A 节的双端口情形（图 1），在同一实频率 $\omega>0$（$\mathrm{rad}\,\mathrm{s}^{-1}$）采用 $e^{-i\omega t}$ 峰值相量。结内无外加电流或磁流，除 $S_a,S_b$ 外的边界为理想电导体。每个截面取一个实模函数对，并用流入结的电流方向归一化截面积分为 $-1$。假设工作频率处的电流驱动边值问题有有限、唯一的解。场方程的线性和两端口电流的可独立控制随即给出 $V=ZI$。单模截面和解的唯一性共同限定端口约化的适用范围。[PDF 第 2 页式 (2)–(6)、第 8 页第 IV-A.1 节与式 (46)、第 9 页式 (47)–(49) 与脚注 10](../sources/reference.pdf#page=8)

在本题的零外加电流情形，$\nabla\times\mathbf E=i\omega\mathbf B$、$\nabla\times\mathbf H=-i\omega\mathbf D$。直接用 $\nabla\cdot(\mathbf E\times\mathbf H)=\mathbf H\cdot\nabla\times\mathbf E-\mathbf E\cdot\nabla\times\mathbf H$ 得

$$
\nabla\cdot(\mathbf E_p\times\mathbf H_q-\mathbf E_q\times\mathbf H_p)
=i\omega(\mathbf H_q\cdot\mathbf B_p+\mathbf E_p\cdot\mathbf D_q
-\mathbf H_p\cdot\mathbf B_q-\mathbf E_q\cdot\mathbf D_p).
$$

$\epsilon=\epsilon^T$ 和 $\mu=\mu^T$ 分别令电项和磁项成对抵消。混合项可写成 $\mathbf H_q^T(\nu+\tau^T)\mathbf E_p-\mathbf H_p^T(\nu+\tau^T)\mathbf E_q$，也由本构条件消失。积分后，导体壁项为零，各端口的外向积分为 $-V_k(p)q_k+V_k(q)p_k$。因此互易材料给出 $\mathcal B(p,q)=0$，其物理来源是两个解的无共轭洛伦兹通量。[PDF 第 2 页式 (7)、第 3 页式 (8)、第 8 页式 (46)、第 9 页式 (47)–(48)](../sources/reference.pdf#page=2)

对于无损条件，可单独从同一激励的坡印廷通量出发。由旋度方程，

$$
\nabla\cdot(\mathbf E\times\overline{\mathbf H})
=i\omega(\overline{\mathbf H}\cdot\mathbf B-\mathbf E\cdot\overline{\mathbf D}).
$$

若本构分块矩阵 $\begin{pmatrix}\epsilon&\tau\\\nu&\mu\end{pmatrix}$ 为厄米矩阵，则 $\overline{\mathbf E}\cdot\mathbf D+\overline{\mathbf H}\cdot\mathbf B$ 为实数。括号内的量等于该实数减去 $2\operatorname{Re}(\overline{\mathbf E}\cdot\mathbf D)$，故散度的实部为零。对结内区域积分，再用同样的模归一化，得 $P(u)=0$ 对每个 $u$ 成立。取实部并乘 $1/2$ 对应峰值相量的时间平均。[PDF 第 5 页式 (20)、(22) 和脚注 8、第 9 页式 (53)](../sources/reference.pdf#page=5)

## 两组激励识别互易性

将 $V=ZI$ 代入 $\mathcal B=V(p)^Tq-V(q)^Tp$。自阻抗项含 $p_kq_k-q_kp_k$，所以全部消掉。剩下的两项为

$$
\begin{aligned}
\mathcal B(p,q)
&=Z_{ab}(p_bq_a-q_bp_a)+Z_{ba}(p_aq_b-q_ap_b)\\
&=(Z_{ba}-Z_{ab})(p_aq_b-p_bq_a)
=(Z_{ba}-Z_{ab})\Delta(p,q).
\end{aligned}
$$

这里 $\Delta$ 的单位为 $\mathrm A^2$，故阻抗差乘 $\Delta$ 具有 $\mathrm V\,\mathrm A$ 的量纲。复数域无零因子，故 $\mathcal B=0$ 当且仅当 $Z_{ba}=Z_{ab}$ 或 $\Delta=0$。独立激励对满足 $\Delta\ne0$，配对测试为零即可推出两个互阻抗的复数值相等。相关激励对对任意 $Z$ 都给出零反应差，两次测量的电流方向须在复数域中独立才有判别力。若反应差对所有电流对为零，取 $p=(1,0)^T$、$q=(0,1)^T$，以安培计，立即得到 $Z_{ba}=Z_{ab}$；反过来由因式分解得所有配对的反应差均为零。这给出 $Z=Z^T$ 的端口充要判据。[PDF 第 9 页式 (48)–(52)](../sources/reference.pdf#page=9)

## 净平均功率与反厄米阻抗

记 $r_{k\ell}=\operatorname{Re}Z_{k\ell}$、$y_{k\ell}=\operatorname{Im}Z_{k\ell}$、$s=\overline{u_a}u_b$。从 $2P=\operatorname{Re}(u^\dagger Z u)$ 展开得

$$
2P(u)=r_{aa}|u_a|^2+r_{bb}|u_b|^2
 +(r_{ab}+r_{ba})\operatorname{Re}s+(y_{ba}-y_{ab})\operatorname{Im}s.
$$

在功率恒为零的假设下，取 $(1,0)^T$、$(0,1)^T$（安培）分别得到 $r_{aa}=r_{bb}=0$。再取 $(1,1)^T$ 测得实部之和为零，取 $(1,i)^T$ 测得虚部之差为零。反过来，这四个条件令功率表达式中的各系数为零，因而足以保证所有输入相量的净平均功率为零。矩阵形式为

$$
Z=-Z^\dagger
\quad\Longleftrightarrow\quad
r_{aa}=r_{bb}=0,\qquad r_{ab}=-r_{ba},\qquad y_{ab}=y_{ba}.
$$

论文采用 $Z=R-iX$，上式的 $y_{k\ell}$ 对应 $-X_{k\ell}$。独立激励给出的 $Z=Z^T$ 与上述条件联立，得到整个 $Z$ 纯虚且对称。仅有零净功率时，两个互阻抗的反对称实部可以非零。[PDF 第 9 页式 (54)–(56)](../sources/reference.pdf#page=9)

## 电阻端接的唯一响应

对已通过互易检验且无损的结，令 $x=y_{ab}=y_{ba}$，$y=y_{bb}$。由 $I_b$ 以流入波导结为正，端口与负载的电流相反，故 $Z_{ba}I_a+Z_{bb}I_b=-R_L I_b$。$R_L+Z_{bb}$ 的实部为 $R_L>0$，可以唯一解出 $I_b$。同时 $I_a\ne0$ 保证输入阻抗有定义。

$$
I_b=-\frac{Z_{ba}I_a}{R_L+Z_{bb}},\qquad
Z_{\rm in}=Z_{aa}-\frac{Z_{ab}Z_{ba}}{R_L+Z_{bb}}
          =Z_{aa}+\frac{x^2}{R_L+i y}.
$$

于是

$$
\operatorname{Re}Z_{\rm in}=\frac{R_L x^2}{R_L^2+y^2}.
$$

分母严格为正。输入电阻为正当且仅当 $x\ne0$，也就是 $Z_{ab}\ne0$。分式量纲为 $\Omega^3/\Omega^2=\Omega$。$b$ 端输入波导结的功率为 $P_b=-R_L|I_b|^2/2$，所以由 $P_a+P_b=0$ 得

$$
P_a=\frac{|I_a|^2}{2}\operatorname{Re}Z_{\rm in}
   =\frac{R_L|I_b|^2}{2}.
$$

因此在有耦合时，$a$ 端测到的正电阻反映了外接电阻吸收的平均功率。端接公式是将论文第 9 页式 (49) 和 (56) 与本题的负载边界条件联立所得的预测。[PDF 第 9 页式 (49)、(56)](../sources/reference.pdf#page=9)

## 推导范围

Lean 证明把 $ZI$、反应差和平均功率表示为复数与实数的有限代数。实部和虚部的计算是精确的。`reciprocity` 和 `losslessness` 给出的充要条件属于端口矩阵层次，材料本构条件用于从连续场方程推出相应的端口假设。参考面只取单模贡献是物理约化。实际波导可在高阶倏逝模已充分衰减、频率远离截止和阻抗奇点的情形使用此模型。应用无损判据还要求其他可传播端口和辐射通道封闭，以便两个端口的净输入功率涵盖全部边界通量。[PDF 第 8 页第 IV-A 节、第 9 页式 (53)–(56) 与脚注 10](../sources/reference.pdf#page=8)
