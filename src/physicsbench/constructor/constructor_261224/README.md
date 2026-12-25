# PhysicsBench V2 · 2026-12-21

主控直接阅读[当时的请求](1221/records/L4734_当时的运行请求.txt)和请求引用的[原方案](1221/records/L4727_当时提出的方案.md)，对照[主会话原始操作](1221/records/main.md)、[交接原文](1221/records/L5943_nstate.txt)和[独立会话反馈](1221/records/reviews/)，使用原代码自主构造。方案与实际操作有出入时，以执行记录为准。

本批范围按当前请求。主控根据论文、独立复算和盲读盲解反馈决定拟题、追问、修改或舍弃。无需凑题。旧题面、答案、题号、评分和取舍均属于历史记录。盲读、盲解和初测会话只接收各自的公开材料。

## 会话原代码

以下片段按原日志行号标记，在主会话中取用，依赖当时的 `store`、`load`、`text`、`tools` 和会话状态。

[选文与正文读取](1221/reading.js) · [共享材料](1221/shared.js) · [复算](1221/calculation.js) · [量表检查](1221/cases.js) · [闭卷说明](1221/exam.txt) · [五维量表](1221/grading.txt) · [计分与拟合](1221/grading.js) · [复测选题](1221/selection.js)

## 当时的执行记录

- [主控进度](1221/records/progress.md) · [原评估文档](1221/records/L6311_当时查阅的评估文档.md) · [最终报告](1221/records/original_report.md)
- [上轮排重列表](1221/records/L6311_ids100.json) · [理论和计算题源](1221/records/source_67.csv) · [原文定位](1221/records/source_reading.json) · [逐题计算](1221/records/calculations/) · [计算数据](1221/records/inputs.json)
- [角色与模型](1221/agents_44.csv) · [会话时间线](1221/records/agent_events.csv) · [工具输入](1221/records/agent_calls/) · [会话回复](1221/records/agent_outputs.jsonl) · [试卷分发记录](1221/records/deliveries.json)

主会话记录按原顺序收录 131 次 `functions.exec` 输入。L5943 的临时共享内存名已隐去，子会话工具输入沿用归档脱敏。子会话初始指令和实验论文清单未完整恢复。原代码保留当时的本机路径、批次变量和每组 13 题的录入条件。
