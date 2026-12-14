# result.json 与 output_contract 处理

`/app/output/result.json` 是平台统一约定的结果元数据文件。它必须包含 `case_id`，并满足 input 中 `output_contract` 规定的全部输出字段。本文件说明如何在"契约字段可能随案例变化"的前提下，稳定地产出合法 result.json。

## 1. 读取契约

1. 先读 `/input/case.json`，找 `output_contract`（或语义等价的 `outputs`/`deliverables`/`required_fields`/`expected_outputs`/`输出` 等键）。
2. 契约通常是"字段名 + 类型/说明"的列表。逐个记录：字段名、期望类型、是否必填。
3. 契约里可能要求图稿路径、样式配置路径、素材对应关系路径、状态等字段；按契约给的**确切字段名**输出，不要自作主张改名。

## 2. 输出策略

1. 契约字段全部满足：每个字段值来自实际生成的文件或真实核对结果。
2. `case_id` 必填：取 `/input/case.json` 里的 case id（常见键 `case_id`/`caseId`/`id`/`case`）。读不到就原样填 `case.json` 能定位到本案例的标识，并在 `issues` 说明。
3. 契约字段名能确定就严格用契约名；不能确定时输出保守字段集（见下），并在 `issues` 标注"字段为保守推断"。

## 3. 保守字段集（无明确契约时至少输出这些）

```json
{
  "case_id": "<从输入读取>",
  "status": "success",
  "figures": [
    {"id": "fig1", "svg": "figures/fig1.svg", "png": "figures/fig1.png", "status": "ok"}
  ],
  "style_config": "style.json",
  "asset_mapping": "asset-map.json",
  "preserved": {
    "fig1": {"nodes": 4, "labels_ok": true, "orientation": "horizontal", "edges": 3, "content_ok": true}
  },
  "issues": []
}
```

字段含义：

- `status`：只能取 `success`（全部交付且自检通过）、`partial`（部分交付）、`failed`（无法交付）。真实填写。
- `figures`：每张图一个对象，含 SVG/PNG 的**相对 `/app/output` 的路径**与真实状态。
- `preserved`：逐图记录节点数、标签核对、方向、连接数、内容是否保留，是评分第三维的证据。
- `issues`：空数组表示无问题；有任何失败/限制/不确定，逐条写清，不隐瞒。

## 4. 自检（写完后必须做）

1. `python -m json.tool result.json` 或等价方式确认是合法 JSON。
2. 逐项比对：`case_id` 有值；契约要求的每个字段都在；`figures` 里每个文件路径都能在 `/app/output` 下找到真实文件。
3. `status` 与实际情况一致：有文件缺失却写 `success`，会被判不诚实。

## 5. 常见陷阱

- **漏 `case_id`**：这是硬性要求，缺失直接判交付不满足。
- **写了不存在的文件路径**：`figures` 里的路径必须能对应到实际生成的图稿文件。
- **status 与内容矛盾**：`success` 但 `issues` 列了"PNG 未生成"，应改为 `partial` 并说明。
- **契约字段名写错**：契约要 `figure_files` 却输出 `figures`。有契约就严格用契约名，宁可字段名冗余也不要缺。
- **把凭证写进 result.json**：任何 token/key/password 都不许出现。
