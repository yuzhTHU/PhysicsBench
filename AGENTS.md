# PhysicsBench 的目标

PhysicsBench 的目标是从近期原创物理研究中**全自动生成并持续评估物理基准测试（benchmark）**。从发现论文到统计分析，各阶段都应支持批量运行、来源追溯、故障定位和单独重跑。当前通过多个 CLI 子命令组合运行。验证器给出判决，调用方根据判决筛选题目、调度后续任务和重跑。

核心考察能力是**独立再发现（rediscovery）**。题面给出主研究问题和研究开始时可获得的必要材料。解题者自行选择假设、近似、模型和推导路线，回答完整的主问题。若题面预先给出论文的关键思路或结论，即使答案可复现、评分稳定，也偏离了目标。

# 流水线与代码入口

本节的模块路径相对于 `src/physicsbench/`。命令前缀为 `physics-bench`，由 `pyproject.toml` 指向 `cli/main.py`。业务逻辑放在各阶段模块中，`cli/` 负责参数解析、输入输出和调度。详细用法见 `src/README.md` 和各子命令的 `--help`。

| 阶段与命令 | 实现与 CLI | 输入、职责与输出 |
| --- | --- | --- |
| 1. `collect SOURCE` | `collector/`、`cli/collect.py` | 各来源自行筛选原创成果，共用 `BaseCollector.tag` 标注任务类型和物理领域。每行输出一条 `ResearchMetadata`。指定 `-o DIR` 可去重并按篇保存为 JSON。 |
| 2. `construct KIND` | `constructor/staged_constructor.py`、各题型的 `*_constructor.py`、`cli/construct.py` | 读取元数据 JSON 或 JSONL，准备原文与附件并生成候选题包。每行输出一个 `TaskPath` 绝对路径。 |
| 3. `validate` | `validator/base_validator.py`、`cli/validate.py` | 读取题包路径，并行检查原文忠实度、题面清晰度与评分正确性并汇总证据。输出 JSON，包含判决（`ACCEPT`、`REVISE` 或 `DISCARD`）、理由及验证证据目录。 |
| 4. `run codex` | `run/codex_runner.py`、`cli/run.py` | 读取题包路径，离线隔离作答，归档提交内容和 `metadata.json`。逐行输出作答目录路径。 |
| 5. `grade` | `grade/base_grader.py`、`cli/grade.py` | 从作答目录追溯题包（也可用 `-i TASK RUN` 指定），对照参考解和评分规则逐项评分。评分报告保留题包和作答目录的路径，以及求解与评分的元信息。 |
| 6. `analysis METHOD` | `analysis/summary.py`、`analysis/irt.py`、`analysis/public_eci.py`、`cli/analysis.py` | 接受 stdin、JSON、JSONL 或报告目录，汇总一批评分报告，输出一份统计结果。 |

- 新增来源（`SOURCE`）时，检查 `collector/__init__.py` 中的 `COLLECTORS`。
- 新增题型（`KIND`）时，检查 `constructor/__init__.py` 中的 `CONSTRUCTORS`。调用方显式选择 `theoretical_physics`、`computational_physics` 或 `experimental_physics`。
- 共享类型 `ResearchMetadata` 和 `TaskPath` 分别定义在 `core/research.py` 和 `core/task_path.py`。

## 批量处理

**验证和作答共用题包路径清单。** `validate` 输出判决 JSON，其中的 `run_dir` 存放验证证据。`run codex` 输出作答目录路径，供 `grade` 读取。不要把验证结果直接传给 `run codex` 或 `grade`。

假设独立批次目录中已有筛选好的理论物理论文元数据 `research.jsonl`，在 Bash 或 Zsh 中执行以下命令可验证并试测**全部候选题**。

```sh
set -o pipefail
physics-bench construct theoretical_physics -i research.jsonl > tasks.txt
physics-bench validate < tasks.txt > validation.jsonl
physics-bench run codex < tasks.txt | physics-bench grade > grades.jsonl
physics-bench analysis summary -i grades.jsonl
```

若只试测通过验证的题目，先将判决与输入路径逐条对应，筛出 `ACCEPT` 对应的路径，再交给 `run codex`。验证中断时先核对记录，避免错配。

维护管道时，检查 `cli/_jsonl.py`、`cli/_streams.py` 及相邻命令的读写行为。

- `stdout` 只写下游可直接解析的结果，日志和诊断写入 `stderr`。
- 构造器拒绝不适用的来源时，将拒绝理由以 JSON 写入 `stderr`，继续处理下一篇。
- 下载、网关或程序错误应保留非零退出状态。

## 构造与隔离

**解题者只能读取题包中的 `problem/`。** 题面及随附材料须自足，不能要求联网或引用该目录外的文件。其余目录均为私有。`sources/` 保存原始元数据、论文全文与附件，`construct/` 保存构造过程中的材料，`solution/` 保存参考解，`grading/` 保存评分标准与代码。修改隔离逻辑时，同时检查可读目录和网络权限。

构造分七步。每步只向 Agent 提供必要输入，用稳定的交付 ID 对齐题目要求、参考解和评分点。

1. 建立研究依赖图 `construct/research.json`。区分先验、研究者自行作出的选择和推导结果。图须为连通的有向无环图（DAG），唯一终点是主结论。
2. 在 `construct/public.json` 中划定公开边界。公开主问题，保密主结论和关键思路。
3. 由程序根据公开材料生成 `problem/`。
4. 在 `construct/derivation.json` 中推导并核对可解性。退回修订后，重新检查公开材料是否足以支持原目标。即使 ID 齐全，也不能把定量发现降为定性讨论。
5. 撰写参考解 `solution/answer.md`。
6. 设计评分样例 `construct/scoring_cases.json`。
7. 生成评分标准 `grading/rubric.json`。

缺少必要观测或标定时，先按原文给出的来源补齐并记录出处。不得为提高成题率而编造输入、暗中增加条件或缩小目标。有独立依据的勘误记入私有材料。构造阶段检查材料、格式和可解性，独立质量判决由 `validate` 给出。

修改产物格式时，同步检查 `constructor/` 下的 `research_graph.py`、`construction_plan.py`、`_rediscovery_prompts.py` 和 `author_checks.py`。写文件的 Agent 应能在当前会话中调用与宿主一致的检查器并修正错误。宿主仍须独立复查。

## 用 IRT 做质量控制

先用 `physics-bench analysis summary` 查看各 Agent 的平均得分。做项目反应理论（IRT）分析时，汇集不同能力水平的 Agent 在共同题目上的评分，保留每次运行的模型、推理强度和评分配置。

| 子命令 | 估计哪些参数 |
| --- | --- |
| `analysis irt` | 联合估计 Agent 能力 ECI、题目难度 EDI 和区分度 slope。 |
| `analysis irt-4pl` | 在上述三项之外，估计每道题在低能力端的得分下限和高能力端的得分上限。 |
| `analysis irt-fixed` | 按基模合并评分，用公开 ECI 固定能力，只估计 EDI 和 slope。记录 `--model-map` 映射和 ECI 数据版本，离线或复现实验时用 `--eci-file` 指定本地快照。 |

**解读参数。** 在二参数模型中，ECI 等于 EDI 时预期得分率为 50%。在同一尺度下，EDI 越高，题目越难。当 ECI 接近该题的 EDI 时，slope 越大，同样的能力差距对应的预期得分率差距就越大。

**比较结果。** 自由拟合对 Agent 与题目组成的二分图按连通分量分别定标，每个分量内 ECI 均值为 0、slope 几何均值为 1。不同分量、独立拟合、自由拟合与固定 ECI 拟合之间的绝对值不可直接比较。评估筛题效果时，保持模型和评分配置一致，优先使用共同锚点，并报告题数、覆盖率和难度分布。

**复查异常。** 低区分度、普遍满分或普遍零分都值得复查。结合验证证据排查思路泄露、输入缺失、题意歧义、评分偏差和模型能力覆盖不足，避免仅凭单一阈值淘汰题目。

# 目录约定

1. 保持根目录整洁，避免新增不必要的文件或目录。
2. `data/` 目录用于存放数据。
3. `notes/YYMMDD*.md` 用于记录想法、尝试和关键实验结果。
4. `papers/*.pdf` 用于存放相关文献以供查阅。
5. `venv/` 用于 Python 环境。
6. `benchmark/` 下的 `tasks/`、`validation/`、`runs/` 分别用于存放题包、验证证据和作答归档。批次清单、评分报告和分析结果可放入 `data/<批次名>/`，不同实验分开保存。

# 多 Agent 协作与测试

- 开工前执行 `git status --short` 检查工作区，明确负责的模块、共享接口和输出目录。保留其他 Agent 的未提交改动。
- 并行实验使用独立批次目录，启动前先确认已有进程和暂停标记，避免重复派发或覆盖结果。
- 修改跨阶段字段时，同步核对生产者、消费者、CLI 和测试。
- 交接时记录改动范围、验证命令、产物位置、仍在运行的任务和未解决的问题。
- 不要将本机凭据、批次脚本中的服务优先级或个人路径写入通用代码。
- 使用 Python 3.11+。在仓库根目录执行 `venv/bin/python -m pip install -e .` 安装，激活该环境后使用 CLI。
- 测试放在 `src/tests/`，全量测试命令为 `PYTHONPATH=src/tests venv/bin/python -m unittest discover -s src/tests`。接口验证优先使用本地样例和模拟响应，真实批量推理前先做小样本检查。

# 本工作区的推理调用规范

**默认顺序**为无问 → Intern → TokRouter，优先使用 DeepSeek。此约定适用于本工作区内需要调用模型的采集、构造、验证、求解和评分任务。仅在当前服务不可用或缺少所需接口时，才为下一次调用选择后备服务。

**本批次仅题目构造例外**，优先使用 TokRouter 的 `gpt-6.1-terra`，后备依次为无问、Intern，以及 TokRouter 的 `gpt-6.2-sol`。验证、求解和评分仍沿用下表顺序。

| 顺序 | 服务 | OpenAI 兼容 API 地址 | 凭据变量 | 优先模型 |
| --- | --- | --- | --- | --- |
| 1 | 无问 | `https://tsinghua.neogpu.com/maas/v1` | `WUWEN_API_KEY` | `deepseek-v4.1-flash` |
| 2 | Intern | `https://discovery-api.intern-ai.org.cn/v1` | `INTERN_API_KEY` | `deepseek-v4.1-flash-1017` |
| 3 | TokRouter | `https://tokrouter.ai/api/v1` | `TOKROUTER_API_KEY` | `gpt-6.2-sol` |

本机凭据存放在 `~/.api_keys`。调用前仅向本次调用进程提供所选服务的凭据，并设置 `PHYSICS_BENCH_API_BASE`、`PHYSICS_BENCH_MODEL`、`PHYSICS_BENCH_PROVIDER` 和 `PHYSICS_BENCH_KEY_ENV`。`PHYSICS_BENCH_KEY_ENV` 填写凭据变量名。

不打印或写入密钥，也不使用 Codex 订阅登录作为后备。汇总与 IRT 分析均在本地执行。

# Harbor Hub 使用约定

- 默认组织为 `yumeow`。CLI 调用时从 `~/.api_keys` 单独读取 `HARBOR_API_KEY`，仅传给本次 Harbor 进程。不要加载整个凭据文件、打印密钥或将密钥写入项目。检查 `harbor auth status` 时隐藏密钥片段。
- `HARBOR_API_KEY` 优先于 CLI 登录。若密钥被拒绝，提醒用户从当前 shell 移除该变量，后续命令使用 `env -u HARBOR_API_KEY harbor ...`，重新检查登录状态。不要要求用户在聊天中粘贴密钥。模型密钥由组织在 Hub 设置中管理，按名称选用。
- MCP 未连接时可使用 CLI 访问 Hub。MCP 使用浏览器 OAuth，保留空的 API Key、Bearer Token 和自定义请求头。连接后用 `harbor_whoami` 核对组织，读取 Hub 数据使用 MCP，先按条件搜索，再按 ID 查看任务、试验或包。
- 托管任务消耗额度。每次启动前用 `harbor run ... --launch --org yumeow --dry-run` 或不带 `confirm` 的 `harbor_start_job` 展示计划，等待用户明确批准后再启动。取消前也须征得同意。上传默认私有，仅在用户明确要求时添加 `--public` 或 `--share`。
- 不确定命令或参数时先查阅 [官方文档索引](https://docs.harborframework.com/llms.txt)，再查看 `harbor <command> --help`。开始编写任务、验证器或发布时，向用户推荐[对应的 Harbor 技能](https://docs.harborframework.com/ai-agents)，经同意后再安装。

# 绘图约定

- 使用 jupyter notebook 绘图
- 除非用户明确要求，否则每个 figure 应该包含至少两列 panel
- 除非用户明确要求，否则不要隐藏 axes 的右侧坐标轴和上方坐标轴
- 如无用户明确要求，文字只应出现在以下位置：`ax.title`, `fig.suptitle`, `xticklabels`, `yticklabels`, `legend`，以及部分带有文字的绘图要素（例如内部有数字编号的圆点）。避免使用 text 和 annotation 在图中绘制额外的说明文字。
- 使用 DPI=300
- 视 Axes 内容的复杂程度，将 axes-width 设置为 {4cm, 6cm, 8cm}；宽高比设置为 {1, 1.414, 1.618, 2}。对于包含 colorbar 的 axes，这里的 axes-width 和宽高比不包含 colorbar 的尺寸。
- 除非相邻 axes 之间的 colorbar 或者文字发生重叠，否则 axes 间距（水平 & 垂直）设置为 2cm
- 使用 `linewdith=1` 绘制各种线条，包括但不限于：spline-line、grid-line、xticks、yticks、error-bar、box-edge、plot-line、scatter-edge、……
- 使用 `fontsize={14,11}` 两种字号显示重要文字和不重要文字；不使用其它字号。
- 对于复杂的绘图元素，例如含有大量节点的 scatter，使用 rasterized=True。
- 图片中只使用两种字体：中文用微软雅黑、英文用 Arial。特殊情况下可使用 Arial Narrow 这种收窄字体以呈现一些特殊信息 / 较长信息
- 画面中使用标准的黑色（`#000000`）和白色（`#ffffff`）。当画面中需要一种彩色时，优先使用蓝色 `#546de5`；当需要第二种颜色时，优先使用红色 `#c44569`；当需要使用第三种颜色时，优先使用紫色 `#bb65b6`；当需要更多颜色时，依次使用 `#71a451, #5f99ce, #c57b3e`。
- 使用 `fig.savefig('../*.png', dpi=300, transparent=True); fig.savefig('../*.svg', dpi=300, transparent=True)` 保存图片；在用户需要时，还可通过 `from mpl2pptx import save_pptx; save_pptx(fig, '../*.pptx')` 将图片保存为可编辑 pptx。
