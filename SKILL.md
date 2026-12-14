---
name: figure-series-style-unify
description: 科研绘图系列图的素材复用与风格统一。当任务要求把一组科研插图（系列图）中同类对象的画法、图标、配色、字体统一，或新增/替换其中某一张图并沿用已确认的素材与样式规则时使用。输入为图稿/对象说明/可用素材/参考样式（典型为 /input/case.json 与 task.md），产出风格统一的可编辑 SVG 图稿、PNG 预览、可复用素材对应关系与样式配置，以及满足 output_contract 的 result.json。不用于单张无系列关系的孤立插图、纯数据统计图（如 matplotlib 折线图）或从零编造科学内容。
---

# 科研绘图系列图的素材复用与风格统一

把一组科研插图的视觉规则收敛为「一份样式规范 + 一份素材对应关系」，并用它们重绘或增补每张图。核心目标是**风格可被机器检查地统一**：所有图引用同一套命名颜色、字体、对象画法，同一类对象复用同一个素材符号，且原有科学内容（对象/节点数、标签、布局方向、连接关系）不被篡改。

## 0. 全局铁律

1. **先读输入，后动手。** 生成任何图之前，先完整读 `/input/case.json` 与 `/input/task.md`；再读 `environment/resources.yaml`（若存在）探明可用工具（有无 Python/栅格化器/生图模型）。输入给定的对象含义、可用素材、参考样式、必须保留内容，是唯一事实来源。
2. **最终交付文件是唯一被评审的东西，SVG 是矢量事实源。** 生图模型是可选渲染工具之一：它可用于生成 PNG 预览或视觉参考，但无论是否调用、以哪条路径生成，最终交付的可编辑 SVG 都必须满足本 Skill 的可检查不变式（命名色/字体/符号复用/文字为 `<text>`/对象带 `data-*` 标注）。PNG 与 SVG 必须同内容，禁止各画各的。
3. **单一事实源。** 颜色、字体、对象画法只在一个 `style.json` 定义；每张图引用它，不出现某一张图临时改色/换字体。
4. **素材只画一次，处处复用。** 一个素材对应一个 `<symbol>`，全系列用 `<use>` 引用；不把同一对象在不同图重画成不同样子。
5. **内容守恒。** 保留原图对象/节点数量、标签文字、布局方向、连接关系、图题图注；只改画法/图标/配色/字体。输入自相矛盾或缺失时，如实记录到 result.json，不编造。
6. **产出可验证。** 每张图交付可编辑 SVG（文字用 `<text>`，不转 path）与同名 PNG 预览；最终写 `/app/output/result.json`，含 `case_id` 与 input 的 output_contract 要求的所有字段。
7. **诚实。** 运行状态、失败原因、未完成项如实写入 result.json；禁止伪造成绩、日志或未做的检查。

## 1. 读输入，建三张清单 + 保留清单

读 `/input/case.json`（缺失则读 task.md 说明）。字段名可能因案例而异，按语义找键：搜索含义为"对象/节点/实体""素材/图标/资源""图稿/图""样式/配色/字体/参考"的键，常见键名如 `objects/nodes/entities`、`assets/icons/materials/resources`、`figures/diagrams/panels`、`style/palette/fonts/colors`、`reference`、`preserve/keep`。键名没见过也要按语义归类，不跳过。

1. **对象清单**：每个对象/节点的科学含义、对应素材名、在每张图的数量与位置。输入里"某对象必须用某素材""数量 N"是评分第一维硬约束，逐字记录。
2. **素材清单**：素材的三种形态都要识别——(a) 文件（SVG/PNG 路径）；(b) 素材清单/索引（说明哪类对象用哪个素材、素材在哪）；(c) 纯文字描述（无文件，需按描述一致地绘制）。有清单先读清单。
3. **样式清单**：输入的参考配色、字体、线宽、形状、箭头等规则；给参考图没给色值时，从参考图取主色命名，取不到用 2.1 默认并标 `"source": "default"`。
4. **保留清单**：每张图的对象/节点数、标签文字、布局方向、连接关系、图题图注——重绘后逐项核对，写进 result.json。

## 2. 冻结样式规范（style.json）

在工作目录写全系列唯一的 `style.json`（模板 `assets/style.template.json`，细则 `references/style-spec.md`），必含：

- `palette`：命名色 → 十六进制；所有 SVG 只用色名（经 CSS 变量），不出现裸色值。
- `fonts`：family + title/label/annotation/caption 四级字号。
- `objects`：每个对象类型 → `{shape, stroke_width, fill, icon}`。
- `layout`：画布、边距、默认方向。
- `edges`：线型、线宽、箭头。

### 2.1 输入没给全时的保守默认

- 色板：`primary #1f4e79`、`secondary #2e75b6`、`accent #c55a11`、`neutral #7f7f7f`、`background #ffffff`、`text #1a1a1a`、`edge #595959`；需更多色时按色相等距取低饱和色。
- 字体：`Arial, "Noto Sans SC", sans-serif`；标题同 family 加粗。
- 节点：圆角矩形 rx=6、描边 1.5px；同类对象同形状同填充。
- 连线：直线/正交折线，1.2px，`marker-end` 箭头。
- 用默认时在 style.json 标 `"source": "default"`。

### 2.2 把参考样式翻译成规则

参考图/参考样式要提取成可复用规则（"蓝色→primary，圆角矩形→某类节点"），不是整张搬图。写入 style.json 并记录出处。

## 3. 建素材对应关系（asset-map.json）

写 `asset-map.json`（模板 `assets/asset-map.template.json`），逐条记录 `asset → object_type`、`asset → figures/positions/count`、`asset → symbol_id`。这是评分第一维与复用性的直接证据。

## 4. 逐图重绘（SVG 优先，再出 PNG）

所有交付文件统一放到 `/app/output` 下：`style.json`、`asset-map.json`、`result.json` 在顶层，图稿放在 `/app/output/figures/`（如 `figures/fig1.svg`、`figures/fig1.png`）。result.json 里的图稿路径一律相对 `/app/output`。

按 `references/svg-authoring.md` 写每张 SVG，再出同名 PNG。

1. 从保留清单确认本图要保留的内容。
2. 从 asset-map.json 取本图素材 symbol 清单。
3. 写 `<defs>`：共享 `<style>`（引用 style.json 命名色/字体）+ 本图 `<symbol>`。
4. 画对象/节点：`<g class="node" data-object="<类型>" data-asset="<symbol>">`，含形状 + `<use>` 图标 + `<text>` 标签。
5. 画边：`<path>`/`<line>` 带统一箭头，保留连接关系。
6. 写图题/图注为 `<text>`。

**PNG 生成（与 SVG 同内容即可，不限定工具）：**

- 优先：用栅格化工具把 SVG 转成同名 PNG（`fig1.svg`→`fig1.png`）。
- 次选：无栅格化工具时，用生图模型以「严格复述该 SVG 的节点/文字/布局/配色」为提示出 PNG，并把 SVG 作为交付矢量原稿；出图后逐项核对 PNG 与 SVG 一致。
- 两条都不可用时：仍保证 SVG 完整，PNG 缺失在 result.json 如实说明（`status` 降为 `partial`）。

**重绘时禁止**：改对象/节点数量、删标签、文字转曲线、改布局方向、把 SVG 当容器塞 `<image>` 蒙混。

## 5. 增补/替换图（复用流程，评分第四维）

新增或替换一张图时，**先读已冻结的 `style.json` 与 `asset-map.json`**，再画新图：

1. 新图涉及的对象类型，其画法/图标/配色只能取自 style.json 的 `objects` 与 palette，不新建画法。
2. 新图同类对象复用 asset-map.json 里的同一 `symbol_id`。
3. 若新图出现**全新对象类型**，才允许向 style.json 与 asset-map.json 各加一条，并保持与既有 palette/字体一致；然后把新增映射回写，供后续图继续复用。
4. 新图同样走第 4 节的保留清单核对。

## 6. 写 result.json

生成 `/app/output/result.json`（细则 `references/result-json.md`）：

1. 从 `/input/case.json` 读 `output_contract`（或语义等价字段）要求的字段，逐个满足；`case_id` 必填。
2. 无明确契约时至少输出：`case_id`、`status`（success/partial/failed）、`figures`（每张图 SVG/PNG **相对 /app/output 的路径**与状态）、`style_config`、`asset_mapping`、`preserved`（逐图保留核对结果）、`issues`。
3. 字段值来自实际生成文件与真实核对；未生成的文件不写"已生成"。

## 7. 提交前自检（可执行动作，非走形式）

- **对象/素材用对**：grep 各 SVG 的 `data-object`/`data-asset`，确认覆盖输入指定对象与素材、数量一致。
- **风格统一**：grep 各 SVG 引用的色名变量与字体类名，确认集合一致且都来自 style.json；同类对象 `data-object` 相同处 `data-asset` 相同。
- **内容保留**：数各 SVG 中 `class="node"` 的 `<g>` 数量、比对 `<text>` 文字与保留清单、核对连接关系与方向。
- **交付**：`/app/output/result.json` 是合法 JSON 且含 `case_id` 与契约字段；每张图有 SVG、按案例要求有 PNG；style.json 与 asset-map.json 可复用。
- 发现问题就地修，修完重跑自检，通过再结束。

## 8. 异常处理

- **缺样式/缺素材**：用 2.1 默认补齐并标注来源；素材文件缺失时用文字标签替代图标并在 issues 记录，不臆造图形。
- **生图模型失败/不可用**：降级纯 SVG 手绘（仍守 style.json 与 asset-map.json），PNG 用可行方式转；都不行则 result.json 写清并保证 SVG 完整。
- **output_contract 字段不明**：输出保守字段集 + 已确认字段，`status`/`issues` 如实说明"契约缺失/字段为保守推断"。
- **预算紧张（64 次模型请求 / 900 秒）**：先一次性写 style.json 与 asset-map.json，再逐图 SVG 化；SVG 手绘比反复调生图模型更快更可控，不要为每张图反复重试生图。

## 9. 最小示例

输入：`case.json` 要求统一 3 张图，2 类对象（"细胞 membrane_cell"、"药物 drug_mol"），素材 `icons/membrane.svg`、`icons/drug.svg`，保留每张图节点数与标签，参考配色蓝+橙。

1. 读输入 → 对象清单（membrane_cell、drug_mol）、素材清单（membrane.svg→membrane_cell，drug.svg→drug_mol）、样式清单（蓝→primary，橙→accent）、保留清单（每图节点数+标签）。
2. 写 `style.json`：palette 设 primary/accent；objects 给两类对象定 shape/icon。
3. 写 `asset-map.json`：两条映射 + 各自在 3 张图的使用位置与数量。
4. 逐图写 `fig1/2/3.svg`：`<defs>` 共享 `<style>` 与两个 `<symbol>`，节点 `<g data-object=... data-asset=...>` 复用 `<use>`，标签 `<text>`；再转 `fig1/2/3.png`。
5. 写 `result.json`：`case_id`、`figures` 六项、`style_config`、`asset_mapping`、`status: success`、`preserved`、`issues: []`。
6. 执行第 7 节自检，全部通过后结束。

细节：样式规范与默认值见 `references/style-spec.md`，SVG 结构与可检查性见 `references/svg-authoring.md`，result.json 与契约见 `references/result-json.md`。
