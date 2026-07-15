/** 统一解析转换资产和跨页面地址，禁止假设站点部署在域名根路径。 */

export function assetUrl(name) {
  return new URL(`../assets/${name}`, window.location.href).href;
}

export function pageUrl(name) {
  return new URL(`../${name}/`, window.location.href).href;
}

export async function loadJson(name) {
  const response = await fetch(assetUrl(name), { cache: "no-store" });
  if (!response.ok) {
    throw new Error(`${name} 加载失败：HTTP ${response.status}`);
  }
  return response.json();
}

export function validationStatus(report) {
  if (!report?.meshQuality?.passed || report?.status === "failure") return "FAIL";
  if (report?.status === "warnings" || report?.diagnostics?.length) return "WARNING";
  return "PASS";
}

export function setStatus(element, report) {
  const status = validationStatus(report);
  element.textContent = status;
  element.dataset.status = status;
  element.title = status === "FAIL" ? "网格门禁失败，仅可用于诊断" : "Python 网格门禁状态";
  return status;
}

