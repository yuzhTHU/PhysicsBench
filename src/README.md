# PhysicsBench

从近期物理研究成果构造独立再发现任务，按题包运行不同 Harness 与基模，导出可离线浏览的中文看板。

从仓库根目录执行下面的命令。采集、校验、数值评分和页面生成使用 Python 3.11+ 标准库。IRT 分析使用 NumPy 和 SciPy。首次可用 `python3 -m venv venv` 建立环境。当前仓库的 [看板快照](../data/pipeline/dashboard.html) 可直接用浏览器打开。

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

所有来源共用类方法 `BaseCollector.tag(record)`。模型读取标题、摘要和关键词，返回带标签的 `ResearchMetadata` 副本。`collect()`、`iter_collect()` 和 CLI 都会自动执行这一步。

需要推理时，通过 `PHYSICS_BENCH_API_BASE` 指定 OpenAI 兼容的 API 地址（含服务要求的版本路径），通过 `PHYSICS_BENCH_MODEL` 指定模型。默认从 `PHYSICS_BENCH_API_KEY` 取密钥，也可用 `PHYSICS_BENCH_KEY_ENV` 指定另一个环境变量名。无鉴权的服务可将 `PHYSICS_BENCH_KEY_ENV` 设为空值。`PHYSICS_BENCH_PROVIDER` 或 `--provider` 设置运行记录中的服务标签，`--model` 覆盖默认模型。使用 Codex CLI 的命令需要网关支持 Responses API。在线调研还需要网关支持原生网页搜索。

| JSON 字段 | 可选标签 |
| --- | --- |
| `task_types` | 理论物理、计算物理、实验物理可多选。没有合适的具体标签时单选“其他”。 |
| `physics_domains` | D1 凝聚态与量子材料、D2 AMO 与量子信息、D3 粒子与核物理、D4 天体与宇宙学、D5 等离子体与聚变、D6 统计与非平衡物理、D7 流体与湍流、D8 光学与超快物理、D9 软物质与生物物理可多选。其它物理领域单选 `Others`。 |

| 来源 | 筛选与材料 |
| --- | --- |
| arXiv | 按首次提交日期和物理分类取候选，再由轻量模型根据每篇的标题、完整摘要、分类和期刊引用判断能否指出本文取得的原创物理结果。保留版本化摘要页、PDF 链接，以及源端提供的期刊引用和 DOI。[arXiv API](https://info.arxiv.org/help/api/user-manual.html) |
| Left to Solve | 读取维护者确认清单和题目目录，匹配物理主题，按完整证明首次入库日期取数。关联 PR 只提供归约或修订时，取维护者公开确认日作为 `solved_on`，最早发表日期留空。[GitHub 仓库](https://github.com/lefttosolve2/open-math-agents) |
| Unsolved Science | 检查日期窗口内变动的物理题提交，核对完整解答、证明或登记验证器材料、维护者分诊及新颖性记录。[GitHub 提交目录](https://github.com/Okidoki9903/unsolved-science/tree/main/submissions/solutions) |
| Codex | 通过一次 `codex exec` 按给定主题检索和核对一手来源。网关需支持 Responses 的网页搜索工具。 |
| GitHub | 通过 Codex 在 GitHub 上查找原创物理结果，以包含具体结论的提交、PR、release、issue 或 discussion 为依据，按结果首次公开的日期优先收录近期发现。可省略 `--prompt` 跨领域调研，也可指定方向、仓库或时间范围。 |
| 本地目录 | 递归处理文本、PDF、常见 Office/OpenDocument 文档及图片。处理图片时可用 `PHYSICS_BENCH_VISION_MODEL` 指定视觉模型，默认使用同一模型。模型会收到文档节选或图片。PDF 文本和扫描页读取分别使用 Poppler 的 `pdftotext` 和 `pdftoppm`。 |

GitHub 调研器可以用 `from physicsbench.collector import GithubCollector` 导入。它输出的记录使用 `source="github"`。

arXiv 可用 `physics-bench collect arxiv --screen-model MODEL` 更换筛选模型。模型逐篇指出贡献的归属和类型。只有两项分别为“本文取得”和“具体物理结果”才收录，例如新推导的界、仿真得到的物理关系、实测的上限或零结果。只汇总前人结果的综述、只报告运行速度的软件论文应被过滤。含原创测量的巡天、含新推导的综述都可以入选。每批最多处理 8 篇。模型回复缺项或格式错误时重试一次，再次失败则报告错误。收录后才打任务类型和领域标签，`--limit` 统计收录数。[筛选效果与逐篇记录](../notes/261210arXiv原创物理成果筛选.md)

使用 GitHub 的匿名 API 配额不足时，可以设置 `GITHUB_TOKEN`。`ResearchMetadata` 记录标题、摘要、作者、关键词、来源提供的发表或解答日期、研究类型、D1–D9 领域以及材料链接。arXiv 的 `published_on` 表示首次 arXiv 投稿日期，`journal_reference` 和 `doi` 可用于核对更早的期刊发表时间。日期缺少依据时保留空值。

指定 `-o DIR` 会为每项成果写一个 UTF-8 JSON，遇到已打标签的同版本记录会直接跳过。更高的 arXiv 版本会重新打标签并替换旧版。再次遇到旧格式记录时，会为已保存的那一版补上多选标签。省略 `-o` 时逐条刷新标准输出，每行一个 JSON，诊断信息写入标准错误。全文优先使用在线 PDF 链接；本地或仅有临时下载地址的 PDF 按内容哈希缓存到当前目录的 `data/papers/`。仅有证明或网页的成果保留原始来源。补充材料和数据集只记录链接。

## Step 2 · Task Construction & Validation

`construct` 先从 `ResearchMetadata` 获取论文 PDF、补充材料、公开数据与公开代码并放入 `TaskPath` 的 `sources/`，再依次执行 `build_dag`、`build_problem`、`build_solution`、`build_grading` 四个构造与内联检验阶段，最后经过整题终审与拒绝复核后发布题包 `TaskPath`。每次会话的默认时限为 40 分钟，可用 `--timeout` 调整。

```sh
physics-bench construct theoretical_physics -i output/research-example.json
physics-bench collect arxiv -N 7 --limit 1 | physics-bench construct theoretical_physics
physics-bench construct computational_physics -i research.json -o /tmp/tasks
physics-bench construct experimental_physics -i measurements.json --supplements --no-print-path
```

`-i` 接受单条 JSON（支持缩进）和 JSON Lines。省略 `-i` 或传 `-i -` 时逐条读取标准输入。文件中相对的 PDF 路径以元信息文件所在目录为基准。默认输出父目录为 `./benchmark/tasks/`，每完成一题就向标准输出写一行绝对路径。设置 `--no-print-path` 可以关闭路径输出。重跑同一篇同版本同类型的题会报告目录已存在。

如果构造过程或终审判定论文或候选题应放弃且经审核 Agent 确认，Python 接口抛出 `UnsuitableResearch`（别名 `TaskRejection`），CLI 将 `{"ok": false, "msg": "具体理由"}` 作为一行 JSON 写到 stderr 后继续处理下一条输入；若审核 Agent 认为该 rejection 理由不足则予以驳回并继续构造。下载正文失败、模型调用失败或缺少必需题包文件会报告到标准错误并以非零状态退出。

### 单独获取论文数据

默认启用的 `construct --include-data` 合并元数据链接、Nature 官方附件和论文全文中的候选地址。使用 Poppler 的 `pdftohtml` 读取正文和链接标注，按英文数据可用性章节和上下文筛选，保留页码、引文、链接标签和可识别的 accession ID。扫描件、断行地址、仅有数据库编号的描述和非英文表述可能漏检，可在 `data_urls` 中补充。使用 `--no-include-data` 可关闭数据发现和下载。

DOI 和 Zenodo、Figshare、Dryad、Dataverse 等仓库入口交给 Datahugger 0.13 列出文件。直链和仓库文件均按支持的格式流式下载，数据和代码共享每篇私有下载预算，默认 100 MB。程序核对可用的大小和受支持的校验和，记录 SHA-256。登录、申请、失效链接和不受支持的仓库可能导致失败。P0 不调用模型恢复下载。

`--dataset-discovery rules` 是默认模式。显式选择 `--dataset-discovery model` 会把带页码的论文全文和候选地址发送给当前配置的推理网关，每篇请求一次分类。网关失败时命令报错。程序只解析论文或元数据中实际出现的链接，排除常见期刊文章 DOI 和作者标识，回查参考文献中的数据条目。分类结果、模型用量、页码和引文核对结果写入私有 `datasets.json`。模型选出的无效编号不会触发请求。仅有数据库编号且未提供地址的材料仍需补充来源。

模型模式以主问题为依据区分起始观测、独立标定、已有输入、处理后数据、研究结果、混合材料和代码。通过原文核对的起始材料进入 `sources/data/` 候选区，构造时仍需核查图中对应先验或观测和实际文件内容。其余下载的数据保存在 `sources/private_data/` 供核对，不能直接选择为题面附件。代码和论文链接保留在审核记录中，不计为数据。不要把结果表、作者选定的模型或完整拟合程序作为题面输入。缺少必要测量时应据实报告，保持原研究目标。

`--private-data-mb` 调整私有数据和代码的总量（十进制 MB），不会修改公开输入上限。重试沿用保存的预算和分类，允许传入新预算。改变分类方式须另建目录。预检与构造均可启用以下参数。

```sh
physics-bench datasets -i research.json -o data/my-batch/model-01 --dataset-discovery model --private-data-mb 2000
physics-bench construct experimental_physics -i research.json --dataset-discovery model --private-data-mb 2000
```

单篇预检与重试示例（首次运行需要新的输出目录）：

```sh
physics-bench datasets -i research.json -o data/my-batch/paper-01
physics-bench datasets --retry -o data/my-batch/paper-01
physics-bench construct experimental_physics -i research.json --local-materials data/my-batch/paper-01/data
```

预检命令将 JSON 摘要写到 stdout。提取出错、文件缺失或超预算时返回非零退出码，可检查输出目录中的 `datasets.json` 和 `attachments.json`。重试会核对论文和成功文件的摘要，保留完整文件，重试解析失败的仓库和未成功的文件。已列出的仓库沿用原清单，更新版本或临时链接时请用新目录重新获取。仅预检目录支持重试。构造时可加 `--no-include-data` 只引入已下载的本地数据，此时应另行保留预检清单。

构造流程将上述清单和文件保存在私有 `sources/`。附件失败由构造器结合研究目标判断是否影响可解性。下载完整不保证数据适合作为题面输入，仍需检查来源、必要性和结论泄露风险。

公开材料合计上限为 100 MB，预期作答时间上限为一天。[设计稿第 2–3 页](../notes/20261210物理发现基准集讨论.pdf)

### 使用本地下载经验恢复数据

`datasets` 和 `construct` 均接受可重复的 `--recovery-skills DIR`。首次获取时该选项同时启用模型阅读全文。每个目录下按 `*/SKILL.md` 读取本地经验，按论文、失效地址及缺失材料匹配，最多提供四份流程节选。程序不执行其中的脚本，也不会修改经验库。

```sh
physics-bench datasets -i research.json -o data/my-batch/recovery-01 \
  --private-data-mb 2000 --recovery-skills "$FALLBACK_SKILLS" --recovery-skills "$SOURCE_SKILLS"
physics-bench datasets --retry -o data/my-batch/recovery-01 --recovery-skills "$FALLBACK_SKILLS"
```

通过已配置的网关最多做三轮决策，每轮最多四个动作。模型按资源编号查看论文出版页、仓库或其链接，下载需有原文引句。所有新文件均计入私有预算，保留在 `private_data/`，不进入公开候选。下载后另一次审核结合论文和文件预览区分研究数据、模型选择、代码及不确定材料。研究结果仅可作私下核查。完整的混合表格可能包含目标列，不能直接交给求解者。

`recovery.json` 记录技能摘要、来源链、失败原因、文件校验和及审核结果；`attachments.json` 汇总文件。重试保留成功文件，并按其大小预扣预算。原地址的失败记录保持原样，恢复了其他文件也不能证明原始数据完整。该流程不会申请受限数据、执行任意命令或自动补全缺测值。需要额外模型调用，默认关闭。

### 理论物理题的 Harbor 目录

`construct theoretical_physics` 仍输出外层题包路径。PhysicsBench 的本地作答和评分读取这个路径，Harbor 直接读取其下的 `task/`。外层保留 `sources/` 和 `construct/`。下表的 `problem/`、`solution/`、`grading/` 是构造和审查时使用的逻辑名称，计算和实验题仍使用原目录。

- `task/instruction.md` 合并研究问题和提交规范，Harbor 直接将其内容作为任务指令传给 Agent。环境中的同名文件在本地硬链接到题面，供本地审查、作答和独立评分程序读取。框架生成统一的 Python 3.12 slim Dockerfile，将 `task/environment/public/` 中的题面副本、交付清单和可选材料放到断网环境的 `/workspace/`。
- `task/solution/solve.sh` 将参考解提交到 `/logs/artifacts/submission.md`。独立评分容器复用同一镜像，由 Harbor 提供提交文件和 `task/tests/`，其中的 `solution/` 保留 `task/solution/` 的目录结构，递归硬链接除 `solve.sh` 外的所有普通文件，打包后可作为普通文件独立读取。另有 rubric 和框架生成的评分程序。
- `task/tests/test.sh` 通过 OpenAI 兼容的 Chat Completions 接口评分。运行前设置 `JUDGE_API_BASE`（含版本路径）、`JUDGE_MODEL` 和 `JUDGE_API_KEY`，仅评分容器读取这些变量。评分服务会收到题面、公开文本材料、参考解及其文本附件、rubric 和提交。二进制附件只提供文件名，评分依赖参考解中的说明。
- 逐项百分制结果保存在 `/logs/verifier/grade.json`，归一化得分写入 `reward.txt`。无效提交得零分，接口或评分格式错误会导致验证失败。可用 `harbor run -p "$TASK/task" -a oracle` 自测。发布前确认 `task.toml` 中的 `physicsbench` 是有权写入的组织。公开发布也会公开参考解和评分标准。

| 题包目录 | 内容 |
| --- | --- |
| `sources/` | 原始 `metadata.json`、完整论文 `reference.pdf`，以及默认下载的补充 PDF（`supplements/`）、公开数据（`data/`）和公开代码（`code/`）。可用 `--no-supplements`、`--no-include-data`、`--no-include-code` 关闭，或用 `--local-materials DIR` 导入本地附件。`attachments.json` 记录来源、入包状态和路径。 |
| `problem/` | 交给解题者的 `statement.md`、`submission_spec.md`、`requirements.json` 和题目需要的公开输入。 |
| `solution/` | `answer.md` 给出推导、依据的页码或公式，以及参考提交 `reference/`。数值题附上可运行的分析或仿真程序。 |
| `grading/` | 独立运行的 `grade.py`、百分制 `rubric.json` 和该题的固定评分材料。 |
| `construct/` | 私有的研究依赖图 `research.json`、公开规划 `public.json`、求解路径 `derivation.json`、正反评分样例 `scoring_cases.json`、阶段检查记录 `checks.json` 及验证证据 `validation/`。 |

三种题型共用四阶段构造与审查流程，Python 接口和 CLI 默认使用 `low` 推理强度，可用 `--reasoning-effort` 覆盖。审查区分 `blocking` 和 `minor`，只有已核实的阻断问题才应触发修订。

1. `build_dag`：建立研究依赖图 `construct/research.json`；若文章类型不适合可抛出 rejection。
2. `build_problem`：确定 `construct/public.json` 并生成 `problem/`，并行检查题面清晰度（三份独立盲读对比）与同原论文主问题的一致性，由决策 Agent 判断 `ACCEPT`、`REVISE`（重做并重新检查记录，理论题面最多两次）或 `DISCARD`。
3. `build_solution`：确定求解路径 `construct/derivation.json`（证据不足或关键数据未开源时可抛出 rejection）并构造 `solution/`，检查参考答案与原论文主结论的一致性，由决策 Agent 判断 `ACCEPT`、`REVISE` 或 `DISCARD`。
4. `build_grading`：确定常见正例与反例 `construct/scoring_cases.json` 并构造 `grading/`，生成独立测试提交并检验评分标准区分正反例的能力，由决策 Agent 判断 `ACCEPT`、`REVISE` 或 `DISCARD`。

### 理论题的研究起点与可解性

理论题把“这个知识早已存在”和“想到在这里使用它”分开处理。后者可以是私有的研究判断。原文阅读者准备主问题、候选输入和私有目标映射。隔离的选材会话只收到主问题、候选输入正文和附件说明，逐项说明删掉它会有什么后果。它只能选择输入。另一个隔离会话只看主问题，提出带原文定位的局部去提示修改。程序检查片段唯一、按序且互不重叠。第三个会话只看原问和候选替换，逐项选出共同应用时保留物理与定量范围的修改。未采纳的片段保留原文。程序应用后再核对全部目标。附件仍由原文阅读者选取并经复审核对。选材、改写和范围核对记录在 `construct/validation/framing/attempt_*/`。解题者只需提交一个 `response`，私有映射保留全部研究目标。旧题包仍按原交付清单运行。

每轮题面检查在 `construct/validation/problem/attempt_*/problem_consistency/` 留存以下证据。

- `blind.json` 记录独立于三次题意盲读的实际试推，包含一个实质推断、竞争解释和判别办法。无附件时只发送完整公开指令，有附件时仅提供公开目录。对最优化问题须尝试改变未约束的资源量，分清条件最优与全局最优。试推失败本身不构成退题理由。
- `counterfactual.json` 来自只看题面正文和私有结果陈述的独立会话，不读附件、原文或作者解释。它分别质疑题面是否提前给出关键联系和具体结果，要求引用连续原文。原文审查者结合实际材料判断是否成立，在 `target_checks` 中分别记录目标是否有依据（`motivated`）以及是否已被预告（`disclosed`）。
- `exploration.json` 逐项评估主问题、输入与附件是否夹带研究提示，通过 `faithful` 和 `source_check` 记录原文核对及公式差异，逐项解释为何公开问题要求各项主要发现，并检查竞争解释是否导致无法消除的歧义。程序核对引文是否出现在题面，物理含义仍须由审查者判断。引文失实或覆盖不全时先重审原题一次，再次失败按执行错误处理。
- 参考解审查在 `solution_consistency/targets.json` 逐项核实私有研究目标。参考解用数值例子佐证时，审查者须独立代入公开输入，必要时比较两个样本的差或比值，区分次要例子与必需预测。评分审查同时读取公开题面，检查是否暗中要求特定方法或辅助结果。接受不同解法时仍须满足公开的证据要求，例如只给数值样本不能替代明确要求的证明。

选材、局部改写、范围核对、私有结果对照和纯文本试推使用同一配置服务的 Chat Completions JSON 接口，需同时支持原有的 Responses 接口。证据只能支持具体推断，无法保证模型一定能完成任务或只存在一种正确解法。

理论物理题还会对照实际公开文件、研究图及原文逐项核查研究判断，记录在各次题面检查的 `problem_consistency/rediscovery.json`。逐项区分仍开放、定义问题所必需、可去除的提示。任何可去除的实质路线提示都会阻止直接通过。保留定义问题必需的先验和校准，检查题面是否泄露关键选择、是否仍有非平凡的独立推断、是否保留原论文的完整目标。无研究判断节点的证明题也须说明独立证明步骤。缺少必要材料时可在公开规划阶段提出拒绝。解答审查直接核对公开输入和参考解，检查隐藏假设和循环论证，并在 `solution_consistency/deliverables.json` 逐项记录结果及推导依据。缺少必需的定量结果会阻止直接通过。评分审查须指定一个缺少关键推断的样例，与完整替代解配对实测。在 `expectations.json` 中用 `alternative_id` 标识替代解，用 `alternative_change` 和 `alternative_check` 说明方法差异与独立验算。框架也会将参考解作为一份提交回放。评分前程序保证替代解和参考解均与捷径样例直接比较。若完整解未超过捷径、捷径超过预设上限或参考解低于替代解的预设下限，则阻断。审查者在 `grading_correctness/alternative.json` 给出替代解是否有效、扣分是否公平以及推导与扣分证据，任一失败均要求修订。替代解偏离预估区间需核查原因，仅凭偏差不作拒绝判决。

理论物理题任一阶段出现阻断项时不能直接接受。题面最多修订两次，每次从头检查。若仍有阻断项，锁定前停止构造。参考解与评分各可修订一次。修订后仍有阻断项时，程序在拒绝复核中维持原判并记录证据，不能仅用文字反驳后放行。轻微措辞问题不触发强制修订。

最后整题终审 Agent 审阅整个 `TaskPath` 及重构后仍遗留的检查问题，决定接受或放弃；除上述程序维持原判的情况，其余拒绝均由审核 Agent 对照 `TaskPath` 复核。

理论题提交 `submission.md`，科学证据由 `physics-bench grade` 按私有 rubric 评分。实验题提供真实观测和所需的独立标定，使用 `solution/analyze.py`；仿真题提供物理模型及初边值条件，使用 `solution/simulate.py`。数值参考程序在只含公开题目和参考程序的离线沙箱内重算参考值，求解环境提供 Python、NumPy 和 SciPy。作答者提交 `results.json`，数值评分按绝对与相对容差比较，标签采用精确比较。题目要求恢复函数关系时，评分器在私有取点上比较参考表达式和提交表达式的数值。

计算题与实验题在规划题面时若发现必要的仿真输入、观测或独立标定缺失，可在 `construct/public.json` 中报告 `unsuitable`、具体原因和出处，交由拒绝审核 Agent 复核。修订参考解时会同时提供上轮程序草稿，宿主重新离线运行并生成新参考值。数值评分按成果 ID 分配部分分，每项独立判定，核心发现至少占 60 分。

构造新理论题需要 Poppler 的 `pdftotext`。如需重评分既有 Lean 题包，请根据题包锁定的版本准备已编译的 PhysLean 库，可以用 `--lean-project DIR` 或 `PHYSICS_BENCH_LEAN_PROJECT` 指定 Lake 工程。下面以旧版题包使用的 `v4.24.0` 为例。[Physlib 源码](https://github.com/leanprover-community/physlib/tree/v4.24.0)

```sh
git clone --depth 1 --branch v4.24.0 https://github.com/leanprover-community/physlib venv/physlib
(cd venv/physlib && lake exe cache get && lake build)
venv/bin/python "$TASK/grading/grade.py" "$TASK/solution/reference" --lean-project venv/physlib
```

其中 `TASK` 为 `construct` 输出的目录。评分器将总分、满分和逐项得分以 JSON 写到标准输出。数值题使用同一调用方式，省略 `--lean-project`。

## Step 3 · Run and Grade

在 Linux 上用 Bubblewrap 运行 Codex。求解空间包含题面的副本和所需运行时，外部网络由命名空间隔离。应用、浏览器和网页搜索工具关闭，推理请求经过宿主中继，中继拒绝远程工具和远程文件输入。

```sh
physics-bench run codex -i "$TASK"
physics-bench collect arxiv | physics-bench construct theoretical_physics | physics-bench run codex | physics-bench grade
physics-bench grade -i "$TASK" "$RUN"
```

`run codex` 支持 `--model`、`--reasoning-effort`、`--timeout` 和 `--max-calls`。既有 Lean 题可用 `--lean-project` 指定已编译的 PhysLean 工程。显式选用 `--provider chatgpt` 时使用本机文件型 Codex 登录，选用 `--provider openrouter` 时使用 `OPENROUTER_API_KEY`。凭证由宿主中继持有。

`run codex` 逐行读取 stdin 中的题包路径，每完成一题就向 stdout 写一行归档路径。默认归档到 `benchmark/runs/<题包名>-<YYYYMMDDHHMMSS>/`，时间戳采用 UTC。`-o DIR` 为首题指定新目录，后续题包使用 `DIR-2`、`DIR-3` 等同级目录。运行目录含提交、最终答复、日志、`run.json` 和 `metadata.json`。后者记录题包、Agent、提供方、基模、思考强度、起止时间、用时（秒）和 token 用量。Codex 的完成事件缺少用量时，`token_usage` 为 `null`。[Codex 事件格式](https://learn.chatgpt.com/docs/non-interactive-mode)

`grade` 逐行读取 stdin 中的运行目录，从 `metadata.json` 或旧版 `run.json` 找到对应题包。每次评分输出一个 JSON 对象，含 `task_path`、`run_path`、`run_metadata_path`、`solver`（求解配置快照）、`score`、`max_score`、`criteria` 和 `metadata`（评测模型、思考强度、起止时间、用时和 token 用量）。`criteria` 中的每项包含 `id`、`score` 和 `comment`，存在可用的评分脚本结果时逐项核对。较早的运行如果只有 `run.json`，`run_metadata_path` 为 `null`。`-i TASK RUN` 和 `-i RUN` 用于单次评分。指定 `-o` 时，stdin 批处理写入 JSON Lines，显式指定 `-i` 时写入一个 JSON 对象。Python 的 `BaseGrader.grade_report(task, run)` 返回完整报告，`grade(task, run)` 返回逐项得分。

## Step 4 · Analysis

汇总和 IRT 拟合在本地计算，无需推理网关。`irt-fixed` 可用 `--eci-file` 读取离线榜单快照。

```sh
physics-bench analysis summary -i output/grades.jsonl
physics-bench analysis irt -i output/grading-reports/ -o output/irt.json
physics-bench analysis irt-4pl -i output/grades.jsonl -o output/irt-4pl.json
cat output/grades.jsonl | physics-bench analysis irt-fixed
physics-bench analysis irt-fixed -i output/grades.jsonl --eci-file data/eci_scores.csv --model-map data/eci-model-map.json
```

各分析命令接收 stdin 中的评分报告，也可用 `-i` 读取单个 JSON、JSONL 文件或包含这些文件的目录。`summary`、`irt` 和 `irt-4pl` 按运行器、提供方、基模和思考强度区分 Agent。先以满分归一化，同一配置在同一题上的多次运行取平均。`summary` 再对每个配置做逐题等权平均，输出百分制均分和题数、运行数。

`irt` 使用二参数 Logistic 曲线 `sigmoid(slope * (eci - edi))`。`irt-4pl` 使用 `g + (u - g) * sigmoid(slope * (eci - edi))`，分别估计低能力下的得分下限 `g` 和高能力下的得分上限 `u`。两个联合拟合都在各自的连通分量内定标，令平均 ECI 为 0、Slope 的几何平均为 1。缺测项不参与拟合。

三种 IRT 都使用 Epoch 方法中的 Beta 观测模型，将得分比例截到 `[0.001, 0.999]`，并用带先验正则化的 MAP 点估计拟合。`--score-noise` 指定期望得分为 50% 时的标准差，默认固定为 0.1。[Epoch AI 方法说明](https://epoch.ai/data/eci-documentation/methodology)

`irt-fixed` 默认读取 Epoch AI 的 General ECI CSV，也可用 `--eci-file` 提供同样含 `Model`、`eci` 列的本地快照。各基模的公开 ECI 固定。同一基模在同一题上的运行合并，忽略运行器、提供方和思考档位的差异。只拟合每题的 EDI 和 Slope，单位沿用公开 ECI 量尺。某题少于两个不同的已知 ECI 时，两项结果均为 `null`。找不到唯一公开模型名时，可用 `--model-map` 提供从运行模型 ID 到 CSV 模型名称的 JSON 对象，例如 `{"my-model-id": "GPT-6.2 Sol"}`。[Epoch AI 公开榜单](https://epoch.ai/eci)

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

### 理论题批次难度验收

构造器只判定单题科学质量。批次难度需要先冻结本批全部成题路径和模型名单，再独立作答、评分。每个题目和模型组合恰好一份报告。使用同一运行器、推理强度和评分配置，以及固定的 ECI 快照。示例中的三个模型 ID 应替换为本次实测 ID。

```sh
physics-bench analysis irt-fixed -i output/grades.jsonl --eci-file data/eci_scores.csv \
  --model-map data/eci-model-map.json --check-tasks output/tasks.txt \
  --check-models model-a model-b model-c -o output/difficulty.json
```

检查模式要求至少三个不同能力锚点。理论题评分报告的 `metadata.run_status` 必须为 `finished` 且 `metadata.submission_ready` 必须为真。缺交、超时、旧报告无状态或缺测时不计算验收均值。合法零分保留。所有题等权平均 EDI 严格大于 160，且至少一道 EDI 严格大于 175 才通过。未通过时写出报告并返回非零退出码。不可凭少量锚点的点估计保证未来批次难度，仍应检查逐题分数、区分度和独立复测。普通 `irt-fixed` 不受影响。

### 按独立再发现所需的材料预筛和拆表

以下步骤均为可选，会调用当前配置的网关。筛选发送带页码的论文全文，拆表还发送列名和表格样本。仅在材料允许发送时使用。

```sh
physics-bench collect screen -i research.jsonl -o data/my-batch/screen > screened.jsonl
physics-bench datasets --separate-from data/my-batch/recovery-01 -o data/my-batch/columns-01
physics-bench construct experimental_physics --dataset-discovery model --separate-columns -i research.json
```

预筛仅查看论文和元数据。计算研究重点检查物理设定、独立计算成本和必要外部输入，实验研究检查观测、标定和覆盖范围。默认按输入顺序输出全部元数据，私有判断另存。可重复指定 `--priority` 过滤。建议优先构造的 `first` 要有至少两段可核对的引文，且另一次不看初判的模型复核也认可普通 CPU 一天内的可行性。这个预算只用于排序。`fetch` 表示有待核实的补数线索，`blocked` 表示有具体缺口，证据不足、题型冲突或复核不通过均归 `review`。引文核对只能证明文字出现过。预筛不替代验证器。

单独拆表读取已有目录中的 `reference.pdf` 和 `private_data/`，结果写入新的空目录。构造时加 `--separate-columns` 会在获取数据后执行相同步骤。支持单文件不超过 10 MB、有表头的 CSV、TSV、空白分隔表和常见 AAS 定宽表。两轮判断都认可的先验、观测或标定列须全列为数值，原样保留全部行。若行选择或排序存疑，投影仅存入 `private_projections/`。其余候选写入 `data/columns/`，私有 `columns.json` 记录原文件、摘要、列映射和两轮判断。构造时仍须检查量纲、误差、覆盖范围与泄题风险。程序只允许通过公开计划且摘要匹配的投影进入题包。

### 理论题的私有评分点

`physics-bench construct theoretical_physics --private-criteria` 可试用私有分项提示，默认关闭。公开的 `requirements.json` 可以只要求一份研究报告。私有 `rubric.json` 中可使用多个唯一的评分项 ID，通过 `requirement_id` 指向同一公开交付。采用这种格式时，所有评分项都要指向有效交付，覆盖所有交付且总分为 100。旧题包仍支持每项交付对应一个同名评分项。

- `decision="binary"` 要写明 `pass_if` 和 `fail_if`，用 `public_anchor` 摘录题面连续原文，并在 `verification` 中给出复算方法。每项只检查一个可复核的物理预言，给出适用条件、等价形式及反例。局部评分和 Harbor 验证器都只接受零分或该项满分。
- `decision="judgment"` 用于假设的合理性、论证质量等需要专家判断的部分，须列明部分分依据。

在物理问题允许时，争取让超过 50 分具备明确判据。二值计分只约束分数，模型仍需判断证据。复查时按分值核对判据是否可独立执行、是否允许等价解、是否依赖未公开的条件。缺少根据的精度阈值、隐藏子问题和限定论文路线的步骤均不计入客观分。

### 理论题的可选前提审查

`physics-bench construct theoretical_physics --audit-prerequisites` 在研究图生成前增加一次全文推理，默认关闭。程序对照 PDF 页码和原文过滤引文，把物理输入、研究选择、混合材料和缺口的候选记录写入私有 `construct/prerequisites.json`。只有研究图与公开材料选择阶段额外收到该文件。引文匹配不保证分类正确，作者仍须独立核查。此选项不改变下载策略，也不会按预审意见直接淘汰论文。

### 自足理论论文的分阶段修订

对可用 `pdftotext` 提取正文、无需外部数据的论文，可在配置好网关后运行
`physics-bench construct theoretical_physics --analytic-revisions --reasoning-effort high -i research.jsonl`。
此选项默认关闭，直接通过网关提交结构化请求，不下载附件，不能与先验预审、本地附件或分栏提取同时使用。可追加 `--private-criteria` 将公开交付拆为多个私有评分项。

程序根据推导、盲解和审查结果回到公开材料、参考解或评分阶段，最多走 12 轮。参考解和替代解均须达到 80 分，缺关键推导的捷径答案至多 40 分。题包中的 `construct/reviews/` 保存审查与试评分证据。输出目录下的 `.analytic/` 保存私有检查点，同配置重跑时复用。输入或提示变化导致签名冲突时使用新输出目录。内部审查不能替代独立的 `validate` 和多模型实测。

使用 `--analytic-revisions --reselect-derivation` 时，若推导检查明确返回 `missing_open_data`，构造器可在剩余轮次内重新选择一次独立、核心且可定量推导的理论贡献。此功能默认关闭。新目标必须有原文页码、引文和输入充分性说明。原研究图、拒绝原因、排除的验证任务和新目标保存在私有 `construct/reselection.json`。改选后的题目应与完整原目标分别统计。其他拒绝、格式错误和网络异常不会触发改选。

解析流程会从同一请求的完整 JSON 草稿中识别缺失目标，为每个遗漏目标单独补写推导，再对合并后的推导做完整校验。使用 `--analytic-revisions --extra-cycles 5` 可在默认 12 轮后继续最多 5 轮，保留审查反馈供参考解与评分修订。默认额外轮次为 0。额外轮次的成题率应单列，明确拒绝不会因增加预算而自动撤销。
