# PhysicsBench

从近期物理研究成果构造独立再发现任务，按题包运行不同 Harness 与基模，导出可离线浏览的中文看板。

从仓库根目录执行下面的命令。采集、校验、数值评分和页面生成使用 Python 3.11+ 标准库。首次可用 `python3 -m venv venv` 建立环境。当前仓库的 [看板快照](../data/pipeline/dashboard.html) 可直接用浏览器打开。

## Step 1 · Research Intake

在仓库根目录运行 `venv/bin/python -m pip install -e .`，然后激活环境使用以下命令。

```sh
source venv/bin/activate
physics-bench collect arxiv -N 90 -o output/
physics-bench collect left-to-solve -N 30 --limit 5
physics-bench collect unsolved-science -N 30 --limit 5
physics-bench collect codex --prompt '找出最近两个月关于壁湍流的新实验结果' --limit 3
physics-bench collect github --prompt '近一个月的凝聚态物理结果' --limit 3
physics-bench collect local notes/ -o output/
```

每个来源自行筛选。三个固定在线来源的 `-N` 默认取截至今天（UTC）的 90 个自然日，含首尾。用 `--as-of YYYY-MM-DD` 指定截止日，或用 `--limit` 限制条数。Python 调用方可以从 `physicsbench.collector` 导入相应类，调用 `collect()` 得到 `list[ResearchMetadata]`，或用 `iter_collect()` 边采集边处理。

所有来源共用类方法 `BaseCollector.tag(record)`。它通过 `OPENROUTER_API_KEY` 调用轻量文本模型 `qwen/qwen3-30b-a3b-instruct-2507`，读取标题、摘要和关键词，返回带标签的 `ResearchMetadata` 副本。`collect()`、`iter_collect()` 和 CLI 都会自动执行这一步。

| JSON 字段 | 可选标签 |
| --- | --- |
| `task_types` | 理论物理、计算物理、实验物理可多选。没有合适的具体标签时单选“其他”。 |
| `physics_domains` | D1 凝聚态与量子材料、D2 AMO 与量子信息、D3 粒子与核物理、D4 天体与宇宙学、D5 等离子体与聚变、D6 统计与非平衡物理、D7 流体与湍流、D8 光学与超快物理、D9 软物质与生物物理可多选。其它物理领域单选 `Others`。 |

| 来源 | 筛选与材料 |
| --- | --- |
| arXiv | 按首次提交日期和物理分类取候选，再由轻量模型根据每篇的标题、完整摘要、分类和期刊引用判断能否指出本文取得的原创物理结果。保留版本化摘要页、PDF 链接，以及源端提供的期刊引用和 DOI。[arXiv API](https://info.arxiv.org/help/api/user-manual.html) |
| Left to Solve | 读取维护者确认清单和题目目录，匹配物理主题，按完整证明首次入库日期取数。关联 PR 只提供归约或修订时，取维护者公开确认日作为 `solved_on`，最早发表日期留空。[GitHub 仓库](https://github.com/lefttosolve2/open-math-agents) |
| Unsolved Science | 检查日期窗口内变动的物理题提交，核对完整解答、证明或登记验证器材料、维护者分诊及新颖性记录。[GitHub 提交目录](https://github.com/Okidoki9903/unsolved-science/tree/main/submissions/solutions) |
| Codex | 通过一次 `codex exec` 按给定主题检索和核对一手来源。需本机已登录的 Codex CLI。 |
| GitHub | 通过 Codex 在 GitHub 上查找原创物理结果，以包含具体结论的提交、PR、release、issue 或 discussion 为依据，按结果首次公开的日期优先收录近期发现。可省略 `--prompt` 跨领域调研，也可指定方向、仓库或时间范围。 |
| 本地目录 | 递归处理文本、PDF、常见 Office/OpenDocument 文档及图片。通过 `OPENROUTER_API_KEY` 调用 `qwen/qwen3-vl-30b-a3b-instruct`，可用 `--model` 替换。模型会收到文档节选或图片。PDF 文本和扫描页读取分别使用 Poppler 的 `pdftotext` 和 `pdftoppm`。 |

GitHub 调研器可以用 `from physicsbench.collector import GithubCollector` 导入。它输出的记录使用 `source="github"`。

arXiv 通过项目的 `OpenRouterAPI` 调用 `qwen/qwen3.6-flash`，可用 `physics-bench collect arxiv --screen-model MODEL` 更换。模型逐篇指出贡献的归属和类型。只有两项分别为“本文取得”和“具体物理结果”才收录，例如新推导的界、仿真得到的物理关系、实测的上限或零结果。只汇总前人结果的综述、只报告运行速度的软件论文应被过滤。含原创测量的巡天、含新推导的综述都可以入选。每批最多处理 8 篇。模型回复缺项或格式错误时重试一次，再次失败则报告错误。收录后才打任务类型和领域标签，`--limit` 统计收录数。[筛选效果与逐篇记录](../notes/261210arXiv原创物理成果筛选.md)

使用 GitHub 的匿名 API 配额不足时，可以设置 `GITHUB_TOKEN`。`ResearchMetadata` 记录标题、摘要、作者、关键词、来源提供的发表或解答日期、研究类型、D1–D9 领域以及材料链接。arXiv 的 `published_on` 表示首次 arXiv 投稿日期，`journal_reference` 和 `doi` 可用于核对更早的期刊发表时间。日期缺少依据时保留空值。

指定 `-o DIR` 会为每项成果写一个 UTF-8 JSON，遇到已打标签的同版本记录会直接跳过。更高的 arXiv 版本会重新打标签并替换旧版。再次遇到旧格式记录时，会为已保存的那一版补上多选标签。省略 `-o` 时逐条刷新标准输出，每行一个 JSON，诊断信息写入标准错误。全文优先使用在线 PDF 链接；本地或仅有临时下载地址的 PDF 按内容哈希缓存到当前目录的 `data/papers/`。仅有证明或网页的成果保留原始来源。补充材料和数据集只记录链接。

## Step 2 · Task Construction

`construct` 使用一个出题 Agent 将一条 `ResearchMetadata` 写成候选题包 `TaskPath`。从仓库根目录激活 `venv/`，使用已登录的 Codex CLI。默认制题模型为 `gpt-6.2-sol`，思考强度为 `max`。每次制题的默认时限为 40 分钟，可用 `--timeout 秒数` 调整。

```sh
physics-bench construct theoretical_physics -i output/research-example.json
physics-bench collect arxiv -N 7 --limit 1 | physics-bench construct theoretical_physics
physics-bench construct computational_physics -i research.json -o /tmp/tasks --model gpt-6.2-sol --reasoning-effort high
physics-bench construct experimental_physics -i measurements.json --supplements --no-print-path
```

`-i` 接受单条 JSON（支持缩进）和 JSON Lines。省略 `-i` 或传 `-i -` 时逐条读取标准输入。文件中相对的 PDF 路径以元信息文件所在目录为基准。默认输出父目录为 `./benchmark/tasks/`，每完成一题就向标准输出写一行绝对路径。设置 `--no-print-path` 可以关闭路径输出。重跑同一篇同版本同类型的题会报告目录已存在。

如果出题 Agent 判断论文没有可归属于该文的原创结果，或者只能通过抽样、缩小系统或改换研究方法来出题，`construct()` 返回 `{"ok": false, "msg": "具体理由"}`。CLI 将此对象作为一行 JSON 写到 stderr 后，继续处理下一条输入。`--no-print-path` 也会保留理由。下载正文失败、模型调用失败或缺少必需题包文件会报告到标准错误并以非零状态退出。

出题时需要保留一个独立核心发现的适用范围和证据。公开材料合计上限为 100 MB，预期复现时间上限为一天。Agent 写好题面、参考解和评分器后，构造器检查必需文件、目录和评分表格式，返回候选题包路径。按设计，核对论文、盲解、正反用例和 `ACCEPT / REVISE / DISCARD` 判决属于后续的 Step 3 Task Validation。[设计稿第 2–3 页](../notes/20261210物理发现基准集讨论.pdf)

| 题包目录 | 内容 |
| --- | --- |
| `sources/` | 原始 `metadata.json` 和完整论文 `reference.pdf`。本地 PDF 会复制，在线 PDF 会下载。可用 `--supplements` 收集补充 PDF，用 `--include-data` 在总量严格小于 100 MB 的范围内收集直接链接的数据。有附件链接时，`attachments.json` 逐项记录是否取得及原因。 |
| `problem/` | 交给解题者的 `statement.md`、`submission_spec.md` 和题目需要的公开输入。 |
| `solution/` | `answer.md` 给出推导、依据的页码或公式，以及参考提交 `reference/`。数值题附上可运行的分析或仿真程序。 |
| `grading/` | 独立运行的 `grade.py`、百分制 `rubric.json` 和该题的固定评分材料。 |

理论题的公开提交规范给出物理量类型、适用条件、待证命题和工具链版本。每个得分点提交一个 `<id>.lean` 证明项。单独调用题包中的评分器时，它在隔离进程中将证明项转换成证书，再启动独立的 Lean 进程对固定命题检查证书和依赖公理。

实验题包含真实测量数据和 `solution/analyze.py`，仿真题包含模型、初边值条件和 `solution/simulate.py`。出题 Agent 用这些材料生成参考结果。独立运行数值评分器时，标量和数组使用题目规定的绝对和相对容差，类别标签作精确比较。

运行理论题需要 Linux 的 `bwrap`、Poppler 的 `pdftotext` 和已编译的 PhysLean 库。可以用 `--lean-project DIR` 或 `PHYSICS_BENCH_LEAN_PROJECT` 选择其他 Lake 工程，默认取当前 Python 环境的 `physlib/`。本次理论任务使用上游 `v4.24.0`（模块前缀为 `PhysLean`）。在装好对应 Lean/Lake 的新机器上可这样准备环境。[Physlib 源码](https://github.com/leanprover-community/physlib/tree/v4.24.0)

```sh
git clone --depth 1 --branch v4.24.0 https://github.com/leanprover-community/physlib venv/physlib
(cd venv/physlib && lake exe cache get && lake build)
venv/bin/python "$TASK/grading/grade.py" "$TASK/solution/reference" --lean-project venv/physlib
```

其中 `TASK` 为 `construct` 输出的目录。评分器将总分、满分和逐项得分以 JSON 写到标准输出。数值题使用同一调用方式，省略 `--lean-project`。

## Step 3 · Task Validation

使用已登录的 Codex CLI 验证题包。命令为每题并行收集来源忠实性、评分正确性和题面清晰度证据，再由独立的 Codex 会话综合判断。

```sh
physics-bench validate -i "$TASK"
physics-bench collect arxiv | physics-bench construct theoretical_physics | physics-bench validate
```

省略 `-i` 时，逐行读取 stdin 中的题包路径，每题完成即向 stdout 写一行 JSON。指定 `-o` 时，stdin 批处理写入 JSON Lines，`-i TASK` 写入单个 JSON 对象。结果包含 `decision`、`reason` 和 `run_dir`。`decision` 为 `ACCEPT`（通过）、`REVISE`（修改后复审）或 `DISCARD`（抛弃）。`reason` 引用验证证据，要求修改时指出需要处理的文件或评分项。

```python
from physicsbench.core import TaskPath
from physicsbench.validator import BaseValidator

validator = BaseValidator()
result = validator.validate(TaskPath("benchmark/tasks/example"))
print(result["decision"], result["reason"], result["run_dir"])
```

每次运行的 `run_dir` 默认为 `benchmark/validation/<题包名>/run-*/`，包含最终的 `decision.json` 和各验证项的 `evidence_dir`。来源忠实性目录保存论文与题包的两份提取文档和逐项核对报告。评分正确性目录保存测试提交、预期分数和排序、实际评分及对照结果。`checks.json` 中的 `passed: null` 表示该项缺少可用的实际得分。

题面清晰度目录保存三份独立解读 `reading_1.md` 到 `reading_3.md`。阅读会话只接收 `problem/`，任务是记录对题意的理解。复核会话对照题面、参考答案与三份解读，标记有实质影响的歧义、被漏读的要求和只在答案中体现的要求。可以用 `validator.evaluate_problem_clarity(task)` 单独运行这一项。各验证项均输出附有文件和行号的 `findings.json`。需要全部证据时可调用 `validator.collect_validation_evidence(task)`。

## Step 4 · Run and Grade

在 Linux 上用 Bubblewrap 运行 Codex。求解空间包含题面的副本和所需运行时，外部网络由命名空间隔离。应用、浏览器和网页搜索工具关闭，推理请求经过宿主中继，中继拒绝远程工具和远程文件输入。

```sh
physics-bench run codex -i "$TASK" --provider chatgpt
physics-bench collect arxiv | physics-bench construct theoretical_physics | physics-bench run codex | physics-bench grade
physics-bench grade -i "$TASK" "$RUN"
```

ChatGPT 使用本机文件型 Codex 登录，OpenRouter 使用 `OPENROUTER_API_KEY`。凭证由宿主中继持有。`run codex` 支持 `--model`、`--reasoning-effort`、`--timeout` 和 `--max-calls`。理论题可用 `--lean-project` 指定已编译的 PhysLean 工程。OpenRouter 应使用固定模型及允许关闭网页插件的账户配置。

`run codex` 逐行读取 stdin 中的题包路径，每完成一题就向 stdout 写一行归档路径。默认把提交、最终答复、日志和 `run.json` 归档到 `benchmark/runs/<题包名>-<YYYYMMDDHHMMSS>/`，时间戳采用 UTC。`-o DIR` 为首题指定新目录，后续题包使用 `DIR-2`、`DIR-3` 等同级目录。`run.json` 记录原题包路径。

`grade` 逐行读取 stdin 中的运行目录，通过各自的 `run.json` 找到题包。每完成一次评分就向 stdout 写一行 JSON 数组，数组中的每项包含 `id`、`score` 和 `comment`。存在可用的评分脚本结果时，逐项核对得分。`-i TASK RUN` 和 `-i RUN` 用于单次评分。指定 `-o` 时，stdin 批处理写入 JSON Lines，显式指定 `-i` 的单次评分写入一个 JSON 数组。

## 既有题库的独立制题入口

```sh
venv/bin/python src/bench.py author arxiv:2612.04277 wall-pressure-new \
    --harness cc --model qwen/qwen3.6-flash \
    --evidence /path/to/paper.pdf --evidence /path/to/mean-profiles.csv
```

将路径换成实际材料，任务名使用新的短标识。省略 `--evidence` 时，程序分别获取 arXiv 原文、Left to Solve 已合并的 Lean 证明、Unsolved Science 提交及可用的证明，或读取已导入的文档。原文未提供复算所需数据时，可以追加本地补充材料。PDF 文本提取需 `pdftotext`。模型在独立工作区阅读科学材料和 [出题指导](physicsbench/guides/author.md)，生成公开题面、输入、参考解和评分项。发布到 `benchmark/tasks/` 前宿主程序检查题包结构、客观分比重和标准提交。机器生成题标记为 `generated`，可试跑，独立核对科学结果后可将 task.json 的 stage 改成 `pilot` 进入公开试制看板。`reviewed` 表示已另行完成领域复核。模型调用中的材料会发给所选推理服务，私有材料可接入本地服务。

仓库附有随机游走开放题的已核验摘录，可复现实测的低成本制题过程。已有相应 SQLite 归档记录时可运行以下命令。

```sh
venv/bin/python src/bench.py author lefttosolve:oeis-a092765:861a54ce4cf7 walk-draft \
    --harness chat --model qwen/qwen3-30b-a3b-instruct-2507 \
    --evidence benchmark/tasks/random-walk-congruence/editorial/1-physicsbench-walk-editorial.md
```

对于短文本、已核验的证明摘录或小型 CSV，可用 `author --harness chat --model MODEL`。模型按同一份 Markdown 指导一次返回结构化草稿，脚本写入文件并执行校验；字段或评分格式错误时，最多追加一次带错误信息的修正请求。大文件、多工具计算可使用文件型 Harness。

也可以只生成出题工作区，将 Markdown 交给专家或指定 Agent。

```sh
venv/bin/python src/bench.py draft arxiv:2612.04277 my-fluid-task
venv/bin/python src/bench.py validate wall-pressure-d7 --render
```

`problem/` 内只放题面和解题所需文件。`answer/answer.md` 是完整模范回答，`answer/rubric.json` 定义逐项标准，`answer/reference.json` 含客观标准输出，`--render` 生成可读的 `answer/rubrics.md`。客观检查支持容差数值、定长逐元素向量和精确选项。客观总分必须大于 50，主观总分大于 0 且小于 50，两者合计 100。

## 测评与评分

Linux 求解环境需要可创建用户及网络命名空间的 `bwrap`、`/usr/bin/python3` 和所选 Harness。当前适配已实测原生 Codex CLI 0.171.0、原生 Claude Code 2.1.335 和 npm 版 DSH 0.2.2-rc.5（Node 24）。DSH 可通过下列方式安装到项目环境，适配器也支持 PATH 上的 npm 版。

```sh
npm install --prefix venv/harnesses/dsh node@24 @deepseek-ai/dsh@0.2.2-rc.5
venv/bin/python src/bench.py run wall-pressure-d7 --harness codex --model qwen/qwen3.6-flash
venv/bin/python src/bench.py run delayed-modes-d6 --harness cc --model qwen/qwen3.6-flash
venv/bin/python src/bench.py run delayed-modes-d6 --harness dsh --model deepseek/deepseek-v4-flash \
    --judge-model qwen/qwen3.6-flash --dashboard
```

默认读取环境变量 `OPENROUTER_API_KEY`，也可显式设置 `--api-base` 与 `--key-env`。本地无钥服务可用 `--api-base http://127.0.0.1:8000/v1 --key-env ''`。选择端点时，Codex 需要 Responses API，CC 需要 Messages API，DSH 使用 Chat Completions API。初筛和裁判需要支持 JSON 对象输出的 Chat Completions 端点。模型必须存在于该端点并支持所需协议及工具调用。CLI 的订阅登录和宿主 API 密钥均不挂载到求解空间。

`--repeat 3` 独立运行三次，`--timeout`、`--max-calls` 分别限定每次墙钟时间和推理请求数。求解进程可在临时工作区用系统 Python、读写数据、运行程序。仓库、宿主 home、外部网络路由与答案目录均不可见。唯一的推理通道在宿主侧固定端点和模型，密钥仅在宿主侧使用。默认环境未安装 NumPy，也没有 GPU。时间和调用预算均记入运行记录。

每次运行在 `benchmark/runs/<任务>/<run_id>/` 保存题包内容指纹、评分时所用的冻结参照、工作区、标准输出、错误日志、运行状态和得分。到时终止整组进程，已落盘的有效提交按截止时内容评分。未生成有效提交、超时无提交或服务故障单列。默认自动算出客观分，待主观项补齐再显示总分。

```sh
venv/bin/python src/bench.py grade delayed-modes-d6 RUN_ID --judge-model qwen/qwen3.6-flash
venv/bin/python src/bench.py grade delayed-modes-d6 RUN_ID --review /path/to/review.json --reviewer '评阅人'
venv/bin/python src/bench.py dashboard
```

把 RUN_ID 换为运行输出中的目录名。人工评语文件为数组，每项含 id、points、reason、category，分类见 [裁判指导](physicsbench/guides/judge.md)。客观分只由脚本计算。每次独立主观裁决保存在 `reviews/`，`grade.json` 展示最近一次完整结果。正式横向比较须统一题目与版本、运行预算、重复次数和裁判。

## 看板与验证

`dashboard` 按当前数据库和已归档测评生成 `data/pipeline/dashboard.html`。页面集成 CSS、JavaScript 与公开数据，支持离线打开、检索、筛选和逐次查看。只导出公开题源与试制题的题面、来源、评分占比、运行摘要和汇总得分。私有文档、隐藏答案、模型对话和原始提交留在本地。重新采集、出题或评完分后重新生成页面即可更新快照。运行 `dashboard --editorial` 可生成独立的本地评阅页 `data/pipeline/review.html`，查看冻结提交的逐项分数、裁判理由、当前题包的模范回答和评分标准；该文件包含私有内容且已被 Git 忽略。

```sh
PYTHONPATH=src venv/bin/python -m unittest discover -s src/tests -v
venv/bin/python benchmark/tasks/wall-pressure-d7/answer/reproduce.py
```
