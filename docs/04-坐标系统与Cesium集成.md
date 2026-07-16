# 坐标系统与 Cesium 集成

## 1. 坐标原则

几何算法不能直接在经纬度角度上运行。新流水线建立三个层次：

1. `source CRS`：来自 `.prj` 或用户 `--source-crs`；
2. `WGS84`：用于计算 Cesium 地理锚点与地理包围盒；
3. `local metric CRS`：以数据中心为原点的局部米制投影，用于剖分和建模。

对于小到中等范围建筑数据，默认以数据地理中心建立局部 Azimuthal Equidistant 投影。若输入本身是适合该区域的米制投影，可先转换到统一局部系，保证 manifest 和轴语义一致。

## 2. 锚点

锚点默认取所有有效 polygon 的 WGS84 包围盒中心：

```json
{
  "longitude": 106.5128,
  "latitude": 29.5276,
  "height": 0.0
}
```

可通过 CLI 覆盖。锚点不是几何 centroid 的隐式副产品，而是公开、可复现的转换参数。

## 3. 轴约定

内部地理局部系：

- `E`：东，米；
- `N`：北，米；
- `U`：上，米。

内部 MeshData 和 OBJ 采用 Z-up 的 ENU 右手系：

- `X = E`；
- `Y = N`；
- `Z = U`。

GLB 遵循 glTF 的 Y-up 右手系，并由导出器执行固定旋转：

- `X = E`；
- `Y = U`；
- `Z = -N`。

这样 OBJ 保持通用 Z-up，GLB 符合 glTF 规范；项目模型查看器按 GLB 的 Y-up 显示，Cesium 将 glTF 从 Y-up 转到运行时 Z-up 后得到 `(E,N,U)`，再由 ENU model matrix 放到地球。两种资产的轴约定必须分别写入 manifest，并由自动化轴向样本验证。

## 4. Cesium 加载流程

预览页面执行：

1. 读取 `model.manifest.json`；
2. 从 anchor 生成 `Cartesian3.fromDegrees(longitude, latitude, height)`；
3. 使用 `Transforms.eastNorthUpToFixedFrame` 生成 model matrix；
4. 使用 Cesium `Model.fromGltfAsync` 加载相对路径的 GLB；
5. 应用 model matrix，加入 scene；
6. 根据本地包围盒设置相机，不依赖手写 zoom 数值；
7. 显示锚点、局部轴和包围盒调试开关。

这里不额外给 GLB 叠加第二次手工 90° 旋转。轴转换由 GLB 导出和 Cesium 的 glTF 运行时约定共同完成，预览端只负责地理 ENU→ECEF 的 model matrix。

OBJ 不由 Cesium 直接加载。OBJ 是编辑器与结构验收产物，GLB 是 Cesium 运行产物；两者必须来自同一 mesh。

## 5. 双场景站点中的 Cesium 页面

```text
dist/site/
├─ index.html                 # 双场景入口
├─ assets/
│  ├─ model.glb
│  ├─ model.manifest.json
│  ├─ model.structure.json
│  └─ report.json
├─ viewer/index.html          # 场景一：模型结构查看器
└─ cesium/index.html          # 场景二：Cesium 地理查看器
```

开发时可由 CLI 启动站点；正式入口是项目部署的 Web 页面和 GitHub Pages：

```bash
shp2model serve dist/site --open
```

首页默认引导先打开 `/viewer/`，结构确认后再进入 `/cesium/`。Cesium 页面不是唯一预览页。

## 6. Cesium 验收项

- 模型出现在 manifest 指定经纬度，而不是地心、零点或镜像位置；
- 东西、南北方向不颠倒；
- 高度单位是米，建筑不横躺；
- 相机能自动飞到模型；
- 关闭双面渲染后顶面和外墙仍可见；
- 网络面板中 GLB/manifest 均为 200，无 MIME/CORS 错误；
- GitHub Pages 子路径下相对 URL 正确；
- 无 Cesium ion token 时仍能在椭球底图/基础场景完成模型验收。

## 7. 大范围数据边界

单一局部锚点适合建筑群样例和中小区域。若局部跨度导致投影误差超过配置阈值，转换器应警告。大范围、多城市或海量数据后续进入 3D Tiles 分块方案，而不是继续扩大单个 GLB。

## 8. 规范依据

- [Khronos glTF 2.0 坐标与单位规范](https://registry.khronos.org/glTF/specs/2.0/glTF-2.0.html#coordinate-system-and-units)：glTF 为右手系、Y-up、米制。
- [Cesium Model API](https://cesium.com/learn/cesiumjs/ref-doc/Model.html)：`Model.fromGltfAsync` 支持 GLB 和 `modelMatrix`。
- [Cesium 3D Tiles glTF 轴变换规范](https://github.com/CesiumGS/3d-tiles/blob/main/specification/README.adoc#gltf-transforms)：说明 Y-up→Z-up 的运行时旋转顺序。
