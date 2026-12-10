# 双端口波导结的互易检验与端接响应

考虑一个线性、时不变的双端口波导结。固定实角频率 $\omega>0$（$\mathrm{rad\,s^{-1}}$），以 $e^{-i\omega t}$ 为时间约定，用峰值相量表示稳态场。结和波导的侧壁是理想电导体，结内无外加电流或磁流，电磁能只可经参考面 $S_a,S_b$ 进出。工作频率处于两个端口的单传播模频带内，避开使电流驱动解或阻抗失去有限唯一性的频点。采用理想单模模型，在参考面只保留该模式对下述通量的贡献。

在端口 $k\in\{a,b\}$，用同一组实切向模函数 $\mathbf e_k,\mathbf h_k$ 表示任一激励的场，$\mathbf E_t=V_k\mathbf e_k$、$\mathbf H_t=I_k\mathbf h_k$。以 $\hat{\mathbf n}_k$ 为结的外法向，取电流正方向为流入波导结，并选取归一化

$$
\int_{S_k}(\mathbf e_k\times\mathbf h_k)\cdot\hat{\mathbf n}_k\,dS=-1.
$$

电压 $V_k$、电流 $I_k$ 和阻抗 $Z_{k\ell}$ 分别以 $\mathrm V$、$\mathrm A$ 和 $\Omega$ 为单位。设两组电流相量为 $p=(p_a,p_b)^T$ 和 $q=(q_a,q_b)^T$。任意 $u\in\mathbb C^2$ 均可作为电流驱动，同一个有限复阻抗矩阵给出 $V(u)=Zu$，其中

$$
V_a(u)=Z_{aa}u_a+Z_{ab}u_b,\qquad V_b(u)=Z_{ba}u_a+Z_{bb}u_b.
$$

## 场论条件与端口量

材料具有局域本构关系 $\mathbf D=\epsilon\mathbf E+\tau\mathbf H$、$\mathbf B=\mu\mathbf H+\nu\mathbf E$。频域旋度方程为 $\nabla\times\mathbf E=i\omega\mathbf B$、$\nabla\times\mathbf H=-i\omega\mathbf D$，线性导电响应可并入 $\epsilon$。记 $T$ 为转置，$\dagger$ 为共轭转置，横线为复共轭。可以使用以下两个场论原理。

- 若 $\epsilon=\epsilon^T$、$\mu=\mu^T$、$\nu=-\tau^T$，洛伦兹互易性给出 $\int_{\partial\mathcal V}(\mathbf E_p\times\mathbf H_q-\mathbf E_q\times\mathbf H_p)\cdot\hat{\mathbf n}\,dS=0$，其中 $\mathcal V$ 是两参考面和导体壁围成的结内区域。这个条件允许材料有耗。
- 若 $\epsilon=\epsilon^\dagger$、$\mu=\mu^\dagger$、$\nu=\tau^\dagger$，实坡印廷定理给出 $\tfrac12\operatorname{Re}\int_{\partial\mathcal V}(\mathbf E_u\times\overline{\mathbf H_u})\cdot\hat{\mathbf n}\,dS=0$。这一条件对应结内无损，可独立于洛伦兹材料条件使用。

理想电导体壁上的切向电场为零。代入端口模函数后，第一种外向通量的负值为反应差 $\mathcal B(p,q)=V(p)^Tq-V(q)^Tp$。第二种外向通量的负值为净平均输入功率

$$
P(u)=\frac12\operatorname{Re}\bigl[V_a(u)\overline{u_a}+V_b(u)\overline{u_b}\bigr],
$$

以 $\mathrm W$ 为单位。因模函数为实，功率表达式中的共轭只作用于相量。令 $\Delta(p,q)=p_a q_b-p_b q_a$，两组激励独立指 $\Delta(p,q)\ne0$，即在 $\mathbb C$ 上线性无关。

## 推导目标

1. **互易检验。** 从 $V=Zu$ 展开并分解 $\mathcal B(p,q)$。给出反应差为零的充要条件，说明一组独立激励对如何判定互阻抗的交换对称性，以及相关激励对何时丧失这种判别能力。证明互阻抗交换对称性与任意激励对的反应差为零等价。
2. **无损判据。** 对一般复数 $Z$，求出 $P(u)$ 对所有电流相量恒为零时，矩阵元素的实部和虚部必须满足的充要条件。用 $Z^\dagger$ 理解这些条件。此处允许 $Z$ 的两个互阻抗不同。
3. **电阻端接。** 设独立激励对的反应差为零，而且该波导结无损。在 $b$ 端接入正电阻 $R_L$，以欧姆计，保持 $a$ 端电流 $I_a\ne0$。两个端口的电流仍以流入结为正，因此端接方程为 $V_b=-R_L I_b$。求唯一的 $I_b$ 和输入阻抗 $Z_{\mathrm{in}}=V_a/I_a$。用 $R_L$ 和阻抗元素的虚部写出 $\operatorname{Re}Z_{\mathrm{in}}$，求其严格为正的充要条件，并证明 $a$ 端的平均输入功率等于电阻耗散 $R_L|I_b|^2/2$。

Lean 接口以 `ℂ` 表示相量，以 `ℝ` 表示功率、负载电阻及相量的实部和虚部。`portReaction`、`portCurrentDet` 和 `portMeanPower` 分别表示 $\mathcal B$、$\Delta$ 和 $P$。`portPowerAt v i` 表示单端口平均功率 $\tfrac12(\operatorname{Re}v\operatorname{Re}i+\operatorname{Im}v\operatorname{Im}i)$，`Complex.normSq` 对应 $|\cdot|^2$。三个证明从这些端口定义出发，等式均取理想单模模型内的精确意义。
