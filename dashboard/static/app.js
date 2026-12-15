"use strict";
const form = document.querySelector("#settings");
const feedback = document.querySelector("#feedback");
const token = document.querySelector("#token");
const save = document.querySelector("#save");
const draftButton = document.querySelector("#draft-preview");
const draftFeedback = document.querySelector("#draft-feedback");
const preview = document.querySelector("#preview");
const live = document.querySelector("#live");
const templateInput = form.elements.namedItem("template");
let draftUrl = null;
let draftVersion = 0;
let settingsLoaded = false;
const numberFields = new Set(["latitude", "longitude", "width", "height", "rotation", "refresh_seconds", "weather_refresh_minutes"]);
token.value = sessionStorage.getItem("go-kindle-token") || "";
async function api(path, options = {}) {
  const response = await fetch(path, {...options, headers: {"Content-Type": "application/json", "Authorization": "Bearer " + token.value, ...options.headers}});
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || "请求失败");
  return result;
}
async function load() {
  settingsLoaded = false;
  save.disabled = true;
  draftButton.disabled = true;
  try {
    const config = await api("/api/config");
    sessionStorage.setItem("go-kindle-token", token.value);
    for (const [key, value] of Object.entries(config)) {
      const input = form.elements.namedItem(key);
      if (!input) continue;
      if (input.type === "checkbox") input.checked = value;
      else input.value = value;
    }
    settingsLoaded = true;
    save.disabled = false;
    draftButton.disabled = false;
    updateTemplateHint();
    feedback.textContent = "设置已载入";
  } catch (error) { feedback.textContent = error.message; }
}

function updateTemplateHint() {
  const template = templateInput.value;
  document.querySelector("#secondary-note").hidden = template !== "cards";
  document.querySelector("#gazette-heading").hidden = template !== "gazette";
  document.querySelector("#template-hint").textContent = template === "classic"
    ? "经典模板在关闭相应模块后显示留言，也可用页脚短句常驻显示。"
    : template === "cards"
      ? "两条留言分别显示在左右卡片，支持换行。"
      : "留言支持换行。切换模板后会保留双留言卡的第二条留言。";
}

function showLive() {
  draftVersion++;
  if (draftUrl) URL.revokeObjectURL(draftUrl);
  draftUrl = null;
  live.hidden = true;
  delete preview.dataset.version;
  draftFeedback.textContent = "";
  updatePreview();
}

form.addEventListener("change", event => {
  if (event.target.name === "template") updateTemplateHint();
});

draftButton.addEventListener("click", async () => {
  const version = ++draftVersion;
  draftButton.disabled = true;
  draftFeedback.textContent = "正在生成预览…";
  try {
    const body = {
      template: templateInput.value,
      gazette_title: form.elements.namedItem("gazette_title").value,
      message: form.elements.namedItem("message").value,
      message_secondary: form.elements.namedItem("message_secondary").value,
    };
    const response = await fetch("/api/preview", {
      method: "POST",
      headers: {"Content-Type": "application/json", "Authorization": "Bearer " + token.value},
      body: JSON.stringify(body),
    });
    if (!response.ok) throw new Error((await response.json()).error || "预览生成失败");
    const image = await response.blob();
    if (version !== draftVersion) return;
    if (draftUrl) URL.revokeObjectURL(draftUrl);
    draftUrl = URL.createObjectURL(image);
    preview.src = draftUrl;
    live.hidden = false;
    document.querySelector("#status").textContent = "草稿预览 · 使用服务器已保存的地点和屏幕设置";
    draftFeedback.textContent = "预览已更新";
    if (window.matchMedia("(max-width: 800px)").matches) {
      document.querySelector(".preview").scrollIntoView({block: "start"});
    }
  } catch (error) {
    if (version === draftVersion) draftFeedback.textContent = error.message;
  } finally {
    draftButton.disabled = !settingsLoaded;
  }
});
live.addEventListener("click", showLive);

form.addEventListener("submit", async event => {
  event.preventDefault();
  const config = {};
  for (const [name, value] of new FormData(form)) {
    config[name] = numberFields.has(name) ? Number(value) : value;
  }
  for (const input of form.querySelectorAll('input[type="checkbox"]')) config[input.name] = input.checked;
  save.disabled = true;
  try {
    const result = await api("/api/config", {method: "PUT", body: JSON.stringify(config)});
    feedback.textContent = result.message;
    showLive();
    setTimeout(updatePreview, 2000);
  } catch (error) { feedback.textContent = error.message; }
  finally { save.disabled = false; }
});
async function updatePreview() {
  try {
    const response = await fetch("/healthz");
    const state = await response.json();
    if (draftUrl) return;
    if (preview.dataset.version !== state.rendered_at) {
      preview.src = "/dashboard.png?t=" + encodeURIComponent(state.rendered_at);
      preview.dataset.version = state.rendered_at;
    }
    if (!response.ok) throw new Error(state.error || "画面生成异常");
    document.querySelector("#status").textContent = "画面更新于 " + (state.rendered_at || "--").replace("T", " ").slice(0, 19) + " · " + state.width + "×" + state.height + (state.weather_stale ? " · 天气离线或使用缓存" : "");
  } catch (error) {
    if (!draftUrl) document.querySelector("#status").textContent = error.message;
  }
}
document.querySelector("#load").addEventListener("click", load);
document.querySelector("#refresh").addEventListener("click", async () => {
  try { feedback.textContent = (await api("/api/refresh", {method: "POST"})).message; setTimeout(updatePreview, 2000); }
  catch (error) { feedback.textContent = error.message; }
});
updateTemplateHint();
load(); updatePreview(); setInterval(updatePreview, 15000);
