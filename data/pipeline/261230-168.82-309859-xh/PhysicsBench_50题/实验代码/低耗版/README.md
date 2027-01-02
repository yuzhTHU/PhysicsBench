# 低耗评卷与回放

[50 题的方案对照和用量](../../统计与复核/降耗验证/降耗方案.md)

## 本地复核

在 PhysicsBench_50题 目录运行。需要 Python 3.10 及以上和 Node.js。这三条命令都使用已有材料，模型调用数为零。

```sh
python3 -B 实验代码/低耗版/replay.py
python3 -B 实验代码/低耗版/test_flow.py
python3 -B 实验代码/复核.py
```

[replay.py](replay.py) 读取匿名映射、原始档码、作答工具事件和响应台账，核对 50 个原始 EDI 和模型分数，更新“统计与复核/降耗验证”中的三个 CSV 和输入分析 JSON。[test_flow.py](test_flow.py) 在临时目录重建匿名包，重放已有评语和档码，测试断点续评、短卷、缺交、平台中断、满分核验、异常拟合及材料隔离。所有附件只作字节比对。

## 新一轮的接入位置

[flow.py](flow.py) 提供分阶段评卷函数，供新实验的主控调用。原始 50 题的调度器、归档与压缩包保持原状。在新实验完成四档独立作答、异常记录与会话审计后，用下列调用替换原来从逐卷双评到汇总分数的步骤。参数 w 是本轮目录的绝对路径，run.batch、audit 使用新实验已配置的隔离运行器和审计函数，run.base 指向 w。不要接着运行原来自动补齐 8 个评委的循环。旧实验的调度脚本依赖当时的会话路径与运行配置。

```python
import flow
for t in ("A", "B"):
    p = w / t
    if not (p / "anon.json").exists():
        flow.prepare(p)
    result = flow.assess(p, run.batch, audit, mode="explore")
    print(t, result["all"], result["jobs"], result["skipped"])
```

- `prepare` 调用原封存流程的匿名打包函数，预先随机打乱两组匿名号，禁止在此步派发模型任务。只在新轮次上生成材料。
- `explore` 对每份有效答卷独立首评。需要正式选题时，同一轮再调用 `mode="joint"`，已有的首评保留，只派发触发的第二评。`select` 与 `wide` 分别对应 169–171 和 168.5–171.5 的固定区间。`full` 按原双评调用全部八场。
- `check_perfect=True` 只对尚未核验的首评满分卷追加第二评，返回 `confirmed_full` 模型序号列表。未做该项核验且没有整题复评时返回空值。序号 0 至 3 对应 Luna、Sol、6 Astra、6.3 Astra。核验标签和 EDI 分开保存。
- 返回结果含 `first`、`all`、`codes`、`jobs`、`skipped` 与 `confirmed_full`。主控将结果存到新实验目录，保留缺交、平台中断、短卷标记。拟合无效的题单独记录。匿名角色编号只有查阅 `anon.json` 后才能对应到答卷。评委无法看到映射、对方得分或补评原因。
- [grade.js](grade.js) 校验原拟合器文件摘要，调用原 `newfit`。补评判定仅访问首评。补评后的 EDI 用实际两评分数的均值计算。未补评的题保留首评。
- 两项输入优化均需独立试验。仅测试评卷侧时传 `pilot=True`，四个模型仍各有独立答卷包。仅测试解题侧时在作答前使用 `flow.solver_prompt(p)` 代替读取原 solver.txt 的那一步，保持原公开目录、模型和推理预算。正式回放采用原提示。新提示的对照试验使用新目录和新会话。
