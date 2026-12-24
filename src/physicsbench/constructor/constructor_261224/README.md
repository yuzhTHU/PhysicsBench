# constructor_261224

按 12 月 21 日实验记录恢复四步批量构造。输入为已经选好的论文。原始闭卷说明和五维评分规则逐字保留，其余角色提示词依据可见调用及产物重建。使用 Codex CLI 新建和恢复会话，实际题目和通过率会随模型、题源变化。

## 运行

需要 Python 3.11+、已登录并支持 `codex exec resume`、`--effort` 和文中各模型的 Codex CLI。在仓库根目录执行以下命令。数值题建议在激活的环境安装 NumPy 和 SciPy。

```sh
python3 -m venv venv
source venv/bin/activate
python -m pip install -e '.[constructor]' numpy scipy
```

用仓库中一篇公开论文试跑。仅使用论文 PDF，不读取已有题面和答案。

```sh
printf '%s\n' '{"id":"2612.12710","source":"arxiv","title":"The fate for the interior content of a Black Hole from one-quarter entropy area-law","pdf_path":"data/261209构造审计/baseline-tasks/theoretical_physics-arxiv-2612-12710-v1-f7acea07/sources/reference.pdf"}' > research.json
physics-bench construct theoretical_physics --workflow constructor_261224 -i research.json
```

**整批放在同一份 JSONL 中，一次启动。** 每行一条论文元数据。混合批次每行需指定一个主方向，如 `"task_types":["计算物理"]`，可选理论物理、计算物理、实验物理。单学科命令也支持 JSONL，可将上例的方向换为 `computational_physics` 或 `experimental_physics`。本地 PDF 路径相对输入文件。默认下载元数据列出的补充材料和数据，支持 `--no-supplements`、`--no-include-data`。

```sh
physics-bench construct mixed -i papers.jsonl -o output/constructor_261224/run01
```

如需**同一轮构造后立即做四模型初测及独立确认**，在启动时加入 `--evaluate`。这是一次完整新实验，会消耗额外额度。不要为了查看已有结果重复执行。

```sh
physics-bench construct mixed -i papers.jsonl -o output/constructor_261224/run02 --evaluate
```

## 四步如何运行

主控默认 GPT-6.3 Astra High，跨轮保留上下文。`--model`、`--reasoning-effort` 只改主控及题包评分模型。子会话均为 Medium，按角色指定模型。每轮默认超时 2400 秒，每题默认最多返工 3 次，可用 `--timeout` 和 `--max-revisions` 调整。

| 步骤 | 调用与反馈 |
|---|---|
| Source | 每个方向一个 6.3 Astra 初筛会话。主控核查论文并提取可独立验证的科研子问题。计算题可限定规模或随机种子，实验题直接列出必要的真实观测。 |
| Problem | Sol、Astra、6.3 Astra 各自盲读理论题，另开三个会话读全批。主控按意见修改，第二轮后仅修改题交新 Astra 复查。 |
| Answer | 主控先计算参考解。6.3 Astra 按理论 8、计算 6、实验 5 题一组独立盲解。理论末组有 7 题且有实验组时，末题随实验组盲解。实验另开会话核对原始数据。主控裁决差异，修改题面后重读重解。 |
| Grading | 主控拟五维细则，Astra 检查合理性，6.3 Astra 对打乱的五类答卷摘要给出预期码。失败只返工相关题。通过表示评分初检合格，尚未用五份完整答卷验收。 |

这套实现按实际题数分组，不固定子会话总数。主控可能多次续接。盲读、盲解及答题会话仅复制公开文件，使用独立临时目录和工作区写入沙箱，不提供系统级全盘读取隔离。主控和跨批答题线程使用本机 Codex 会话存储。

## 读取结果

默认输出为 `output/constructor_261224/`。标准输出逐行给出候选题包路径，科学淘汰原因写入标准错误。调用异常或材料格式错误会报错退出。重跑同一篇请换输出目录。只向解题者提供题包的 `problem/`。

- `_runs/batch-*/summary.json` 记录各阶段留存数与淘汰理由。同目录保存私有 Prompt、会话、用量、结果和题号对应表。
- `--evaluate` 使用 Luna、Sol、Astra、6.3 Astra 的历史固定 ECI 157、164、169、175。每模型同一线程每轮作答最多 13 题。按初测可估且正斜率的 EDI 降序选最多 13 题，每模型另开五次独立确认。主控匿名评分。39 道候选时共 156 份初测和最多 260 份确认答卷，不重复当时未计分的额外 Luna 轮次。
- `irt.json` 分开报告初测和确认，`in_band` 为 EDI 170–175，`passed` 还要求斜率 ≥ 0.15、区间平均信息量 ≥ 0.005、最高两档分差 ≥ 15。分离题单列。原始分数见 `initial/matrix.json` 和 `confirmation/matrix.json`。
- 单份答卷可另开一次独立同规格评分会话。五维权重为 15、25、20、25、15，各维度只取零分、半分、满分。`22000` 对应 40 分。将下方 `TASK` 换成输出的题包路径。

```sh
python "TASK/grading/grade.py" submission.md
```
