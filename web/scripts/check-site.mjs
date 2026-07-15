/** 静态检查双场景入口、共享资产路径和固定依赖版本。 */
import { readFile } from "node:fs/promises";

const required = ["index.html", "viewer/index.html", "viewer/app.js", "cesium/index.html", "cesium/app.js", "shared/assets.js"];
for (const path of required) {
  const content = await readFile(new URL(`../${path}`, import.meta.url), "utf8");
  if (!content.trim()) throw new Error(`${path} 为空`);
  if (/\/(assets\/model\.(glb|manifest\.json))/.test(content)) {
    throw new Error(`${path} 使用了域名根路径，无法部署到 GitHub Pages 子路径`);
  }
}
const viewer = await readFile(new URL("../viewer/index.html", import.meta.url), "utf8");
const cesium = await readFile(new URL("../cesium/index.html", import.meta.url), "utf8");
if (!viewer.includes("three@0.169.0") || !cesium.includes("cesium@1.121.0")) {
  throw new Error("Three.js/CesiumJS 必须固定版本");
}
console.log("双场景静态资源检查通过");

