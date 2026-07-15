/** Three.js 模型检查器：仅呈现 Python 网格与诊断，不在浏览器重建几何。 */
import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";
import { VertexNormalsHelper } from "three/addons/helpers/VertexNormalsHelper.js";
import { assetUrl, loadJson, setStatus, validationStatus } from "../shared/assets.js";

const viewport = document.querySelector("#viewport");
const message = document.querySelector("#message");
const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.outputColorSpace = THREE.SRGBColorSpace;
viewport.prepend(renderer.domElement);

const scene = new THREE.Scene();
const perspective = new THREE.PerspectiveCamera(48, 1, 0.01, 1e7);
const orthographic = new THREE.OrthographicCamera(-10, 10, 10, -10, 0.01, 1e7);
let camera = perspective;
const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.screenSpacePanning = true;
const ambient = new THREE.HemisphereLight(0xddeeff, 0x27303f, 2.3);
const key = new THREE.DirectionalLight(0xffffff, 2.8); key.position.set(1, 2, 3);
scene.add(ambient, key);

const grid = new THREE.GridHelper(100, 20, 0x526077, 0x293140);
grid.rotation.x = Math.PI / 2; // GLB 为 Y-up，网格位于 XZ 平面。
const axes = new THREE.AxesHelper(20);
scene.add(grid, axes);
let modelRoot;
let boundsHelper;
let normalHelpers = [];
let modelMeshes = [];
let structureByName = new Map();
let report;
let modelBox = new THREE.Box3();
const raycaster = new THREE.Raycaster();
const pointer = new THREE.Vector2();

const [manifest, structure, loadedReport] = await Promise.all([
  loadJson("model.manifest.json"), loadJson("model.structure.json"), loadJson("report.json"),
]).catch((error) => {
  message.textContent = error.message; message.classList.add("error"); throw error;
});
report = loadedReport;
setStatus(document.querySelector("#status"), report);
if (validationStatus(report) === "FAIL") {
  document.querySelector("#cesiumLink").title = "网格门禁失败：Cesium 仅用于诊断";
}
structureByName = new Map(structure.primitives.map((item) => [item.primitiveName, item]));
renderReport();

new GLTFLoader().load(assetUrl("model.glb"), (gltf) => {
  modelRoot = gltf.scene;
  scene.add(modelRoot);
  modelRoot.traverse((object) => {
    if (!object.isMesh) return;
    modelMeshes.push(object);
    object.userData.structure = structureByName.get(object.name) || null;
    object.userData.originalMaterial = object.material.clone();
    object.material.side = THREE.FrontSide;
    const edge = new THREE.LineSegments(
      new THREE.EdgesGeometry(object.geometry, 1),
      new THREE.LineBasicMaterial({ color: 0x101820, transparent: true, opacity: .78 }),
    );
    edge.visible = false; edge.name = "__wire_overlay"; object.add(edge);
  });
  modelBox.setFromObject(modelRoot);
  boundsHelper = new THREE.Box3Helper(modelBox, 0x58a6ff); boundsHelper.visible = false;
  scene.add(boundsHelper);
  fitView(); updateDimensions(); applySurfaceFilters();
  message.remove();
}, undefined, (error) => { message.textContent = `GLB 加载失败：${error.message}`; message.classList.add("error"); });

function fitView(direction = new THREE.Vector3(1, 1, 1)) {
  if (!modelRoot) return;
  modelBox.setFromObject(modelRoot);
  const center = modelBox.getCenter(new THREE.Vector3());
  const size = modelBox.getSize(new THREE.Vector3());
  const radius = Math.max(size.length() * .65, 1);
  controls.target.copy(center);
  camera.position.copy(center).add(direction.clone().normalize().multiplyScalar(radius * 2.2));
  perspective.near = Math.max(radius / 10000, .001); perspective.far = radius * 1000;
  orthographic.left = -radius; orthographic.right = radius;
  orthographic.top = radius; orthographic.bottom = -radius;
  orthographic.near = Math.max(radius / 10000, .001); orthographic.far = radius * 1000;
  camera.updateProjectionMatrix(); controls.update();
}

function switchCamera(next) {
  const oldPosition = camera.position.clone();
  camera = next; camera.position.copy(oldPosition); controls.object = camera;
  fitView(camera.position.clone().sub(controls.target)); resize();
}

function setDirection(name) {
  const directions = {
    front: new THREE.Vector3(0, 0, 1), back: new THREE.Vector3(0, 0, -1),
    left: new THREE.Vector3(-1, 0, 0), right: new THREE.Vector3(1, 0, 0),
    top: new THREE.Vector3(0, 1, 0), bottom: new THREE.Vector3(0, -1, 0),
  };
  fitView(directions[name]);
}

function applyDisplayMode() {
  const mode = document.querySelector("#displayMode").value;
  for (const mesh of modelMeshes) {
    mesh.material.wireframe = mode === "wire";
    mesh.children.find((child) => child.name === "__wire_overlay").visible = mode === "combined";
  }
}

function applySurfaceFilters() {
  const enabled = new Set(
    [...document.querySelectorAll("[data-surface]:checked")].map((input) => input.dataset.surface),
  );
  for (const mesh of modelMeshes) {
    mesh.visible = enabled.has(mesh.userData.structure?.surfaceType);
  }
}

function toggleNormals(show) {
  normalHelpers.forEach((helper) => scene.remove(helper)); normalHelpers = [];
  if (!show) return;
  const length = Math.max(modelBox.getSize(new THREE.Vector3()).length() / 80, .1);
  for (const mesh of modelMeshes) {
    const helper = new VertexNormalsHelper(mesh, length, 0x66e0ff); scene.add(helper); normalHelpers.push(helper);
  }
}

function highlightIssues(show) {
  for (const mesh of modelMeshes) {
    const item = mesh.userData.structure;
    const problematic = item?.diagnosticIds?.length || validationStatus(report) === "FAIL";
    mesh.material.emissive?.set(show && problematic ? 0x7a0017 : 0x000000);
    mesh.material.emissiveIntensity = show && problematic ? .8 : 0;
  }
}

function pick(event) {
  const rect = renderer.domElement.getBoundingClientRect();
  pointer.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
  pointer.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;
  raycaster.setFromCamera(pointer, camera);
  const hit = raycaster.intersectObjects(modelMeshes.filter((mesh) => mesh.visible), false)[0];
  if (!hit) return;
  const item = hit.object.userData.structure;
  renderProperties(item, hit.faceIndex);
  for (const mesh of modelMeshes) mesh.material.emissive?.set(0x000000);
  hit.object.material.emissive?.set(0x183f71); hit.object.material.emissiveIntensity = .8;
}

function renderProperties(item, localFace) {
  const properties = document.querySelector("#properties");
  if (!item) { properties.innerHTML = "<dt>构件</dt><dd>structure 中无映射</dd>"; return; }
  const entries = [
    ["Feature", item.featureId], ["Part", item.partIndex], ["Surface", item.surfaceType],
    ["Primitive", item.primitive], ["Triangle", item.triangleStart + localFace],
    ["三角形数", item.triangleCount], ["高度", `${item.height} m`],
    ["基础高程", `${item.baseHeight} m`], ["面积", `${item.area.toFixed(3)} m²`],
    ["源属性", JSON.stringify(item.properties)], ["诊断引用", item.diagnosticIds.join(", ") || "无"],
  ];
  properties.innerHTML = entries.map(([key, value]) => `<dt>${escapeHtml(key)}</dt><dd>${escapeHtml(value)}</dd>`).join("");
}

function renderReport() {
  const q = report.meshQuality; const s = report.stats;
  document.querySelector("#stats").textContent =
    `顶点       ${s.vertices}\n三角形     ${s.triangles}\n边界边     ${s.boundaryEdges}\n` +
    `watertight ${q.watertight}\nnon-manifold ${q.nonManifoldEdges}\n` +
    `退化面     ${q.degenerateTriangles}\n重复面     ${q.duplicateFaces}\n体积       ${q.signedVolume.toFixed(3)} m³`;
  document.querySelector("#diagnostics").textContent = report.diagnostics.length
    ? report.diagnostics.map((item) => `[${item.level}] ${item.featureId ?? "全局"} ${item.code}\n${item.message}`).join("\n\n") : "无诊断；自动网格门禁通过。";
}

function updateDimensions() {
  const size = modelBox.getSize(new THREE.Vector3()); const min = modelBox.min; const max = modelBox.max;
  document.querySelector("#dimensions").textContent =
    `GLB Y-up\nX 东   ${size.x.toFixed(3)} m\nY 上   ${size.y.toFixed(3)} m\nZ 南   ${size.z.toFixed(3)} m\n` +
    `min ${min.toArray().map((v) => v.toFixed(3)).join(", ")}\nmax ${max.toArray().map((v) => v.toFixed(3)).join(", ")}\n` +
    `锚点 ${manifest.anchor.longitude.toFixed(6)}, ${manifest.anchor.latitude.toFixed(6)}`;
}

function resize() {
  const width = viewport.clientWidth; const height = viewport.clientHeight;
  renderer.setSize(width, height, false); perspective.aspect = width / height;
  perspective.updateProjectionMatrix();
  const radius = Math.max(modelBox.getSize(new THREE.Vector3()).length() * .65, 1);
  orthographic.left = -radius * width / height; orthographic.right = radius * width / height;
  orthographic.updateProjectionMatrix();
}

function escapeHtml(value) {
  return String(value).replace(/[&<>"]/g, (character) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", "\"": "&quot;" })[character]);
}

document.querySelector("#resetView").addEventListener("click", () => fitView());
document.querySelector("#perspective").addEventListener("click", () => switchCamera(perspective));
document.querySelector("#orthographic").addEventListener("click", () => switchCamera(orthographic));
document.querySelectorAll("[data-view]").forEach((button) => button.addEventListener("click", () => setDirection(button.dataset.view)));
document.querySelector("#displayMode").addEventListener("change", applyDisplayMode);
document.querySelectorAll("[data-surface]").forEach((input) => input.addEventListener("change", applySurfaceFilters));
document.querySelector("#normals").addEventListener("change", (event) => toggleNormals(event.target.checked));
document.querySelector("#backface").addEventListener("change", (event) => modelMeshes.forEach((mesh) => { mesh.material.side = event.target.checked ? THREE.DoubleSide : THREE.FrontSide; mesh.material.needsUpdate = true; }));
document.querySelector("#grid").addEventListener("change", (event) => { grid.visible = event.target.checked; });
document.querySelector("#axes").addEventListener("change", (event) => { axes.visible = event.target.checked; });
document.querySelector("#bounds").addEventListener("change", (event) => { if (boundsHelper) boundsHelper.visible = event.target.checked; });
document.querySelector("#issues").addEventListener("change", (event) => highlightIssues(event.target.checked));
renderer.domElement.addEventListener("pointerdown", pick);
window.addEventListener("resize", resize); resize();
renderer.setAnimationLoop(() => { controls.update(); renderer.render(scene, camera); });

