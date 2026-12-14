# 手工 SVG 规范（兜底中的兜底）

首选 `scripts/render.py`（matplotlib 或自动降级到 `scripts/svgrender.py` 纯标准库渲染）。`svgrender.py` 已经能在无任何第三方库时确定性产出合规 SVG，因此**几乎不需要手写 SVG**。仅当脚本不可用、又必须临时应急时，才按本文件手写。手写时仍要满足同样的可检查性要求，否则机器核对会判为不可编辑。

## 1. 骨架

```xml
<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="800" viewBox="0 0 1200 800">
  <defs>
    <style>
      :root { --c-primary:#1f4e79; --c-secondary:#dbe5f1; --c-accent:#c55a11;
              --c-edge:#595959; --c-text:#1a1a1a; --c-neutral:#7f7f7f; }
      .title { font-family: "Noto Sans SC", Arial, sans-serif; font-size: 20px; font-weight: bold; fill: var(--c-text); }
      .label { font-family: "Noto Sans SC", Arial, sans-serif; font-size: 13px; fill: var(--c-text); }
      .caption { font-family: "Noto Sans SC", Arial, sans-serif; font-size: 10px; fill: var(--c-neutral); }
      .edge { stroke: var(--c-edge); stroke-width: 1.2; fill: none; }
    </style>
    <marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5"
            markerWidth="6" markerHeight="6" orient="auto-start-reverse">
      <path d="M0,0 L10,5 L0,10 z" fill="var(--c-edge)"/>
    </marker>
  </defs>

  <g id="node-0" data-object="cell" data-asset="icon-cell" data-id="n1"
     transform="translate(240,480)">
    <rect x="-108" y="-48" width="216" height="96" rx="10"
          fill="var(--c-secondary)" stroke="var(--c-primary)" stroke-width="1.5"/>
    <text class="label" x="0" y="6" text-anchor="middle">细胞膜</text>
  </g>

  <path class="edge" marker-end="url(#arrow)" d="M350,480 L490,480"/>
  <text class="title" x="24" y="40">图 1 药物跨膜转运示意</text>
</svg>
```

## 2. 硬性要求

1. 文字一律 `<text>`，禁止转成 `<path>`（否则"内容保留"无法核对）。
2. 色值只写在 `:root` 的 CSS 变量里，元素上用 `var(--c-*)`；不要满篇裸 `#rrggbb`。
3. 每个节点一个 `<g id="node-i" data-object="…" data-asset="…">`，`id` 连续、从 0 开始。
4. 字体只通过类（`.title`/`.label`/`.caption`）设置，全系列类名与字族一致。
5. 连线统一 `class="edge"` 并 `marker-end` 指向同一条箭头定义。
6. 不要把整张位图塞进 `<image>` 充当"图"。

## 3. PNG 从 SVG 转出

```bash
python -c "import cairosvg,sys; cairosvg.svg2png(url=sys.argv[1], write_to=sys.argv[2])" fig1.svg fig1.png
# 或：rsvg-convert -o fig1.png fig1.svg
# 或：inkscape fig1.svg --export-type=png --export-filename=fig1.png
```

三种都不可用时，用同一份场景数据另画 PNG（Pillow），**只允许作为最后手段**，并在 `issues` 记明"PNG 由独立绘制产生，可能与 SVG 存在细微差异"。

## 4. 自检

手写完成后同样要跑 `scripts/selfcheck.py`：它检查 `<text>`、`data-object`、色值是否越界、跨图文体是否一致、节点数与场景是否匹配。不 PASS 就改。
