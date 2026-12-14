---
name: figure-series-style-unify
description: 科研绘图系列图的素材复用与风格统一。当任务要求把一组科研插图（系列图）中同类对象的画法、图标、配色、字体统一，或新增/替换其中一张图并沿用已确认的素材与样式规则时使用。输入为图稿/对象说明/可用素材/参考样式（典型为 /input/case.json 与 task.md），产出风格统一的可编辑 SVG 图稿、同名 PNG 预览、可复用素材对应关系与样式配置，以及满足 output_contract 的 result.json。不用于单张无系列关系的孤立插图、纯数据统计图（如 matplotlib 折线图）或从零编造科学内容。
---

# 科研绘图系列图的素材复用与风格统一

不要手画图。把每张图写成一个**结构化场景文件**（谁在哪个位置、什么对象、什么标签、连到谁），由同一个渲染脚本产出 SVG 与 PNG。风格统一因此是结构性的，不靠临场发挥：颜色、字体、形状只在 `style.json` 定义一次，全部图共用。

## 0. 铁律

1. **先看输入再动手**：跑 `scripts/inspect_case.py` 摸清 `/input`，再读 `task.md`。输入给定对象、素材、样式与需保留内容，是唯一事实来源。
2. **图由脚本生成，永不为零**：`scripts/render.py` 从场景 JSON 生成 `.svg` 与 `.png`，二者同源、不会漂移；本机没有 matplotlib 时它自动改用纯标准库的 `scripts/svgrender.py` 出 SVG（PNG 尽力用 cairosvg/rsvg 转，转不出则只交 SVG 并如实记 `partial`）。**不要手写 SVG**，也不要让生图模型单独出一张 PNG——那会与 SVG 不一致。
3. **样式单一来源**：`style.json` 的 `palette`/`fonts`/`objects` 是全系列唯一定义，场景文件里只写语义（对象类型、标签、位置），不写颜色和字号。
4. **内容守恒**：节点数、标签文字、布局方向、连接关系、图题图注必须与输入一致。只改画法/配色/字体，不改科学内容；输入缺失或矛盾时如实写进 `issues`。
5. **清单由脚本生成**：`result.json` 用 `scripts/package.py` 从磁盘上真实存在的文件推导，不手写路径、不声明没生成的文件。
6. **诚实**：`status` 与 `issues` 反映真实情况，不伪造检查或分数。

## 1. 十五分钟主线

```bash
cd /app/work
python <SKILL_DIR>/scripts/inspect_case.py --input /input > case-inventory.json   # ① 摸清输入
# ② 写 style.json（见 §2）与 asset-map.json（见 §3）
# ③ 每张图写一个 figures/<fid>.scene.json（见 §4）
python <SKILL_DIR>/scripts/render.py --scenes figures --style style.json \
       --outdir figures --assets /input/assets                              # ④ 出 SVG+PNG
cp style.json /app/output/ && cp asset-map.json /app/output/
cp -r figures /app/output/
python <SKILL_DIR>/scripts/package.py --output /app/output --case /input/case.json \
       --scenes /app/output/figures                                          # ⑤ 生成 result.json
python <SKILL_DIR>/scripts/selfcheck.py --output /app/output \
       --style /app/output/style.json --scenes /app/output/figures          # ⑥ 机械自检
```

`<SKILL_DIR>` 是挂载目录 `/skills/weekly-skill`。②③ 是唯一需要判断的部分，④⑤⑥ 是确定性脚本；④ 会自动选择渲染引擎。自检不过就按 FAIL 行改，改完重跑 ④–⑥。

## 2. style.json

模板 `assets/style.template.json`，细则 `references/style-spec.md`。五个块：

- `palette`：命名色 → `#rrggbb`；全部图只允许出现这里的色值。
- `fonts`：`family` + `sizes`（title/label/annotation/caption）。
- `objects`：对象类型 → `{shape, rx, stroke_width, fill, stroke, icon}`；`fill`/`stroke` 写**色名**，不写色值。
- `layout`：`canvas`、`orientation`。
- `edges`：`stroke`、`width`。

输入给了参考样式就照搬（`"source": "case"`）；只给参考图就从图里取 4–6 个主色命名；什么都没给用 `references/style-spec.md` 的保守默认（`"source": "default"`）。

## 3. asset-map.json

模板 `assets/asset-map.template.json`。每个素材一条：素材文件 → 对象类型 → 用在哪些图、几处、symbol id。渲染时按 `scene.nodes[].asset` 找到素材文件贴到节点上；素材是矢量且本机无转换器时渲染器退化为同色标记，**如实记进 `issues`**，不要凭空画一个图标。

## 4. scene.json（每图一个）

细则 `references/scene-schema.md`。最小结构：

```json
{
  "figure_id": "fig1",
  "title": "图 1 ……",
  "caption": "……",
  "width": 1200, "height": 800,
  "nodes": [
    {"id": "n1", "object": "cell", "label": "细胞膜",
     "x": 0.20, "y": 0.60, "w": 0.18, "h": 0.12, "asset": "icon-cell"}
  ],
  "edges": [{"from": "n1", "to": "n2", "label": "结合"}],
  "annotations": [{"text": "……", "x": 0.5, "y": 0.2}]
}
```

坐标是 0–1 归一化（x 向右、y 向上），`w`/`h` 是节点占画布比例。**每张图的节点、标签、连线必须来自输入**：先把输入的节点逐条抄成 `nodes`，再排位置，不要边画边想。

## 5. 风格统一的实现方式（为什么这样就不会跑偏）

- 颜色只在 `style.json` 的 `palette`，渲染器把色名解析成色值；任何图都不会出现新色值。
- 字体由渲染器按 `fonts.family` 选一个本机可用、尽量含中文的字族，全系列一致；SVG 以 `svg.fonttype="none"` 导出，文字保持 `<text>` 可编辑。
- 同类对象的形状/描边/填充来自 `objects`，同一类型在任何图里画法相同。
- 每个节点在 SVG 里带 `data-object` / `data-asset` / `data-id`，可直接被机器核对"对象与素材是否用对"。

**什么时候用生图模型**：矢量/流程图默认走 `render.py` 确定性渲染（最省、最不易漂移）。当案例明确要求位图质感（照片级渲染、复杂纹理、非流程类插图）时，才把 `style.json`（色板+字体+对象画法）与 `scene.json`（对象、标签、位置、连线）作为**生图模型的提示词约束**喂给它，并要求它逐图按同一 style 出 PNG；此时 SVG 仍由 `render.py` 出，两者共用同一份 scene/style，不会各画各的。判断标准：需要位图质感才用生图模型，其余一律脚本渲染。

## 6. result.json 与证据报告

`scripts/package.py` 生成（细则 `references/result-json.md`）：`case_id`（从 case.json 取）+ 图稿条目（`svg`/`png` 及别名 `svg_path`/`png_path`）+ `style_config` + `asset_mapping` + `preserved`（逐图节点数/标签/方向/连线数，`content_ok` 由内容检查决定）+ `issues`。case 若声明 `output_contract`，其字段名一并输出。`status` 由"每图是否都有 SVG 与 PNG"决定，不是写死的。

`package.py` 同时产出两份**证据报告**，供评审直接核对四个评分维度，并在 result.json 里以 `style_report`/`content_check` 引用：

- `style-report.json`：逐图色值集合、字族、对象类型与出现次数；跨图是否色值一致、字族一致（对应「画法/配色/字体统一」）。
- `content-check.json`：从 case.json 提取声明的对象/标签，逐图核对场景标签与对象是否超出声明集，给出 `content_preserved` 结论（对应「内容完整准确」与「对象/素材用对」）。
- `selfcheck.json`：交付层面的 27 项机械检查（对应「交付符合要求」）。

若 `content-check.json` 的声明集是深扫得到的（case 结构未知），务必先人工核对该集再信其结论；拿不准时在 `issues` 写明。

## 7. 自检（`scripts/selfcheck.py` 必须 PASS）

它逐项检查：result.json 存在且合法、`case_id` 与四个必需字段齐全、每张图 SVG 与 PNG 都存在、SVG 含 `<text>` 与 `data-object`、SVG 色值不超出 palette、跨图文体一致、节点数与场景文件一致。输出 `selfcheck.json` 并以非零码报错。**有 FAIL 就不算完成**；修完重跑。

## 8. 例外与降级

- **没有 matplotlib**：`render.py` 自动改用 `svgrender.py`（纯标准库）出 SVG，不需要手写；PNG 依次尝试 `cairosvg` → `rsvg-convert` → `inkscape`，都不行则只交 SVG，`status` 记 `partial` 并在 `issues` 写明「无 PNG 转换器」。
- **没有中文字体**：渲染器会警告，PNG 中文可能显示为方框；SVG 文本不受影响（字族写在 CSS 里，由查看端解析）。此时在 `issues` 记一条，并优先选含中文的字族（Noto Sans CJK / 思源黑体 / 微软雅黑）。
- **素材是矢量但无转换器**：节点用同色标记代替图标并在 `issues` 记录；不要把 SVG 素材硬塞进 PNG。
- **输入没给 output_contract**：`package.py` 仍输出保守字段集，`issues` 标注"契约缺失"。
- **时间/调用紧张（64 次请求、900 秒）**：先跑通 ①④⑤⑥ 的最小闭环（哪怕图很朴素），再回头补细节。一致性优先于精致度。

## 9. 最小示例

`examples/` 里有可直接运行的文本样例：`case.json`、`style.json`、`asset-map.json`、`figures/fig1.scene.json`、`figures/fig2.scene.json`。把 `examples/` 当工作目录跑一遍 §1 的 ④⑤⑥，可看到两张风格一致、含中文标签、带 `data-object` 标记的 SVG 与 PNG，以及生成出来的 `result.json`。
