/** Cesium 场景仅执行 ENU 到 ECEF 放置，不重新转换模型或调整 glTF 轴。 */
import { assetUrl, loadJson, setStatus } from "../shared/assets.js";

const C = window.Cesium;
const message = document.querySelector("#message");
if (!C) throw new Error("CesiumJS 固定版本依赖加载失败");
const [manifest, report] = await Promise.all([
  loadJson("model.manifest.json"), loadJson("report.json"),
]).catch((error) => { message.textContent = error.message; message.classList.add("error"); throw error; });
setStatus(document.querySelector("#status"), report);

const viewer = new C.Viewer("cesiumContainer", {
  animation: false, timeline: false, geocoder: false, homeButton: false,
  sceneModePicker: false, navigationHelpButton: false, baseLayerPicker: false,
  baseLayer: false, terrainProvider: new C.EllipsoidTerrainProvider(),
});
viewer.scene.globe.baseColor = C.Color.fromCssColorString("#17202c");
viewer.scene.skyAtmosphere.show = true;

const anchor = manifest.anchor;
const anchorPosition = C.Cartesian3.fromDegrees(anchor.longitude, anchor.latitude, anchor.height);
const modelMatrix = C.Transforms.eastNorthUpToFixedFrame(anchorPosition);
const model = viewer.scene.primitives.add(await C.Model.fromGltfAsync({
  url: assetUrl("model.glb"), modelMatrix, minimumPixelSize: 24, maximumScale: 20000,
}));
model.backFaceCulling = true;

const local = manifest.bounds.local;
const dimensions = C.Cartesian3.fromElements(
  local.max[0] - local.min[0], local.max[1] - local.min[1], local.max[2] - local.min[2],
);
const radius = Math.max(C.Cartesian3.magnitude(dimensions) * .65, 20);
const boundingSphere = new C.BoundingSphere(anchorPosition, radius);
const axes = viewer.scene.primitives.add(new C.DebugModelMatrixPrimitive({ modelMatrix, length: radius, width: 3 }));
const points = viewer.scene.primitives.add(new C.PointPrimitiveCollection());
points.add({ position: anchorPosition, pixelSize: 10, color: C.Color.YELLOW, outlineColor: C.Color.BLACK, outlineWidth: 2 });
const wgs = manifest.bounds.wgs84;
const boundsEntity = viewer.entities.add({
  rectangle: {
    coordinates: C.Rectangle.fromDegrees(wgs.min[0], wgs.min[1], wgs.max[0], wgs.max[1]),
    material: C.Color.CYAN.withAlpha(.10), outline: true, outlineColor: C.Color.CYAN, height: anchor.height,
  },
});

function flyToModel() {
  viewer.camera.flyToBoundingSphere(boundingSphere, {
    duration: 1.2,
    offset: new C.HeadingPitchRange(C.Math.toRadians(35), C.Math.toRadians(-38), radius * 2.4),
  });
}

document.querySelector("#geo").textContent =
  `经度 ${anchor.longitude.toFixed(8)}°\n纬度 ${anchor.latitude.toFixed(8)}°\n锚点高程 ${anchor.height.toFixed(3)} m\n` +
  `东西跨度 ${dimensions.x.toFixed(3)} m\n南北跨度 ${dimensions.y.toFixed(3)} m\n高度 ${dimensions.z.toFixed(3)} m`;
document.querySelector("#report").textContent =
  `状态 ${report.status}\n要素 ${report.stats.featuresRead}\n部件 ${report.stats.polygonParts}\n` +
  `三角形 ${report.stats.triangles}\nwatertight ${report.meshQuality.watertight}\n` +
  `警告 ${report.diagnostics.filter((item) => item.level === "warning").length}`;
document.querySelector("#fly").addEventListener("click", flyToModel);
document.querySelector("#modelVisible").addEventListener("change", (event) => { model.show = event.target.checked; });
document.querySelector("#backface").addEventListener("change", (event) => { model.backFaceCulling = !event.target.checked; });
document.querySelector("#enuAxes").addEventListener("change", (event) => { axes.show = event.target.checked; });
document.querySelector("#geoBounds").addEventListener("change", (event) => { boundsEntity.show = event.target.checked; });
document.querySelector("#opacity").addEventListener("input", (event) => {
  const alpha = Number(event.target.value); model.color = C.Color.WHITE.withAlpha(alpha);
  model.colorBlendMode = C.ColorBlendMode.MIX; model.colorBlendAmount = 0;
});
message.remove(); flyToModel();

