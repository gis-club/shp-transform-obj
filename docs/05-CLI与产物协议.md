# CLI 与产物协议

## 1. 命令设计

包安装后提供 `shp2model`：

```bash
shp2model convert data/building.shp --output dist/building \
  --default-height 12 --formats obj,glb

shp2model validate dist/building/model.glb \
  --manifest dist/building/model.manifest.json

shp2model serve dist/building/site --open

shp2model inspect data/building.shp
```

Windows PowerShell 文档提供等价单行命令，避免反斜杠续行造成复制失败。

## 2. `convert`

主要参数：

- `INPUT`：`.shp` 路径；
- `--output`：独立输出目录；
- `--formats obj,glb`：至少一个格式；
- `--height-field` / `--default-height`；
- `--base-field` / `--default-base`；
- `--source-crs`：仅在 `.prj` 缺失或强制覆盖时使用；
- `--anchor lon,lat,height`：可选固定锚点；
- `--invalid-geometry strict|repair|skip`；
- `--on-feature-error fail|skip`；
- `--overwrite`；
- `--log-level`；
- `--no-site`：只生成模型资产，不组装项目双场景站点。

默认行为应安全：不覆盖已有目录、CRS 缺失时报错、无高度字段时使用明确默认值。

## 3. `inspect`

只读检查并输出：

- CRS、编码、字段名与推断类型；
- geometry 类型与数量；
- 空/无效几何数量；
- WGS84 包围盒；
- 可作为高度字段的候选列；
- 预计处理策略，不生成模型。

GitHub Actions 在转换前运行 inspect，并把结果写入 job summary。

## 4. 输出目录协议

```text
dist/building/
├─ model.obj
├─ model.mtl
├─ model.glb
├─ model.manifest.json
├─ model.structure.json
├─ report.json
└─ site/
   ├─ index.html
   ├─ assets/
   │  ├─ model.glb
   │  ├─ model.manifest.json
   │  ├─ model.structure.json
   │  └─ report.json
   ├─ viewer/index.html
   └─ cesium/index.html
```

文件名固定，业务名称体现在输出目录，简化两个查看器、CI 和 artifact 查找。

## 5. Manifest 最小结构

```json
{
  "schemaVersion": 1,
  "generator": {"name": "shp2model", "version": "0.1.0"},
  "source": {"file": "building.shp", "crs": "EPSG:4326"},
  "anchor": {"longitude": 106.5128, "latitude": 29.5276, "height": 0.0},
  "axes": {
    "internal": {"x": "east", "y": "north", "z": "up"},
    "obj": {"x": "east", "y": "north", "z": "up"},
    "glb": {"x": "east", "y": "up", "z": "south"},
    "unit": "meter"
  },
  "assets": {
    "obj": "model.obj",
    "glb": "model.glb",
    "structure": "model.structure.json"
  },
  "bounds": {"local": {}, "wgs84": {}},
  "stats": {
    "featuresRead": 0,
    "polygonParts": 0,
    "vertices": 0,
    "triangles": 0,
    "skipped": 0
  }
}
```

Manifest 只记录可复现加载所需信息；详细诊断进入 report。

## 6. Report 规范

`report.json` 至少包含：

- 命令参数的去敏副本；
- 运行时和依赖版本；
- 输入/输出摘要；
- 每类修复与跳过数量；
- 带 feature id 的 diagnostics；
- 面积误差、退化面、watertight、法向一致性统计；
- 总耗时及各阶段耗时；
- `success/warnings/failure` 状态。

## 7. 退出码

- `0`：成功，可有已记录警告；
- `2`：CLI 参数错误；
- `3`：输入/CRS 错误；
- `4`：几何或网格验证失败；
- `5`：导出失败；
- `6`：预览服务启动失败。

CI 不解析人类日志判断成功，直接使用退出码和 report 状态。
