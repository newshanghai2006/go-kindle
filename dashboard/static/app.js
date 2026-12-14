"use strict";
const form = document.querySelector("#settings");
const feedback = document.querySelector("#feedback");
const token = document.querySelector("#token");
const save = document.querySelector("#save");
const numberFields = new Set(["latitude", "longitude", "width", "height", "rotation", "refresh_seconds", "weather_refresh_minutes"]);
token.value = sessionStorage.getItem("go-kindle-token") || "";
async function api(path, options = {}) {
  const response = await fetch(path, {...options, headers: {"Content-Type": "application/json", "Authorization": "Bearer " + token.value, ...options.headers}});
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || "请求失败");
  return result;
}
async function load() {
  save.disabled = true;
  try {
    const config = await api("/api/config");
    sessionStorage.setItem("go-kindle-token", token.value);
    for (const [key, value] of Object.entries(config)) {
      const input = form.elements.namedItem(key);
      if (!input) continue;
      if (input.type === "checkbox") input.checked = value;
      else input.value = value;
    }
    save.disabled = false;
    feedback.textContent = "设置已载入";
  } catch (error) { feedback.textContent = error.message; }
}
form.addEventListener("submit", async event => {
  event.preventDefault();
  const config = {};
  for (const input of form.elements) {
    if (!input.name) continue;
    config[input.name] = input.type === "checkbox" ? input.checked : numberFields.has(input.name) ? Number(input.value) : input.value;
  }
  save.disabled = true;
  try {
    const result = await api("/api/config", {method: "PUT", body: JSON.stringify(config)});
    feedback.textContent = result.message;
    setTimeout(updatePreview, 2000);
  } catch (error) { feedback.textContent = error.message; }
  finally { save.disabled = false; }
});
async function updatePreview() {
  try {
    const response = await fetch("/healthz");
    const state = await response.json();
    if (!response.ok) throw new Error(state.error || "画面生成异常");
    document.querySelector("#status").textContent = "画面更新于 " + (state.rendered_at || "--").replace("T", " ").slice(0, 19) + " · " + state.width + "×" + state.height + (state.weather_stale ? " · 天气离线或使用缓存" : "");
    const preview = document.querySelector("#preview");
    if (preview.dataset.version !== state.rendered_at) {
      preview.src = "/dashboard.png?t=" + encodeURIComponent(state.rendered_at);
      preview.dataset.version = state.rendered_at;
    }
  } catch (error) { document.querySelector("#status").textContent = error.message; }
}
document.querySelector("#load").addEventListener("click", load);
document.querySelector("#refresh").addEventListener("click", async () => {
  try { feedback.textContent = (await api("/api/refresh", {method: "POST"})).message; setTimeout(updatePreview, 2000); }
  catch (error) { feedback.textContent = error.message; }
});
load(); updatePreview(); setInterval(updatePreview, 15000);
