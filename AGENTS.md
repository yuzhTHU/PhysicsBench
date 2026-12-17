# 目录约定

1. 根目录尽量保持整洁。如无必要，尽量避免在根目录中新增其它文件或文件夹
2. `data` 目录用于存储数据
3. `notes/YYMMDD*.md` 用于记录想法、尝试、关键实验结果
4. `papers/*.pdf` 用于存储相关文献以供查阅
5. `venv/` 用于 Python 环境


# 本工作区的推理调用规范

执行需要模型的采集、构造、验证、求解和评分时，优先使用无问，其次使用 Intern，最后使用 TokRouter。优先选 DeepSeek。仅在当前服务不可用或缺少所需接口时，才为下一次调用选择后备服务。这里的顺序是本工作区的调用约定。

本批次的题目构造优先使用 TokRouter 的 `gpt-6.1-terra`，后备依次为无问、Intern、TokRouter 的 `gpt-6.2-sol`。验证、求解和评分沿用下表顺序。

| 顺序 | 服务 | OpenAI 兼容 API 地址 | 凭据变量 | 优先模型 |
| --- | --- | --- | --- | --- |
| 1 | 无问 | `https://tsinghua.neogpu.com/maas/v1` | `WUWEN_API_KEY` | `deepseek-v4.1-flash` |
| 2 | Intern | `https://discovery-api.intern-ai.org.cn/v1` | `INTERN_API_KEY` | `deepseek-v4.1-flash-1017` |
| 3 | TokRouter | `https://tokrouter.ai/api/v1` | `TOKROUTER_API_KEY` | `gpt-6.2-sol` |

本机凭据存放在 `~/.api_keys`。调用前只向该次进程提供所选服务的凭据，并设置 `PHYSICS_BENCH_API_BASE`、`PHYSICS_BENCH_MODEL`、`PHYSICS_BENCH_PROVIDER` 以及 `PHYSICS_BENCH_KEY_ENV`。不打印或写入密钥，不使用 Codex 订阅登录作为后备。汇总与 IRT 分析在本地执行。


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
