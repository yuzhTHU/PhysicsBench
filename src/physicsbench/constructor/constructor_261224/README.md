# constructor_261224

按[四步构造方案](../../../../notes/261223PhysicsBench题目构造Pipeline与实验结果分析.md)实现，支持理论、计算、实验三类题。每一步都由构造者生成材料、评估者独立核验。三个盲读会话和一次盲解只收到公开文件。评分先匿名试评五类答卷，修订后先重评原样例，再用新样例复验。

## 跑一篇论文

在仓库根目录使用 Python 3.11+ 和已登录的 Codex CLI。把论文放在根目录并命名为 `paper.pdf`，或者直接用 `collect` 生成的元数据替换 `research.json`。

```sh
python3 -m venv venv
source venv/bin/activate
python -m pip install -e '.[constructor]'
printf '%s\n' '{"id":"demo-01","source":"local","title":"示例论文","pdf_path":"paper.pdf"}' > research.json
physics-bench construct theoretical_physics --workflow constructor_261224 -i research.json
```

计算题和实验题分别改用 `computational_physics`、`experimental_physics`。元数据可带 `data_urls`、`supplementary_urls`。默认下载这些附件，可用 `--no-include-data`、`--no-supplements` 关闭。

默认使用 `gpt-6.3-astra`、`medium`，可用 `--model`、`--reasoning-effort` 覆盖。无返工的一题调用 19 次独立 Codex 会话，使用登录账号的额度。`--timeout` 为单次会话秒数，默认 2400。每篇最多退回 3 次，可用 `--max-revisions 0` 关闭返工。退回后重验受影响步骤。

## 查看与评分

通过后标准输出打印题包绝对路径，默认位于 `output/constructor_261224/`。拒绝理由写入标准错误，工具错误返回非零状态。批量输入支持 JSONL。重跑同一篇用 `-o` 指定新目录。

仅把 `problem/` 交给解题者。将答卷保存为 `submission.md`，把下方的 `TASK` 换成题包路径。

```sh
python "TASK/grading/grade.py" submission.md
```

五维分值依次为建模与假设 15、关键判断 25、定量推导或计算 20、独立验证 25、预测与适用范围 15。评分返回逐项理由和总分。审核轨迹见 `construct/workflow.json` 和 `construct/validation/`。

构造与评分使用独立临时目录和 Codex 工作区沙箱，关闭网页搜索和记忆读取。只向盲测目录复制公开题面，未做系统级全盘读取隔离。计算和实验题的复算由 Agent 执行和核验。构造命令不会自动发起四模型测评或拟合 EDI。
