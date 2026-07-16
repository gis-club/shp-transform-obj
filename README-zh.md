# shp2model

[English](README.md) · [架构与完整实施规格](docs/README.md)

`shp2model` 是一条支持真实 CRS、可测试、可复现的 Shapefile 三维建模流水线。一次转换会同时生成 OBJ/MTL、GLB、可复现元数据、网格诊断、源要素结构映射，以及可直接部署的“双场景”Web 站点。

本仓库已经完全替换旧的脚本链路：不会把屋顶剖分内部边拉成墙，不会把任意投影坐标误当经纬度，也不再依赖仓库中的 Windows 专用 Aspose wheel。

## 完整交付物

以 `dist/building` 为输出目录时，成功转换会生成：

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

- OBJ 使用局部 East-North-Up、Z-up 坐标。
- GLB 使用 glTF 右手系 `(东, 上, 南)`。
- `model.manifest.json` 记录源 CRS、WGS84 锚点、轴、包围盒、资产和统计。
- `model.structure.json` 把命名 GLB primitive 与三角形区间映射回 source feature、polygon part 和 `roof/wall/hole-wall/base` 表面类型。
- `report.json` 记录参数、运行时与依赖版本、修复/跳过、诊断、阶段耗时和网格质量门禁。
- `/viewer/` 是项目模型结构检查器；`/cesium/` 使用同一 GLB 验证地理加载。

## 几何正确性保证

几何核心完整支持 Polygon、MultiPolygon、凹多边形、多孔洞、混合环方向、重复闭合点、相邻短重复边和受控无效几何修复。Mapbox Earcut 接收明确的 ring end offsets；每次剖分都会检查索引、三角形面积、多边形覆盖、总面积和重叠。

拉伸阶段遵守以下不变量：

- 顶面法线朝上，底面反转绕序并朝下；
- 墙面只来自外环和内环边界；
- 每条边界边恰好生成两个墙三角形；
- 孔洞内墙法向朝向开口；
- OBJ 与 GLB 来自同一份拓扑和索引；
- 闭合模型必须 watertight、绕序一致、有限、无退化面、无重复面且有向体积为正。

## 坐标系统

源 CRS 来自 `.prj` 或显式 `--source-crs`。PyProj 先获得公开的 WGS84 锚点和地理范围，再建立以锚点为中心的局部 Azimuthal Equidistant 米制投影。所有剖分与建模都在局部米制平面中运行，不直接在经纬度角度上计算。

```text
source CRS → WGS84 锚点/范围 → 局部 AEQD 东/北米制坐标
```

内部和 OBJ 使用 `(E, N, U)`；GLB 导出器只执行固定刚体映射 `(E, N, U) → (E, U, -N)`。Cesium 根据 manifest anchor 生成 `eastNorthUpToFixedFrame`，页面不会再叠加第二次手工 90° 旋转。

## 安装

要求 Python 3.10 或更高版本。

```bash
python -m pip install .
```

开发与完整验证：

```bash
python -m pip install ".[dev]"
```

生产依赖全部来自 PyPI 且跨平台：GeoPandas/Pyogrio、Shapely、PyProj、NumPy、Mapbox Earcut 和 Trimesh。

## CLI 使用

只读检查字段、CRS、几何类型、有效性与范围：

```bash
shp2model inspect examples/building/building.shp
```

生成完整产物：

```bash
shp2model convert examples/building/building.shp --output dist/building --default-height 12
```

从属性读取建筑高度和基础高程：

```bash
shp2model convert input.shp --output dist/city --height-field HEIGHT --base-field BASE --default-height 10 --default-base 0 --height-scale 1 --invalid-geometry repair --on-feature-error fail
```

PowerShell 使用同样的单行命令。主要选项：

- `--formats obj,glb`：输出一种或两种格式，默认两者都输出；
- `--height-field` / `--default-height`：拉伸高度，必须是有限正数；
- `--base-field` / `--default-base`：相对基础高程；
- `--height-scale`：把源高度单位缩放到米；
- `--source-crs`：`.prj` 缺失或需要强制覆盖时使用；
- `--anchor lon,lat,height`：固定、可复现的地理锚点；
- `--invalid-geometry strict|repair|skip`：无效几何策略；
- `--on-feature-error fail|skip`：单要素错误策略；
- `--metadata-field FIELD`：可重复传入，限制 structure 暴露的源属性；
- `--overwrite`：明确允许替换已有输出目录；
- `--no-base`：生成开放网格，此时不要求 watertight；
- `--no-site`：只生成模型资产，不组装双场景站点。

转换器先在输出目录同级的临时目录完成全部工作。只有所有要求的格式、JSON 和站点组装都成功后，才会替换最终输出，因此失败任务不会留下被误判为成功的半成品。

独立重新加载并验证已导出的 GLB：

```bash
shp2model validate dist/building/model.glb --manifest dist/building/model.manifest.json
```

本地启动双场景站点：

```bash
shp2model serve dist/building/site --open
```

退出码固定：`0` 成功、`2` CLI/配置、`3` 输入/CRS、`4` 几何/网格、`5` 导出、`6` 预览服务。

## 场景一：模型结构查看器

`/viewer/` 是项目自带的轻量诊断工作台，不是建模编辑器。它包含：

- 轨道旋转、平移、缩放、自动适配、透视/正交相机和六方向视图；
- 实体、线框、实体+线框、法线、背面、网格、坐标轴和包围盒开关；
- 屋顶、外墙、孔洞内墙、底面的独立显隐；
- 点击三角形回溯 source feature、part、primitive、surface type、高度、面积、属性和诊断；
- 与 Python report 对照顶点/三角形、watertight、non-manifold、退化面、重复面和体积；
- 问题构件高亮，以及明确的 PASS/WARNING/FAIL 发布状态。

浏览器不会重新剖分或修复模型，只呈现 Python 生成的真实结果。

## 场景二：Cesium 地理查看器

`/cesium/` 加载与场景一完全相同的 `model.glb`，从 `model.manifest.json` 建立 ENU model matrix，自动飞到模型范围，并提供锚点、ENU 轴、WGS84 bounds、模型显隐、透明度和背面开关。默认使用椭球场景，无需 Cesium ion token。

## 测试与本地门禁

```bash
python -m ruff check src tests
python -m mypy src/shp2model
python -m pytest -q
cd web
npm ci
npm audit
npm run check
npm run build
```

测试覆盖单元、性质、集成和回归方向，包括凹多边形、孔洞、MultiPolygon、环方向、修复、墙面数量、坐标轴、高度字段、输出协议、GLB 重新加载和可部署站点组装。

## GitHub 自动化

- `CI`：在 Ubuntu/Windows、Python 3.10/3.12 上运行 Ruff、严格 Mypy、Pytest、样例转换、导出后 GLB 验证，并运行 npm audit、路由检查和 Vite 构建；
- `Build sample artifact`：PR 中检查并转换仓库样例，把网格统计写入 Job Summary，上传完整模型与双场景站点；
- `Deploy Pages`：主分支在干净 runner 重新构建，测试和网格门禁通过后，使用最小 Pages/OIDC 权限同时发布两个场景。

生成的模型二进制只作为 CI artifact，不再写入 Git 历史。

## 仓库结构

```text
src/shp2model/     Python 包与 CLI
web/               Vite 多页面模型/Cesium 查看器
tests/             单元、性质、集成与回归 fixture
examples/building/ 完整样例 Shapefile sidecar
docs/              架构与实施规格
.github/workflows/ CI、样例 artifact 与 Pages
```

## 从旧版本迁移

旧的 `main.py`、`shp2obj.py`、坐标/旋转/法线后处理脚本、只能肉眼观察的测试、根目录生成物和 Aspose 私有 wheel 均已删除。请改用 `shp2model convert`。旧 `building.txt` 的中心数组缺少 CRS、轴和单位，必须改为读取 `model.manifest.json` 的 anchor。

## 首版范围边界

当前完整首版不包含纹理、真实屋顶、DEM 采样、浏览器上传 SHP、LOD 或 3D Tiles。单一局部坐标跨度超过阈值时会产生警告；跨城市或超大数据应进入后续 3D Tiles 分块方案，而不是继续扩大单个 GLB。

## 许可证

MIT，详见 [LICENSE](LICENSE)。
