# GitHub 自动化与 Pages

## 1. “直接在 GitHub 上运行”的定义

GitHub 仓库通过 Actions 在云端运行真正的 Python 转换器：安装包、读取仓库中的样例 Shapefile、生成 OBJ/GLB、验证网格并上传构建产物。项目模型查看器和 Cesium 查看器一起发布到 GitHub Pages。

GitHub Pages 本身不运行 Python 服务，因此职责分为：

- Actions：执行 Python；
- Artifacts：保存 OBJ、GLB、manifest 和 report；
- Pages：在线运行项目内置的两个查看场景；
- Job Summary：展示转换统计和 Pages 链接。

## 2. 工作流

### `ci.yml`

触发：push、pull_request。

步骤：

1. checkout；
2. 设置受支持的 Python；
3. 安装项目与测试依赖；
4. Ruff/Mypy；
5. Pytest；
6. 对最小 fixture 执行 CLI smoke test。

### `build-sample.yml`

触发：pull_request、workflow_dispatch。

步骤：

1. `shp2model inspect examples/building/building.shp`；
2. `shp2model convert ... --formats obj,glb`；
3. `shp2model validate ...`；
4. 将 report 摘要写入 GitHub job summary；
5. 上传整个 `dist/building` artifact。

手动运行首版只接受已经提交在仓库内的输入路径，防止 workflow 参数读取任意 runner 文件。后续如需用户上传数据，使用 workflow artifact 或 release 流程另行设计。

### `pages.yml`

触发：主分支样例构建成功、手动运行。

步骤：

1. 重新在干净 runner 转换官方样例；
2. 执行所有 mesh gate；
3. 组装 `dist/building/site`，其中包含 `/viewer/` 和 `/cesium/`；
4. 上传 Pages artifact；
5. 部署 GitHub Pages environment。

不直接发布 PR 提供的未校验二进制。

## 3. GitHub Pages 子路径

所有资源使用相对 URL，例如 `./model.glb` 和 `./model.manifest.json`。禁止假设站点位于域名根路径，因为项目 Pages 通常部署在 `/<repository>/`。

WebGL/Cesium 静态依赖有两种策略：

- 首版：固定版本 CDN，减少仓库体积；
- 可复现增强：构建时复制固定版本 Cesium 静态资源。

具体版本在实现时锁定并由 Dependabot 或人工 PR 更新，不使用无版本的 `latest` URL。

## 4. 权限与安全

- CI 默认只读仓库内容；
- Pages deployment job 单独授予 Pages/ID token 必要权限；
- fork PR 不接触 deployment secrets；
- 示例预览不要求 Cesium ion token；
- 若未来启用 token，只使用 GitHub Environment secret，不写入 JS、manifest 或 artifact；
- 对输入文件大小、要素数量和运行时间设置上限，防止手动 workflow 滥用 runner。

## 5. Artifact 策略

PR 构建上传：

- OBJ/MTL：标准交换产物；
- GLB：供通用查看器检查；
- manifest/report：供定位问题；
- site：项目内置的完整双场景站点。

默认设置有限保留期，不把每次生成的二进制提交回仓库。官方小型回归 fixture 可保留，生成产物通过 CI 重建。

## 6. Actions 验收

- 新 clone 无本地 wheel 也能成功安装；
- Ubuntu runner 为主门禁，Windows runner 验证跨平台；
- 缓存失效后仍能完整构建；
- 失败 feature id 和阶段在 summary 中可见；
- artifact 解压后包含两个可部署的场景；
- Pages 部署后 `/viewer/` 和 `/cesium/` 都能在仓库子路径加载同一模型；
- workflow 文件固定第三方 action 的主版本或提交 SHA，并定期升级。

## 7. GitHub 配置依据

GitHub 官方的自定义 Pages 工作流采用“构建静态文件 → `upload-pages-artifact` → `deploy-pages`”链路，并要求部署 job 具备 `pages: write` 与 `id-token: write`。实现时遵循 [GitHub Pages 自定义工作流文档](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site#creating-a-custom-github-actions-workflow-to-publish-your-site)，不使用提交生成文件到 `gh-pages` 的旧式脚本作为主方案。
