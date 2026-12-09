# PhysicsBench

从新发表的物理成果构造盲测复现题，按题包运行不同 Harness 与基模，导出可离线浏览的中文看板。

从仓库根目录执行下面的命令。采集、校验、数值评分和页面生成使用 Python 3.11+ 标准库。首次可用 `python3 -m venv venv` 建立环境。当前仓库的 [看板快照](../data/pipeline/dashboard.html) 可直接用浏览器打开。

## 采集与筛选

独立的采集入口按来源解析参数，并把元信息输出为 UTF-8 JSONL。每行对应一篇文章。

```sh
venv/bin/python src/physicsbench/cli/fetch.py arxiv --category quant-ph --limit 10
venv/bin/python src/physicsbench/cli/fetch.py lefttosolve --as-of 2026-12-06 --limit 10
venv/bin/python src/physicsbench/cli/fetch.py unsolved --start 2026-11-01 --limit 10
venv/bin/python src/physicsbench/cli/fetch.py manual /path/to/paper.pdf --date 2026-12-06
venv/bin/python src/physicsbench/cli/fetch.py codex --prompt '找近两个月可定量复现的壁湍流结果' --limit 5
```

每种来源的 `--help` 列出可用选项。Python 调用方可通过 `physicsbench.fetchers` 引用获取器类，再用 `fetch()` 读取 `ArticleMetadata` 序列。三个固定线上来源默认取上海当天之前三个自然月（含首尾日）的最新 36 条匹配记录。人工文档支持一次传入多个文件，日期由调用方提供。

Codex 获取器使用 PATH 中已登录的 Codex CLI，把用户 prompt 与研究及格式说明一起交给 `codex exec`。它使用实时搜索核对一手来源，按 JSON Schema 交付。Python 会检查搜索事件、结果数量、字段类型、日期和 URL，再按来源链接去重并返回 `ArticleMetadata`。默认最多返回 10 条，单次运行限时 180 秒，可通过 `--limit`、`--timeout` 和 `--model` 调整。

`screen.py` 读取 `fetch.py` 生成的 UTF-8 JSONL，每批最多八篇交给指定模型。输出保留每篇文章的完整元信息，并增加 `decision`（保存或不保存）与 `reason`（简短理由）。省略 `-i` 时读标准输入，省略 `-o` 时写标准输出。

```sh
venv/bin/python -B src/physicsbench/cli/fetch.py -o data/articles.jsonl \
    arxiv --category physics.flu-dyn --limit 6
venv/bin/python -B src/physicsbench/cli/screen.py -i data/articles.jsonl -o data/screened.jsonl \
    --provider openrouter --model qwen/qwen3-30b-a3b-instruct-2507
```

省略文件路径即可直接连接两个命令，也可以用 `-i -` 显式指定标准输入。

```sh
venv/bin/python -B src/physicsbench/cli/fetch.py arxiv --category physics.flu-dyn --limit 6 | \
    venv/bin/python -B src/physicsbench/cli/screen.py --model qwen/qwen3-30b-a3b-instruct-2507
```

筛选的服务商可选 `openrouter` 或 `deepseek`，分别从 `OPENROUTER_API_KEY` 和 `DEEPSEEK_API_KEY` 取凭据。

原有题库工作流使用以下命令更新和查看 SQLite：

```sh
venv/bin/python src/bench.py collect --as-of 2026-12-03 --limit 36
venv/bin/python src/bench.py list --source lefttosolve
venv/bin/python src/bench.py triage arxiv:2612.04277 --model qwen/qwen3.6-flash
```

日期省略时取上海当天。窗口起点为向前推三个自然月的同日，含首尾日。采集器按源分别提交事务；单源故障返回非零并保留其上次成功的样本。重复运行以稳定 ID 更新，`list --archive` 可查看已退出最近采样的条目。多次 `--source` 指定源，`--category` 可覆盖 arXiv 默认的九个物理分类。每源最多保留当次匹配的 `--limit` 条，不同源覆盖率不同。

| 来源 | 取样与核验口径 |
| --- | --- |
| arXiv | 依据首次投稿时间查询，保存版本化链接、摘要和分类。旧稿的新修订不会重置年龄。[Atom API](https://info.arxiv.org/help/api/user-manual.html) |
| Left to Solve | 只选 `outcome=open`、非子步骤、带证明 PR 的解答，通过随机游走、量子、湍流等词在题名中筛选物理交叉候选。窄词表会漏掉部分相关题，原命题与形式化命题仍需核对。[解答记录](https://lefttosolve.com/solved) |
| Unsolved Science | 使用 GitHub 项目部署时生成的验证名录，要求 Physics & Astronomy、solution、machine_checked_solution。保留原提交和独立语句评审状态，同一问题的不同证明有不同记录。[项目](https://github.com/Okidoki9903/unsolved-science) · [部署名录](https://www.unsolvedscience.org/data/verified.json) |
| 人工文档 | `ingest FILE --date YYYY-MM-DD [--title TITLE]` 接收 PDF、Markdown、文本、CSV 和 JSON，按内容哈希去重。默认私有，显式 `--public` 才进入公开候选展示。日期由供题者给出。 |

SQLite 在 `data/pipeline/catalog.sqlite`，本地文档在 `data/pipeline/documents/`，均已忽略。初筛调用用户选定的模型，输出领域、建议和依据，保存在候选记录的 triage 字段，供后续出题 Agent 使用。近期窗口仅用于降低复现时遇到旧成果的机会。

## 出题

### 从 JSONL 创建已验证的题包

已有脚本也可以通过 `create_task.py` 调用同一入口。

```sh
venv/bin/python -B src/physicsbench/cli/construct_task.py \
    -i data/articles.jsonl --article-id arxiv:2612.06000 \
    -C benchmark/tasks -o droplet-bridge \
    --prompt '复现早期液桥增长定律。给出可离线完成的有限尺度算例。'
```

`construct_task.py` 接收 `fetch.py` 或 `screen.py` 输出的 JSONL。省略 `-i` 时读取标准输入，并跳过标记为“不保存”的记录。若有多篇可用文章，用 `--article-id` 指定其中一篇。`-C` 指定 Codex 的工作目录。省略 `-o` 时由文章 ID 生成题包名称，最终题包路径写到标准输出。本机需有已登录的 Codex CLI，以及用于离线验证的 Linux `bwrap`。相关本地材料可放在工作目录中，并在 Prompt 指明路径。

```sh
venv/bin/python -B src/physicsbench/cli/fetch.py arxiv --category physics.flu-dyn --limit 1 | \
    venv/bin/python -B src/physicsbench/cli/screen.py --model qwen/qwen3-30b-a3b-instruct-2507 | \
    venv/bin/python -B src/physicsbench/cli/construct_task.py -C benchmark/tasks \
        --prompt '设计可离线复现的有限尺度算例。'
```

`--constructor experimental` 选择实验物理构建器。它在通用出题约定之外加入实验专用 Prompt，并把完整的弹簧标定演示题放到本次 Codex 的暂存区。演示数据为合成测量。示例的公开检查器、参考重放和隐藏评分器都可以离线运行。实验物理构建器可直接使用内置 Prompt，也可用 `--prompt` 补充要求。省略 `--constructor` 时使用通用制题流程。

```sh
venv/bin/python -B src/physicsbench/cli/construct_task.py \
    -i data/articles.jsonl --article-id arxiv:2612.06118 \
    -C benchmark/tasks -o brownian-experiment --constructor experimental \
    --prompt '选取一项能从给定实验数据复算的结论，写清单位和不确定度。'
```

新的学科构建器可继承 `BaseConstructor`，分别提供 `prompt_path` 和 `demo_task`。通用的 Codex 调用、离线验收与发布流程由基类复用。

Codex 按 [制题指导](physicsbench/guides/create_task.md) 写题面、公开检查器、参考答案和逐项评分标准。脚本检查 `problem/` 总大小是否在 1 GB 内，并离线测试标准和空提交。有客观评分脚本时，还用结构合格的错解验证扣分。有参考解脚本时，会从公开输入重跑。通过后才创建最终目录。原文核对和独立复算的依据，以及宿主执行的检查结果，保存在 `answer/verification.json`。

此命令生成的题包可使用 CSV 等自定义提交格式。下文的旧版 `validate`、`run` 和 `grade` 使用既有的 `submission.json` 与 `rubric.json` 约定。

### 既有题库制题入口

```sh
venv/bin/python src/bench.py author arxiv:2612.04277 wall-pressure-new \
    --harness cc --model qwen/qwen3.6-flash \
    --evidence /path/to/paper.pdf --evidence /path/to/mean-profiles.csv
```

将路径换成实际材料，任务名使用新的短标识。省略 `--evidence` 时，程序分别获取 arXiv 原文、Left to Solve 已合并的 Lean 证明、Unsolved Science 提交及可用的证明，或读取已导入的文档。原文未提供复算所需数据时，可以追加本地补充材料。PDF 文本提取需 `pdftotext`。模型在独立工作区阅读科学材料和 [出题指导](physicsbench/guides/author.md)，生成公开题面、输入、参考解和评分项。发布到 `benchmark/tasks/` 前宿主程序检查题包结构、客观分比重和标准提交。机器生成题标记为 `generated`，可试跑，独立核对科学结果后可将 task.json 的 stage 改成 `pilot` 进入公开试制看板。`reviewed` 表示已另行完成领域复核。模型调用中的材料会发给所选推理服务，私有材料可接入本地服务。

仓库附有随机游走开放题的已核验摘录，可复现实测的低成本制题过程。先采集 Left to Solve，再运行：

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
