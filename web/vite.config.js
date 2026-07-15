/** 双场景多页面构建配置；固定相对 base 以兼容 GitHub Pages 子路径。 */
import { resolve } from "node:path";
import { defineConfig } from "vite";

export default defineConfig({
  base: "./",
  build: {
    rollupOptions: {
      input: {
        home: resolve(import.meta.dirname, "index.html"),
        viewer: resolve(import.meta.dirname, "viewer/index.html"),
        cesium: resolve(import.meta.dirname, "cesium/index.html"),
      },
      external: (id) => id === "three" || id.startsWith("three/addons/"),
    },
  },
});

