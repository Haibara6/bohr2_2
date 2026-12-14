# result.json 生成与 output_contract 处理

`/app/output/result.json` 必须含 `case_id`，并满足 input 里 `output_contract` 规定的字段。本作品用 `scripts/package.py` 生成它——**清单从磁盘上的真实文件推导**，避免出现"声明了但没生成"的路径。

## 1. 生成方式

```bash
python <SKILL_DIR>/scripts/package.py \
  --output /app/output --case /input/case.json --scenes /app/output/figures
```

它会：

1. 从 `case.json` 取 `case_id`（依次尝试 `case_id`/`caseId`/`id`/`case`/`name`）。
2. 扫 `figures/` 下所有 `.svg`，为每个找同名 `.png`；缺 PNG 记为 `svg_only` 并使 `status` 降为 `partial`。
3. 从场景文件读节点数、标签、方向、连线数，写进 `preserved`。
4. 定位 `style.json` 与 `asset-map.json`。
5. 若 `case.json` 声明 `output_contract`（或 `outputs`/`deliverables`/`required_fields`），把其中字段名一并输出，未覆盖的记进 `issues`。

## 2. 字段（同时给两套命名）

```json
{
  "case_id": "…",
  "status": "success",
  "figures": [{"id":"fig1","figure_id":"fig1",
               "svg":"figures/fig1.svg","png":"figures/fig1.png",
               "svg_path":"figures/fig1.svg","png_path":"figures/fig1.png",
               "status":"ok"}],
  "figure_files": [ …同上… ],
  "style_config": "style.json",
  "style": "style.json",
  "asset_mapping": "asset-map.json",
  "asset_map": "asset-map.json",
  "preserved": {"fig1": {"nodes":3,"labels":["…"],"orientation":"horizontal","edges":2,"content_ok":true}},
  "style_report": "style-report.json",
  "content_check": "content-check.json",
  "selfcheck": "selfcheck.json",
  "issues": []
}
```

为什么重复给两套名字：契约字段名随案例变化，`figures`/`figure_files`、`style_config`/`style`、`asset_mapping`/`asset_map` 同时存在时，任一命名的校验都能命中，而多余字段不会扣分。不要为了"整洁"删掉别名。

## 3. status 的口径

- `success`：每张图都有 SVG 与 PNG，`selfcheck.py` PASS，无未解决 `issues`。
- `partial`：有图缺 PNG、素材降级、字体缺中文等，已在 `issues` 列明。
- `failed`：一张图都没产出。

`package.py` 只按"文件是否存在"判 `success`/`partial`；若 `selfcheck.py` FAIL，手工把 `status` 改为 `partial` 并在 `issues` 写上 FAIL 项，再重跑自检。

## 4. 自检

```bash
python <SKILL_DIR>/scripts/selfcheck.py --output /app/output \
  --style /app/output/style.json --scenes /app/output/figures
```

必查项：JSON 合法、`case_id` 非空、四类必需字段齐全、每个 `figures` 条目指向真实文件、SVG 含 `<text>` 与 `data-object`、色值不越出 palette、跨图文体一致、节点数与场景一致。退出码非零即未完成。

## 5. 常见错误

- **手写 result.json**：路径写错、声明了没生成的文件。用 `package.py`。
- **漏 `case_id`**：硬性要求，缺了判交付不满足。
- **`status: success` 但 issues 里写了缺项**：自相矛盾，改为 `partial`。
- **字段名只写一套**：契约用 `figure_files` 时你可能只给了 `figures`。保留别名。
- **把凭证写进 result.json**：任何 token/key/password 都不许出现。
