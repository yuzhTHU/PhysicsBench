每个评测任务包含问题（可包含数据）、答案、评分标准，推荐组织形式如下：
- 问题：`tasks/{task_name}/problem/problem.md`。此文件应尽量保持简洁，以便人类可读。
- 问题数据 / 补充材料（须在 problem.md 中说明其用途）：`tasks/{task_name}/problem/...`
- 参考答案：`tasks/{task_name}/answer/answer.md`。此文件应为对 problem.md 的模范回答。
- 评分标准：`tasks/{task_name}/answer/rubrics.md`。此文件应为对 answer.md 的评分标准。
- 答案数据（须在 `answer.md` 或 `rubrics.md` 中说明其用途）：`tasks/{task_name}/answer/...`

**关于评分标准**：评分标准建议采用百分制，给 answer 中的各个重要步骤赋予明确的得分点，例如计算出某个数值处于预期区间以内、或者给出预期的结论等。打分 Agent 应生成一个结构化的 JSON，包含了各个得分点的得分、针对该得分点的简要说明（根据具体问题确定可选项，例如 Passed / Formulaic or conceptual error / Derivation error / Calculation error / Incomplete error；但不同问题的 category 应尽可能相同以便横向统计）、以及最终总分

**关于测评流程**：建议使用 Codex CLI 的非交互模式（codex exec）运行实验，实验时将 `tasks/{task_name}/problem` 复制到 `/tmp/` 中，并在此目录下启动 codex exec，直接将 `problem.md` 的内容作为初始 prompt 注入，关闭联网查询和访问其他路径（尤其是 `tasks/{task_name}/answer`）的权限。运行结束后，将此目录复制到 `runs/{task_name}/run_{number}/` 中等待测评。为了稳定地评估被测模型的性能，推荐进行 3 次重复实验，运行结果分别存入 `runs/{task_name}/run_{1,2,3}` 中。

**关于打分流程**：建议使用能力较强、幻觉较小的模型，例如 GPT-6.1-Sol 或 GPT-6.2-sol。同样使用 Codex CLI 的非交互模式，将 `runs/{task_name}/run_{number}` 和 `tasks/{task_name}/answer` 复制到 `runs/{task_name}/evaluation_{number}` 中，并在此目录下启动 `codex exec`，要求打分 Agent 参考 `answer/answer.md` 和 `answer/rubrics.md` 的内容对 `run_{number}` 中提交的结果进行打分。为评估打分流程的稳定性，在完成 `runs/{task_name}/evaluation_{1,2,3}` 的打分后，可以找到其中分数最高的一次实验（例如 `runs/{task_name}/run_2`），进行额外的 2 次独立打分，结果并保存到 `runs/{task_name}/evaluation_2-{2,3}` 中。
