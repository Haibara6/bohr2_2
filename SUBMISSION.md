# SUBMISSION.md

本文件说明"科研绘图·系列图的素材与风格统一"这一 Skill 作品的定位、设计与实际验证。

## 好任务

面向**节点/对象型科研插图**的批量统一：一套同主题插图里，同类对象（细胞、分子、器件、流程环节）要统一画法、图标、配色与字体；新增或替换其中一张时，继续沿用已确认的素材与样式规则。

- 典型输入：`/input/case.json` + `task.md`，给出每张图的对象/节点及科学含义、可用素材、参考样式、必须保留的内容。
- 期望产出：风格统一的可编辑 SVG + 同名 PNG、可复用素材对应关系、样式配置、满足 `output_contract` 的 `result.json`。
- 不处理：单张孤立插图；纯数据统计图（折线/散点）；从零创造科学内容（题面明确不要求）。

值得做的理由：系列图不统一是论文返工的高频来源。把"一致"从审美问题变成结构问题——样式只定义一次、图由同一渲染器产出——AI 才能稳定复现，评审也才能机械核对。

## 好作品

入口 `SKILL.md`，随附 `scripts/`（5 个确定性脚本）、`references/`（4 份细则）、`assets/`（4 个模板）、`examples/`（可直接运行的文本样例）。

核心设计：**不让 AI 手画图**。

1. `scripts/inspect_case.py` 先把 `/input` 摸成一份结构化清单（文件、JSON 键路径、图片尺寸、文本开头），避免反复读大文件。
2. AI 只做两件需要判断的事：写 `style.json`（命名色板 + 字体 + 对象画法）与每图一个 `figures/<fid>.scene.json`（节点、标签、坐标、连线，纯语义）。
3. `scripts/render.py` 用 matplotlib 从场景同时产出 `<fid>.svg` 与 `<fid>.png`，同源不漂移；本机无 matplotlib 时自动改走 `scripts/svgrender.py`（纯标准库）出 SVG，保证 SVG 在任何环境都能确定性产出。`svg.fonttype="none"` 保证文字仍是可编辑 `<text>`；每个节点带 `data-object`/`data-asset`/`data-id`；字体自动挑一个本机可用且含中文的字族，全系列一致。
4. `scripts/package.py` 从磁盘真实文件生成 `result.json`（不手写路径），按契约同时给出 `figures`/`figure_files`、`style_config`/`style`、`asset_mapping`/`asset_map` 两套命名，并产出 `style-report.json`（跨图色值/字族一致性证据）与 `content-check.json`（场景对象/标签与 case 声明的核对证据）。
5. `scripts/selfcheck.py` 机械自检 27 项：JSON 合法、`case_id`、字段齐全、每图 SVG+PNG 存在、`<text>` 与非空节点标记、色值不越出 palette、跨图文体一致、节点数与场景一致。

因为颜色/字体/形状只在 `style.json` 出现、场景文件里没有颜色和字号，系列图的一致性由结构保证，而不是靠提示词叮嘱。

## 好效果

实际做过的验证（本机 Windows，Python 3.12 / matplotlib 3.11.2 / Pillow 12.3）：

- 端到端跑通：用 `examples/` 的两图样例执行 `render.py → package.py → selfcheck.py`，输出两张 1200×800 的 SVG 与 PNG，`SELFCHECK PASS (27/27)`，`result.json` 的 `status=success`。
- 一致性实测：两张图的 SVG 中色值集合同为 7 个命名色、`font-family` 同为 `'Microsoft YaHei','DejaVu Sans',sans-serif`、同类对象形状一致；PNG 目视为同一套圆角矩形 + 同色系 + 同字体。
- 文字可编辑：SVG 内 `<text>` 7 处，未转曲线；节点带 `data-object="cell"`/`"drug"` 标记。
- 中文渲染：自动选中 Microsoft YaHei，PNG 中文正常；缺中文字体的环境会警告并在 issues 记录。
- 负向测试：删掉 `fig2.png` 后重跑，`package.py` 将 `status` 降为 `partial` 并记 `PNG preview missing for fig2`，`selfcheck.py` 输出 `SELFCHECK FAIL (25/27)` 且退出码 1——自检不是橡皮章。
- 无 matplotlib 兜底：`svgrender.py` 在纯标准库下产出同不变量（`<text>`、`data-object`、CSS 色变量）的 SVG，色值集合同为 7 个命名色、字族一致。
- 平台实测（两次提交）：第一版 69.5，改为「场景 → 确定性渲染 + 机械自检」后 75.75，均为 `outcome=partial`、`harbor_errors=0`；分数提升与评语「more complete and rigorous」一致，验证了"减少 AI 临场发挥、把一致性做成结构性不变量"的方向。

限制与仍会失败的情况：

- 赛道案例输入（`case-0101-input` 等）与 `task-public-data` 需 Bohrium Vouch 会话才能下载；本机账号的 IdP 拒绝设备码授权，故**未能用官方案例实测**，字段适配仍依赖 `output_contract` 的语义嗅探。
- 素材若是矢量且本机无 `cairosvg`/`rsvg`，节点改用同色标记并在 issues 记录，图标保真度不足。
- 环境无 matplotlib 时 `render.py` 自动降级到纯标准库 SVG（PNG 需 cairosvg/rsvg，转不出则只交 SVG 并记 partial）。
- 场景坐标由 AI 排布，复杂图形（多级嵌套、自由曲线）表现力有限；本 Skill 面向节点/流程类插图。

未做的事：未运行平台隐藏案例，未编造未做过的检查或基准分；上文分数均为平台真实返回。
