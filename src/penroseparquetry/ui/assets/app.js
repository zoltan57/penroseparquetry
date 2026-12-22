"use strict";

const form = document.querySelector("#design");
const token = document.querySelector('meta[name="dashboard-token"]').content;
const preview = document.querySelector("#preview");
const status = document.querySelector("#status");
const summary = document.querySelector("#summary");
const previewOptions = document.querySelector("#preview-options");
const saveStatus = document.querySelector("#save-status");
const saveSvg = document.querySelector("#save-svg");
const outputFolder = document.querySelector("#out-dir");
const presetList = document.querySelector("#preset-list");
const loadPreset = document.querySelector("#load-preset");
const presetDialog = document.querySelector("#preset-dialog");
const presetFilename = document.querySelector("#preset-filename");
const presetError = document.querySelector("#preset-error");
const colorDefinitions = [
  ["P3", "thick_color", "Thick rhomb"], ["P3", "thin_color", "Thin rhomb"],
  ["P3", "sun_white_color", "Sun class A"], ["P3", "sun_black_color", "Sun class B"],
  ...[1, 2, 3, 4, 5].map(i => ["P3", `orientation_${i}_color`, `Orientation ${i}`]),
  ...[3, 4, 5, 6, 7].map(i => ["P3", `vertex_${i}_color`, `Vertex valence ${i}`]),
  ["P2", "kite_color", "Kite"], ["P2", "dart_color", "Dart"],
  ["P1", "pentagon_a_color", "Pentagon A"], ["P1", "pentagon_b_color", "Pentagon B"],
  ["P1", "pentagon_c_color", "Pentagon C"], ["P1", "star_color", "Star"],
  ["P1", "boat_color", "Boat"], ["P1", "diamond_color", "Diamond"],
];
let loaded, defaults, uiConfig, currentUnits, profileOptions, timer, lastSettings, lastPreviews, baseView, view;
let enabled = false, running = false, queued = false, converting = false, revision = 0;
let presetListRevision = 0;

async function request(path, data) {
  const response = await fetch(path, {
    method: "POST",
    headers: {"Content-Type": "application/json", "X-Dashboard-Token": token},
    body: JSON.stringify(data),
  });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || "Request failed");
  return result;
}

function colorRow(name, label, family) {
  const row = document.createElement("div");
  row.className = "color-row";
  if (family) row.dataset.family = family;
  const textLabel = document.createElement("label");
  textLabel.htmlFor = name;
  textLabel.textContent = label;
  const picker = document.createElement("input");
  picker.type = "color";
  picker.setAttribute("aria-label", `${label} color picker`);
  const hex = document.createElement("input");
  hex.type = "text";
  hex.name = name;
  hex.id = name;
  hex.pattern = "#?[0-9a-fA-F]{6}";
  hex.required = true;
  hex.setAttribute("aria-label", `${label} hex color`);
  const swatch = document.createElement("span");
  swatch.className = "swatch";
  function update() {
    const cleaned = hex.value.trim().replace(/^#+/, "");
    if (!/^[0-9a-f]{6}$/i.test(cleaned)) {
      swatch.style.backgroundColor = "transparent";
      swatch.title = "Enter a six-digit hex color";
      return;
    }
    picker.value = "#" + cleaned;
    const snapped = "#" + [0, 2, 4].map(i => {
      const value = parseInt(cleaned.slice(i, i + 2), 16);
      return uiConfig.web_safe_levels.reduce((closest, level) =>
        Math.abs(level - value) < Math.abs(closest - value) ? level : closest
      ).toString(16).padStart(2, "0");
    }).join("").toUpperCase();
    swatch.style.backgroundColor = snapped;
    swatch.title = `Resulting color: ${snapped}`;
    swatch.setAttribute("aria-label", `Resulting color: ${snapped}`);
  }
  picker.addEventListener("input", () => { hex.value = picker.value; update(); });
  hex.addEventListener("input", update);
  row.append(textLabel, picker, hex, swatch);
  row.updateColor = update;
  return row;
}

for (const [family, key, label] of colorDefinitions) {
  const row = colorRow(key, label, family);
  if (key.startsWith("sun_")) row.dataset.colorRule = "sun";
  if (key.startsWith("orientation_")) row.dataset.colorRule = "orientation";
  if (key.startsWith("vertex_")) row.dataset.colorRule = "vertex";
  document.querySelector("#colors").append(row);
}
function createBorderControls() {
  for (let index = 0; index < uiConfig.max_borders; index++) {
    const row = document.createElement("div");
    row.className = "border-row";
    const label = document.createElement("label");
    label.className = "inline";
    const enabledInput = document.createElement("input");
    enabledInput.type = "checkbox";
    enabledInput.name = `border_enabled_${index}`;
    label.append(enabledInput, ` Border ${index + 1}`);
    const fields = document.createElement("div");
    fields.className = "grid two";
    const widthLabel = document.createElement("label");
    widthLabel.textContent = "Width";
    const width = document.createElement("input");
    width.type = "number"; width.step = "any"; width.min = "0";
    width.name = `border_width_${index}`;
    widthLabel.append(width);
    fields.append(widthLabel);
    row.append(label, fields, colorRow(`border_color_${index}`, "Color"));
    document.querySelector("#borders").append(row);
  }
}

function refreshControls() {
  const circle = form.elements.shape.value === "circle";
  const p3 = form.elements.tiling_family.value === "P3";
  form.elements.height.disabled = circle;
  const parabolic = form.elements.edge_profile.value === "parabolic";
  form.elements.parabolic_intensity.disabled = !parabolic;
  document.querySelector("#parabolic-slider").disabled = !parabolic;
  form.elements.parabolic_apex.disabled = !parabolic;
  document.querySelector("#parabolic-apex-slider").disabled = !parabolic;
  document.querySelector("#width-label").textContent = circle ? "Diameter" : "Width";
  document.querySelector("#p3-color-rules").hidden = !p3;
  for (const row of document.querySelectorAll("[data-family]")) {
    row.hidden = (
      row.dataset.family !== form.elements.tiling_family.value
      || (row.dataset.colorRule && !form.elements[`p3_${row.dataset.colorRule}_highlight`].checked)
    );
  }
  for (let i = 0; i < uiConfig.max_borders; i++) {
    const row = document.querySelectorAll(".border-row")[i];
    const on = form.elements[`border_enabled_${i}`].checked;
    for (const input of row.querySelectorAll("input:not([type=checkbox])")) input.disabled = !on;
  }
}

function setSettings(data) {
  profileOptions = {
    p3_parabolic: data.p3_parabolic, p1_profiled: data.p1_profiled, p1_profile_kind: data.p1_profile_kind,
  };
  for (const name of ["shape", "width", "height", "units", "bleed", "min_tile_edge",
    "ngen", "seed", "rotate", "tiling_family", "edge_profile", "parabolic_intensity", "parabolic_apex", "p3_color_priority",
    ...colorDefinitions.map(row => row[1])]) {
    form.elements[name].value = data[name] ?? "";
  }
  for (const rule of ["sun", "orientation", "vertex"]) {
    form.elements[`p3_${rule}_highlight`].checked = data[`p3_${rule}_highlight`];
  }
  currentUnits = data.units;
  document.querySelector("#parabolic-slider").value = data.parabolic_intensity;
  document.querySelector("#parabolic-apex-slider").value = data.parabolic_apex;
  for (let i = 0; i < uiConfig.max_borders; i++) {
    const border = data.borders[i];
    form.elements[`border_enabled_${i}`].checked = Boolean(border);
    form.elements[`border_width_${i}`].value = border?.thickness ?? uiConfig.border_width;
    form.elements[`border_color_${i}`].value = border?.color ?? uiConfig.border_color;
  }
  for (const row of document.querySelectorAll(".color-row")) row.updateColor();
  outputFolder.value = data.out_dir;
  refreshControls();
}

function number(name, optional = false) {
  const value = form.elements[name].value;
  if (value === "") {
    if (optional) return null;
    throw new Error(`${name.replaceAll("_", " ")} is required`);
  }
  const result = Number(value);
  if (!Number.isFinite(result)) throw new Error(`${name.replaceAll("_", " ")} must be a number`);
  return result;
}

function collect() {
  const width = number("width");
  const height = form.elements.shape.value === "circle" && form.elements.height.value === ""
    ? width : number("height");
  const data = {
    shape: form.elements.shape.value, width, height,
    units: currentUnits, bleed: number("bleed"), min_tile_edge: number("min_tile_edge", true),
    ngen: number("ngen"), seed: form.elements.seed.value, rotate: number("rotate"),
    tiling_family: form.elements.tiling_family.value, edge_profile: form.elements.edge_profile.value,
    p3_sun_highlight: form.elements.p3_sun_highlight.checked,
    p3_orientation_highlight: form.elements.p3_orientation_highlight.checked,
    p3_vertex_highlight: form.elements.p3_vertex_highlight.checked,
    p3_color_priority: form.elements.p3_color_priority.value,
    ...profileOptions,
    parabolic_intensity: number("parabolic_intensity"), parabolic_apex: number("parabolic_apex"), borders: [],
    out_dir: outputFolder.value,
  };
  for (const [, key] of colorDefinitions) data[key] = form.elements[key].value;
  for (let i = 0; i < uiConfig.max_borders; i++) {
    if (form.elements[`border_enabled_${i}`].checked) {
      data.borders.push({thickness: number(`border_width_${i}`), color: form.elements[`border_color_${i}`].value});
    }
  }
  return data;
}

function invalidate() {
  revision++;
  saveSvg.disabled = true;
  if (!enabled || converting) return;
  status.textContent = "Waiting for edits to stop…";
  clearTimeout(timer);
  timer = setTimeout(queuePreview, uiConfig.debounce_ms);
}

function queuePreview() {
  if (running) { queued = true; return; }
  void generatePreview();
}

function showPreview() {
  if (!lastPreviews) return;
  const selected = previewOptions.querySelector('input:checked').value;
  const svg = lastPreviews[selected];
  baseView = svg.getAttribute("viewBox").split(/\s+/).map(Number);
  view = [...baseView];
  preview.replaceChildren(document.importNode(svg, true));
  updateView();
}

async function generatePreview() {
  let settings;
  try { settings = collect(); }
  catch (error) { status.textContent = `Validation: ${error.message}`; return; }
  const requestedRevision = revision;
  running = true;
  queued = false;
  status.textContent = "Generating preview…";
  try {
    const result = await request("/api/preview", settings);
    if (requestedRevision !== revision) return;
    const previews = {};
    for (const [name, text] of Object.entries({
      combined: result.svg, tiles_bleed: result.tiles_bleed_svg, borders: result.borders_svg,
    })) {
      const svg = new DOMParser().parseFromString(text, "image/svg+xml").documentElement;
      if (svg.localName !== "svg" || !svg.hasAttribute("viewBox")) throw new Error("Invalid SVG preview");
      previews[name] = svg;
    }
    lastPreviews = previews;
    showPreview();
    lastSettings = settings;
    saveSvg.disabled = false;
    const edge = `${result.requested_edge} ${result.units}${result.edge_is_default ? ", configured default" : ""}`;
    summary.textContent = `Tile edge: ${result.edge.toPrecision(6)} ${result.units} (minimum requested: ${edge}); generations: ${result.ngen} (requested: ${result.requested_ngen}).`;
    status.textContent = "Preview up to date.";
  } catch (error) {
    if (requestedRevision === revision) status.textContent = error.message;
  } finally {
    running = false;
    if (queued) { queued = false; queuePreview(); }
  }
}

previewOptions.addEventListener("change", showPreview);

form.addEventListener("submit", event => {
  event.preventDefault();
  enabled = true;
  revision++;
  saveSvg.disabled = true;
  clearTimeout(timer);
  queuePreview();
});
form.addEventListener("input", event => {
  if (event.target.name === "units") return;
  if (event.target.id === "parabolic-slider") {
    form.elements.parabolic_intensity.value = event.target.value;
  } else if (event.target.name === "parabolic_intensity") {
    document.querySelector("#parabolic-slider").value = event.target.value;
  } else if (event.target.id === "parabolic-apex-slider") {
    form.elements.parabolic_apex.value = event.target.value;
  } else if (event.target.name === "parabolic_apex") {
    document.querySelector("#parabolic-apex-slider").value = event.target.value;
  }
  refreshControls();
  invalidate();
});
form.addEventListener("change", async event => {
  if (event.target.name !== "units") return;
  const targetUnits = event.target.value;
  form.elements.units.value = currentUnits;
  if (targetUnits === currentUnits || converting) return;
  let settings;
  try { settings = collect(); }
  catch (error) { status.textContent = `Validation: ${error.message}`; return; }
  converting = true;
  revision++;
  const conversionRevision = revision;
  clearTimeout(timer);
  saveSvg.disabled = true;
  status.textContent = "Converting units…";
  try {
    const result = await request(`/api/convert-${targetUnits}`, settings);
    if (revision !== conversionRevision) throw new Error("Settings changed during conversion; select units again.");
    setSettings(result.settings);
  } catch (error) {
    status.textContent = error.message;
  } finally {
    converting = false;
    if (enabled) invalidate();
  }
});

for (const [selector, source] of [["#reset-loaded", () => loaded], ["#reset-defaults", () => defaults]]) {
  document.querySelector(selector).addEventListener("click", () => {
    setSettings(structuredClone(source()));
    invalidate();
    void refreshPresets();
  });
}

async function refreshPresets(selected = "") {
  const requestedRevision = ++presetListRevision;
  const folder = outputFolder.value;
  presetList.replaceChildren(new Option("Select a preset", ""));
  loadPreset.disabled = true;
  try {
    const result = await request("/api/list-presets", {out_dir: folder});
    if (requestedRevision !== presetListRevision || folder !== outputFolder.value) return;
    for (const filename of result.presets) presetList.add(new Option(filename, filename));
    presetList.value = result.presets.includes(selected) ? selected : "";
    loadPreset.disabled = !presetList.value;
  } catch (error) {
    if (requestedRevision === presetListRevision) saveStatus.textContent = error.message;
  }
}

outputFolder.addEventListener("input", () => {
  presetListRevision++;
  presetList.replaceChildren(new Option("Select a preset", ""));
  loadPreset.disabled = true;
});
outputFolder.addEventListener("change", () => { void refreshPresets(); });
presetList.addEventListener("change", () => { loadPreset.disabled = !presetList.value; });
loadPreset.addEventListener("click", async () => {
  const filename = presetList.value;
  const folder = outputFolder.value;
  if (!filename || !confirm("Load this preset and replace the current settings?")) return;
  const requestedRevision = revision;
  loadPreset.disabled = true;
  try {
    const result = await request("/api/load-preset", {out_dir: folder, filename});
    if (revision !== requestedRevision || folder !== outputFolder.value || filename !== presetList.value) {
      throw new Error("Settings changed while loading; select the preset again.");
    }
    loaded = result.settings;
    setSettings(structuredClone(loaded));
    invalidate();
    saveStatus.textContent = `Loaded ${filename}.`;
  } catch (error) { saveStatus.textContent = error.message; }
  finally { loadPreset.disabled = !presetList.value; }
});

document.querySelector("#save-preset").addEventListener("click", async () => {
  try {
    const result = await request("/api/suggest-preset", {out_dir: outputFolder.value});
    presetFilename.value = result.filename;
    presetError.textContent = "";
    presetDialog.showModal();
    presetFilename.focus();
  } catch (error) { saveStatus.textContent = error.message; }
});
document.querySelector("#cancel-preset").addEventListener("click", () => presetDialog.close());
document.querySelector("#preset-form").addEventListener("submit", async event => {
  event.preventDefault();
  const button = event.submitter;
  button.disabled = true;
  presetError.textContent = "";
  try {
    const result = await request("/api/save-preset", {settings: collect(), filename: presetFilename.value});
    presetDialog.close();
    saveStatus.textContent = `Saved ${result.filename}.`;
    await refreshPresets(result.filename);
  } catch (error) { presetError.textContent = error.message; }
  finally { button.disabled = false; }
});
saveSvg.addEventListener("click", async () => {
  if (!lastSettings || !confirm("Save the three SVG files and matching preset?")) return;
  saveSvg.disabled = true;
  try {
    saveStatus.textContent = "Saving SVGs…";
    const data = {...lastSettings, out_dir: outputFolder.value};
    const result = await request("/api/save-svg", data);
    saveStatus.textContent = result.message;
    await refreshPresets(`${result.id}.cfg`);
  } catch (error) { saveStatus.textContent = error.message; }
  finally { if (status.textContent === "Preview up to date.") saveSvg.disabled = false; }
});

function updateView() {
  const svg = preview.querySelector("svg");
  if (svg && view) svg.setAttribute("viewBox", view.join(" "));
}
function zoom(factor) {
  if (!view) return;
  const width = view[2] * factor, height = view[3] * factor;
  view[0] += (view[2] - width) / 2; view[1] += (view[3] - height) / 2;
  view[2] = width; view[3] = height;
  updateView();
}
document.querySelector("#zoom-in").addEventListener("click", () => { if (uiConfig) zoom(uiConfig.zoom_in); });
document.querySelector("#zoom-out").addEventListener("click", () => { if (uiConfig) zoom(uiConfig.zoom_out); });
document.querySelector("#zoom-reset").addEventListener("click", () => { if (baseView) { view = [...baseView]; updateView(); } });
preview.addEventListener("wheel", event => { if (view) { event.preventDefault(); zoom(event.deltaY < 0 ? uiConfig.zoom_in : uiConfig.zoom_out); } }, {passive: false});
let drag;
preview.addEventListener("pointerdown", event => {
  if (!view) return;
  drag = {x: event.clientX, y: event.clientY};
  preview.setPointerCapture(event.pointerId);
});
preview.addEventListener("pointermove", event => {
  if (!drag || !view) return;
  const rect = preview.getBoundingClientRect();
  const scale = Math.max(view[2] / rect.width, view[3] / rect.height);
  view[0] -= (event.clientX - drag.x) * scale;
  view[1] -= (event.clientY - drag.y) * scale;
  drag = {x: event.clientX, y: event.clientY};
  updateView();
});
preview.addEventListener("pointerup", () => { drag = null; });
preview.addEventListener("pointercancel", () => { drag = null; });

request("/api/bootstrap", {}).then(data => {
  loaded = data.loaded;
  defaults = data.defaults;
  uiConfig = data.ui_config;
  createBorderControls();
  document.querySelector("#border-hint").textContent = `Outer to inner; enable up to ${uiConfig.max_borders} bands.`;
  for (const [selectors, min, max] of [
    ['[name="parabolic_intensity"], #parabolic-slider', uiConfig.intensity_min, uiConfig.intensity_max],
    ['[name="parabolic_apex"], #parabolic-apex-slider', uiConfig.apex_min, uiConfig.apex_max],
  ]) {
    for (const input of document.querySelectorAll(selectors)) {
      input.min = min;
      input.max = max;
    }
  }
  const initialView = previewOptions.querySelector(`input[value="${CSS.escape(uiConfig.preview_view)}"]`);
  if (!initialView) throw new Error("Invalid configured preview view");
  initialView.checked = true;
  setSettings(structuredClone(loaded));
  void refreshPresets();
  document.querySelector('aside[aria-label="Design controls"]').inert = false;
}).catch(error => { status.textContent = error.message; });
