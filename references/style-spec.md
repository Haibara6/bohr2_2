# 样式规范与统一规则（style.json）

本文件是 SKILL.md 第 2 节的展开。`style.json` 是全系列的单一视觉事实源：所有 SVG 的色值、字体、对象画法只能来自这里。它也是评分第二维「风格统一」的机器可检查证据——评审会对比各图是否引用同一份命名色/字体/画法。

## 1. style.json 的结构

模板见 `assets/style.template.json`，字段如下：

```json
{
  "id": "series-style",
  "source": "case | default",
  "palette": {
    "primary": "#1f4e79",
    "secondary": "#2e75b6",
    "accent": "#c55a11",
    "neutral": "#7f7f7f",
    "background": "#ffffff",
    "text": "#1a1a1a",
    "edge": "#595959"
  },
  "fonts": {
    "family": "Arial, \"Noto Sans SC\", sans-serif",
    "sizes": { "title": 20, "label": 13, "annotation": 11, "caption": 10 }
  },
  "objects": {
    "<object_type>": {
      "shape": "rect | circle",
      "rx": 8,
      "stroke_width": 1.5,
      "fill": "secondary",
      "stroke": "primary",
      "icon": "icon-<name>"
    }
  },
  "layout": { "canvas": [1200, 800], "margin": 60, "orientation": "horizontal" },
  "edges": { "stroke": "edge", "width": 1.2, "arrow": "marker-end" }
}
```

约定：

- `palette` 的**值**只能是十六进制色值；`objects[].fill`、`edges.stroke` 引用的是 `palette` 的**键名**，不是裸色值。这样机器能确认"全系列只有一份色板"。
- `objects` 的键必须与输入里的对象类型一一对应；每类对象在全系列只有一种 shape/fill/icon，不得因图而异。
- `fonts.sizes` 至少保留 title/label/annotation/caption 四级，图题用 title、节点文字用 label、注释用 annotation、图注用 caption。

## 2. 如何从输入提取样式

按优先级：

1. **输入显式给色值/字体/画法** → 原样录入 palette/fonts/objects，`source: "case"`，并记下来源字段。
2. **输入给参考图、没给色值** → 从参考图取主色（最多 4-6 个可辨识色），命名 primary/secondary/accent/neutral，录入 palette；字体与画法若参考图可见则照录，否则用默认。`source: "case"` 并注明"色值取自参考图"。
3. **什么都没给** → 用 SKILL.md 2.1 的保守默认，`source: "default"`。

## 3. 统一规则（把"一致"变成可执行项）

1. **色名冻结**：一旦 style.json 写入，所有 SVG 只用 `var(--c-<色名>)` 形式引用，不出现新裸色值。发现某图需要新颜色，先在 style.json 加一条 palette，再引用，而不是就地写色值。
2. **字体冻结**：所有 `<text>` 通过 CSS 类引用 family/size，不写内联 font 样式。标题类名 `title`、节点标签 `label`、注释 `annotation`、图注 `caption` 全系列同名。
3. **对象画法冻结**：同类对象同 shape、同 stroke_width、同 fill、同 icon。新增一张图时，先查 style.json 的 objects，再用同一画法。
4. **素材符号冻结**：一个素材一个 `<symbol id>`，id 全局唯一，跨图复用。symbol 的定义可以放在每张图的 `<defs>`，但内容必须逐字一致（从素材源复制，不做任何就地修改）。
5. **一致性自证**：重绘完成后，用文本工具 grep 各 SVG，确认它们引用的色名集合、字体类名集合一致；把这份检查结果写进 result.json 的 `preserved` 或 `style_consistency` 字段。

## 4. 常见陷阱

- **只在第一张图做样式、后面放飞**：必须每张图都走"写 defs → 引用 style.json"流程。
- **同类对象画法漂移**：同一对象在第一张图是圆、第二张图变矩形。用 objects 表锁定，逐图对表。
- **色值近似但不相等**：`#1f4e79` 与 `#1F4E79`、`#1f4e7a` 机器判为不同。色值必须逐字节一致，统一小写、统一无多余空格。
- **字体中英混用导致 fallback 不一致**：family 用一个明确列表，首项尽量通用（如 Arial），再跟中文字体。
