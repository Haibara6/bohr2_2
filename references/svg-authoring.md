# SVG 结构与可检查性要求

交付的图稿必须是**可编辑、可被机器检查**的 SVG：文字用 `<text>`、样式用命名 CSS 变量、素材用 `<symbol>`+`<use>`、对象用 `data-*` 属性标注。这样评审能解析 SVG 核对"对象/素材用对、风格统一、内容保留"，而不是只看像素。

## 1. 每张 SVG 的骨架

```xml
<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="800" viewBox="0 0 1200 800">
  <defs>
    <style>
      :root {
        --c-primary: #1f4e79;
        --c-secondary: #2e75b6;
        --c-accent: #c55a11;
        --c-edge: #595959;
        --c-text: #1a1a1a;
        --font-family: Arial, "Noto Sans SC", sans-serif;
      }
      .title   { font-family: var(--font-family); font-size: 20px; font-weight: bold; fill: var(--c-text); }
      .label   { font-family: var(--font-family); font-size: 13px; fill: var(--c-text); }
      .annotation { font-family: var(--font-family); font-size: 11px; fill: var(--c-neutral, #7f7f7f); }
      .caption  { font-family: var(--font-family); font-size: 10px; fill: var(--c-text); }
      .node    { stroke: var(--c-primary); stroke-width: 1.5; }
      .edge    { stroke: var(--c-edge); stroke-width: 1.2; fill: none; }
    </style>
    <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M0,0 L10,5 L0,10 z" fill="var(--c-edge)" />
    </marker>
    <symbol id="icon-membrane" viewBox="0 0 24 24">
      <!-- 素材源内容逐字复制，见 asset-map.json -->
      <path d="M..."/>
    </symbol>
  </defs>

  <!-- 节点示例：data-object 标注类型，data-asset 标注所用素材 -->
  <g class="node" data-object="membrane_cell" data-asset="icon-membrane" transform="translate(100,100)">
    <rect x="0" y="0" width="120" height="60" rx="6" fill="var(--c-secondary)"/>
    <use href="#icon-membrane" x="8" y="8" width="24" height="24"/>
    <text class="label" x="40" y="36">细胞膜</text>
  </g>

  <!-- 边示例：marker-end 引用统一箭头 -->
  <path class="edge" marker-end="url(#arrow)" d="M220,130 L320,130"/>

  <!-- 图题/图注 -->
  <text class="title" x="60" y="40">图 1 某过程示意图</text>
</svg>
```

要点：

- `:root` 的 CSS 变量名与 style.json 的 palette 键一一对应（`primary`→`--c-primary`）。色值只能写在 `:root`，其余地方引用变量。
- 每个节点 `data-object`=对象类型、`data-asset`=素材 symbol id，二者都要与输入/asset-map.json 对应。
- 文字一律 `<text>`，禁止 `<textPath>` 转曲线、禁止把文字转成 `<path>`；评审靠 `<text>` 内容核对"科学内容保留"。
- 布局方向（横向/纵向/环形）由输入决定，重绘不改。

## 2. 素材复用（symbol/use）

- 每个素材一个 `<symbol id="icon-<素材名>">`，内容从素材源**逐字复制**，不就地改色/改形；改色通过 CSS 变量在引用处做（如 `<use>` 外层 `fill`）。
- 同类对象在**不同图里必须引用同一个 symbol id**，这是"素材复用"的直接证据。
- 若素材是位图（PNG 等）且必须复用，把它作为 `<image href="...">` 放进 symbol 引一次；但优先用矢量素材，位图无法被机器检查内部结构，只在无矢量替代时使用。

## 3. 节点与边的数据标注（供机器核对）

- 节点：`data-object="<对象类型>"`、`data-asset="<symbol id>"`；若输入还给了节点语义编号，再加 `data-id="<输入里的编号>"`。
- 边：可选 `data-from="<节点>" data-to="<节点>"` 标注连接关系，方便核对"连接关系保留"。
- 同类对象的所有节点，其 `<g>` 内部结构应一致（同 shape、同 icon、同 class），差异只在 `transform` 位置和 `<text>` 内容。

## 4. 内容保留清单（重绘后逐项核对，写入 result.json）

- 节点数量：重绘 SVG 中 `class="node"` 的 `<g>` 数量 = 输入该图节点数。
- 节点文字：每个 `<text>` 的文本与输入给定标签逐字一致（含大小写、上下标）。
- 布局方向与相对位置：节点相对排布、上下左右关系不颠倒。
- 连接关系：边的数量与 from/to 对应关系与输入一致。
- 图题/图注：文字原样保留。

## 5. PNG 预览

- 文件名与 SVG 同名：`fig1.svg` → `fig1.png`。
- PNG 必须由对应 SVG 转出（同一内容），不得另画一张不一致的位图。
- 转换工具可用时用工具转（保证矢量→位图一致）；不可用时在 result.json 的 `issues` 说明，并保证 SVG 完整。

## 6. 常见陷阱

- **把 SVG 当容器塞 `<image>`**：这样 SVG 里没有可解析的节点/文字，机器无法核对，判为不可编辑。
- **节点文字转 path**：机器读不到文字，内容保留维度失分。
- **颜色写内联属性**：`fill="#1f4e79"` 分散在各处，机器无法证明"同一色板"。统一走 `:root` 变量。
- **symbol 内容每图漂移**：同名 symbol 在不同图内容不同。素材源只复制一次，其余图原样引用。
