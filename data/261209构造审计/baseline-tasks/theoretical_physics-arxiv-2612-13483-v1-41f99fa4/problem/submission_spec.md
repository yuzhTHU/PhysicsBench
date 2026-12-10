# 提交格式

把三个 UTF-8 编码的 Lean 文件放入同一个提交目录。文件名与各自证明的命题同名。

| 文件 | 对应命题 |
| --- | --- |
| `reciprocity.lean` | `reciprocity` |
| `losslessness.lean` | `losslessness` |
| `loading.lean` | `loading` |

每个文件只包含一个 Lean 证明项，通常以 `by` 开头。导入和顶层声明由判题器提供。可直接使用本文末尾附加的公开 Lean 接口及其导入库。

每个证明独立经 Lean 内核检查并独立计分。接受任意通过检查且公理依赖限于 `propext`、`Quot.sound` 和 `Classical.choice` 的证明。

各命题以存在量给出需要求解的函数、系数或阈值。请在证明项中给出这些量，并证明其对所有允许的输入满足题设关系。函数的参数顺序以对应的接口调用为准。

## Lean 形式化接口

```lean
import PhysLean.Units.Dimension
import Mathlib.Data.Complex.Basic
import Mathlib.Tactic.FieldSimp
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.Ring

/-- 端口 a 和 b 的相量数值，采用指定量纲下的 SI 单位。 -/
structure TwoPortValues (_dimension : Dimension) where
  a : ℂ
  b : ℂ

abbrev TwoPortCurrents := TwoPortValues (Dimension.C𝓭 / Dimension.T𝓭)

abbrev TwoPortVoltages :=
  TwoPortValues (Dimension.M𝓭 * Dimension.L𝓭 ^ (2 : ℕ) /
    (Dimension.T𝓭 ^ (2 : ℕ) * Dimension.C𝓭))

/-- 第一指标为电压端口，第二指标为电流端口，元素以欧姆计。 -/
structure TwoPortImpedance where
  aa : ℂ
  ab : ℂ
  ba : ℂ
  bb : ℂ

noncomputable def portVoltage (z : TwoPortImpedance) (p : TwoPortCurrents) : TwoPortVoltages :=
  ⟨z.aa * p.a + z.ab * p.b, z.ba * p.a + z.bb * p.b⟩

noncomputable def portCurrentDet (p q : TwoPortCurrents) : ℂ :=
  p.a * q.b - p.b * q.a

/-- 双端口单模模型中，无共轭洛伦兹外向通量的负值。 -/
noncomputable def portReaction (z : TwoPortImpedance) (p q : TwoPortCurrents) : ℂ :=
  (portVoltage z p).a * q.a + (portVoltage z p).b * q.b -
    ((portVoltage z q).a * p.a + (portVoltage z q).b * p.b)

/-- 由峰值电压、电流相量计算的平均输入功率，以瓦特计。 -/
noncomputable def portPowerAt (v i : ℂ) : ℝ :=
  (v.re * i.re + v.im * i.im) / 2

noncomputable def portMeanPower (z : TwoPortImpedance) (p : TwoPortCurrents) : ℝ :=
  portPowerAt (portVoltage z p).a p.a + portPowerAt (portVoltage z p).b p.b

noncomputable def portInputImpedance (z : TwoPortImpedance) (p : TwoPortCurrents) : ℂ :=
  (portVoltage z p).a / p.a

def portLoadCondition (z : TwoPortImpedance) (r : ℝ) (p : TwoPortCurrents) : Prop :=
  (portVoltage z p).b = -(r : ℂ) * p.b

def reciprocity : Prop :=
  ∃ coefficient : ℂ → ℂ → ℂ,
    ∀ z : TwoPortImpedance,
      (∀ p q : TwoPortCurrents,
        portReaction z p q = coefficient z.ab z.ba * portCurrentDet p q ∧
          (portReaction z p q = 0 ↔ z.ba = z.ab ∨ portCurrentDet p q = 0)) ∧
      ((∀ p q : TwoPortCurrents, portReaction z p q = 0) ↔ z.ba = z.ab)

def losslessness : Prop :=
  ∃ (diagonal : ℝ) (realPair imagPair : ℝ → ℝ),
    ∀ z : TwoPortImpedance,
      (∀ p : TwoPortCurrents, portMeanPower z p = 0) ↔
        z.aa.re = diagonal ∧ z.bb.re = diagonal ∧ z.ab.re = realPair z.ba.re ∧ z.ab.im = imagPair z.ba.im

def loading : Prop :=
  ∃ (currentLaw : ℂ → ℂ → ℝ → ℂ → ℂ) (inputLaw : TwoPortImpedance → ℝ → ℂ)
    (resistanceLaw : ℝ → ℝ → ℝ → ℝ),
    ∀ (z : TwoPortImpedance) (p q : TwoPortCurrents) (r : ℝ) (ia : ℂ),
      portCurrentDet p q ≠ 0 → portReaction z p q = 0 →
      (∀ u : TwoPortCurrents, portMeanPower z u = 0) → 0 < r → ia ≠ 0 →
      ∃ ib : ℂ,
        ib = currentLaw z.ba z.bb r ia ∧
        portLoadCondition z r ⟨ia, ib⟩ ∧
        (∀ j : ℂ, portLoadCondition z r ⟨ia, j⟩ → j = ib) ∧
        portInputImpedance z ⟨ia, ib⟩ = inputLaw z r ∧
        (portInputImpedance z ⟨ia, ib⟩).re = resistanceLaw r z.ab.im z.bb.im ∧
        portPowerAt (portVoltage z ⟨ia, ib⟩).a ia = r * Complex.normSq ib / 2 ∧
        (0 < (portInputImpedance z ⟨ia, ib⟩).re ↔ z.ab ≠ 0)
```
