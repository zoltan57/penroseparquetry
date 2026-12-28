"use strict";

const form = document.querySelector("#design");
const token = document.querySelector('meta[name="dashboard-token"]').content;
const preview = document.querySelector("#preview");
const status = document.querySelector("#status");
const summary = document.querySelector("#summary");
const previewOptions = document.querySelector("#preview-options");
const saveStatus = document.querySelector("#save-status");
const saveSvg = document.querySelector("#save-svg");
const savePng = document.querySelector("#save-png");
const outputFolder = document.querySelector("#out-dir");
const presetList = document.querySelector("#preset-list");
const loadPreset = document.querySelector("#load-preset");
const presetDialog = document.querySelector("#preset-dialog");
const presetFilename = document.querySelector("#preset-filename");
const presetError = document.querySelector("#preset-error");
const appearanceDetails = document.querySelector("#appearance-details");
const paletteCategory = document.querySelector("#palette-category");
const p3Rules = ["sun", "orientation", "vertex"];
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
const colorPalettes = [
  {id: "cedar-clay", name: "Cedar & Clay", category: "Earth tones", kind: "earth", colors: ["#B76E4E", "#D7B99B", "#6F665A", "#A5A58D", "#E7DACA"]},
  {id: "sage-sandstone", name: "Sage Sandstone", category: "Earth tones", kind: "earth", colors: ["#C9B89A", "#858C72", "#DCD1B7", "#A06E51", "#F0E8D9"]},
  {id: "walnut-hearth", name: "Walnut Hearth", category: "Earth tones", kind: "earth", colors: ["#7E4B3A", "#C99B74", "#D9CBB5", "#6F7065", "#A9B2A0"]},
  {id: "peach-petal", name: "Peach Petal", category: "Pastels", kind: "pastel", colors: ["#EBAF9D", "#F4D2B8", "#C8C7D9", "#A8C7BE", "#F6E9DC"]},
  {id: "lavender-hush", name: "Lavender Hush", category: "Pastels", kind: "pastel", colors: ["#BFAFD1", "#E4D7E6", "#DDAFB7", "#B9C9C4", "#F5ECDD"]},
  {id: "rosewater-morning", name: "Rosewater Morning", category: "Pastels", kind: "pastel", colors: ["#E7B8C5", "#F2D8C7", "#C8D1E2", "#AFC9C0", "#EDE6D8"]},
  {id: "linen-stone", name: "Linen & Stone", category: "Muted neutrals", kind: "neutral", colors: ["#E7DED0", "#BDB4A8", "#898780", "#D5C9B8", "#A8B1AA"]},
  {id: "warm-putty", name: "Warm Putty", category: "Muted neutrals", kind: "neutral", colors: ["#D8C8B3", "#B49C85", "#EEE6DB", "#756A60", "#ABB1A8"]},
  {id: "oat-charcoal", name: "Oat & Charcoal", category: "Muted neutrals", kind: "neutral", colors: ["#D9CBB8", "#B6A68F", "#716C65", "#EAE4DA", "#8E9A91"]},
  {id: "sea-glass-driftwood", name: "Sea Glass & Driftwood", category: "Coastal", kind: "coastal", colors: ["#91C5BE", "#D9C9AF", "#78969A", "#E8DCD0", "#55726F"]},
  {id: "saltwater-linen", name: "Saltwater Linen", category: "Coastal", kind: "coastal", colors: ["#A8D3D0", "#DDE6E2", "#6D96A5", "#E3C5AD", "#64767A"]},
  {id: "coastal-dusk", name: "Coastal Dusk", category: "Coastal", kind: "coastal", colors: ["#6798A2", "#ADCAC8", "#D7B19B", "#F2E5D6", "#536B77"]},
  {id: "fern-fig", name: "Fern & Fig", category: "Botanical", kind: "botanical", colors: ["#6F7D5B", "#B6B89B", "#A67670", "#594E4A", "#E1D6C6"]},
  {id: "olive-orchard", name: "Olive Orchard", category: "Botanical", kind: "botanical", colors: ["#8D8D63", "#C1B58A", "#636B53", "#B98262", "#E9DFCC"]},
  {id: "moss-blossom", name: "Moss & Blossom", category: "Botanical", kind: "botanical", colors: ["#829277", "#C4CBB5", "#D6A9A1", "#766C64", "#EEE7DA"]},
  {id: "amethyst-amber", name: "Amethyst & Amber", category: "Jewel tones", kind: "jewel", colors: ["#6E4A79", "#A987B5", "#D5A13E", "#53677E", "#EFE1CD"]},
  {id: "sapphire-velvet", name: "Sapphire Velvet", category: "Jewel tones", kind: "jewel", colors: ["#345C91", "#778EB7", "#D5B88F", "#5F506F", "#ECE4D7"]},
  {id: "teal-garnet", name: "Teal Garnet", category: "Jewel tones", kind: "jewel", colors: ["#2F7C78", "#C07C72", "#A77B46", "#464D54", "#E7D8C6"]},
];
let selectedPaletteId = null;
let loaded, defaults, uiConfig, currentUnits, profileOptions, timer, lastSettings, lastPreviews, baseView, view;
let enabled = false, running = false, queued = false, converting = false, revision = 0;
let presetListRevision = 0;
let currentOutputId = "";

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
  row.dataset.colorName = name;
  const textLabel = document.createElement("label");
  textLabel.htmlFor = name;
  textLabel.textContent = label;
  const picker = document.createElement("input");
  picker.type = "color";
  picker.setAttribute("form", "design");
  picker.setAttribute("aria-label", `${label} color picker`);
  const hex = document.createElement("input");
  hex.type = "text";
  hex.name = name;
  hex.id = name;
  hex.setAttribute("form", "design");
  hex.pattern = "#?[0-9a-fA-F]{6}";
  hex.required = true;
  hex.setAttribute("aria-label", `${label} hex color`);
  function update() {
    const cleaned = hex.value.trim().replace(/^#+/, "");
    if (!/^[0-9a-f]{6}$/i.test(cleaned)) {
      return;
    }
    picker.value = "#" + cleaned;
  }
  picker.addEventListener("input", () => { hex.value = picker.value; update(); });
  hex.addEventListener("input", update);
  row.append(textLabel, picker, hex);
  row.updateColor = update;
  return row;
}

function createColorControls() {
  const targets = {
    p3_base: "#colors-p3-base", p3_sun: "#colors-p3-sun",
    p3_orientation: "#colors-p3-orientation", p3_vertex: "#colors-p3-vertex",
    P2: "#colors-p2", P1: "#colors-p1",
  };
  for (const [family, key, label] of colorDefinitions) {
    const row = colorRow(key, label, family);
    if (key.startsWith("sun_")) {
      row.dataset.colorRule = "sun";
      document.querySelector(targets.p3_sun).append(row);
    } else if (key.startsWith("orientation_")) {
      row.dataset.colorRule = "orientation";
      document.querySelector(targets.p3_orientation).append(row);
    } else if (key.startsWith("vertex_")) {
      row.dataset.colorRule = "vertex";
      document.querySelector(targets.p3_vertex).append(row);
    } else if (family === "P3") {
      document.querySelector(targets.p3_base).append(row);
    } else {
      document.querySelector(targets[family]).append(row);
    }
  }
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
    enabledInput.setAttribute("form", "design");
    label.append(enabledInput, ` Border ${index + 1}`);
    const fields = document.createElement("div");
    fields.className = "grid two";
    const widthLabel = document.createElement("label");
    widthLabel.textContent = "Width";
    const width = document.createElement("input");
    width.type = "number"; width.step = "any"; width.min = "0";
    width.name = `border_width_${index}`;
    width.setAttribute("form", "design");
    widthLabel.append(width);
    fields.append(widthLabel);
    row.append(label, fields, colorRow(`border_color_${index}`, `Border ${index + 1}`));
    document.querySelector("#borders").append(row);
  }
}

function refreshControls() {
  const circle = form.elements.shape.value === "circle";
  const family = form.elements.tiling_family.value;
  const p3 = family === "P3";
  form.elements.height.disabled = circle;
  const parabolic = form.elements.edge_profile.value === "parabolic";
  document.querySelector("#parabolic-slider").disabled = !parabolic;
  document.querySelector("#parabolic-apex-slider").disabled = !parabolic;
  document.querySelector("#width-label").textContent = circle ? "Diameter" : "Width";
  document.querySelector("#p3-color-section").hidden = !p3;
  document.querySelector("#p3-differentiations").hidden = !p3;
  document.querySelector("#other-family-colors").hidden = p3;
  for (const row of document.querySelectorAll("[data-family]")) {
    row.hidden = (
      row.dataset.family !== family
      || (row.dataset.colorRule && selectedPriority(row.dataset.colorRule) === "off")
    );
  }
  document.querySelector("#p3-orientation-colors").hidden = selectedPriority("orientation") === "off";
  document.querySelector("#p3-vertex-colors").hidden = selectedPriority("vertex") === "off";
  for (let i = 0; i < uiConfig.max_borders; i++) {
    const row = document.querySelectorAll(".border-row")[i];
    const on = form.elements[`border_enabled_${i}`].checked;
    for (const input of row.querySelectorAll("input:not([type=checkbox])")) input.disabled = !on;
  }
}

function selectedPriority(rule) {
  return form.elements[`p3_${rule}_priority`].value || "off";
}

function updatePriorityControls() {
  const selected = new Set(
    p3Rules.map(selectedPriority).filter(value => value !== "off")
  );
  for (const rule of p3Rules) {
    const current = selectedPriority(rule);
    for (const radio of document.querySelectorAll(`[name="p3_${rule}_priority"]`)) {
      radio.disabled = radio.value !== "off" && radio.value !== current && selected.has(radio.value);
    }
  }
}

function updatePriorityOrder() {
  const currentOrder = form.elements.p3_color_priority.value.split(",");
  const active = p3Rules
    .map(rule => ({rule, priority: Number(selectedPriority(rule))}))
    .filter(item => item.priority > 0)
    .sort((left, right) => left.priority - right.priority)
    .map(item => item.rule);
  const inactive = currentOrder.filter(rule => !active.includes(rule));
  form.elements.p3_color_priority.value = [...active, ...inactive].join(",");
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
    const priority = data[`p3_${rule}_highlight`]
      ? String(data.p3_color_priority.split(",").indexOf(rule) + 1)
      : "off";
    form.elements[`p3_${rule}_priority`].value = priority;
  }
  currentUnits = data.units;
  document.querySelector("#parabolic-slider").value = data.parabolic_intensity;
  document.querySelector("#parabolic-apex-slider").value = data.parabolic_apex;
  updateRotationDial(data.rotate);
  for (let i = 0; i < uiConfig.max_borders; i++) {
    const border = data.borders[i];
    form.elements[`border_enabled_${i}`].checked = Boolean(border);
    form.elements[`border_width_${i}`].value = border?.thickness ?? uiConfig.border_width;
    form.elements[`border_color_${i}`].value = border?.color ?? uiConfig.border_color;
  }
  for (const row of document.querySelectorAll(".color-row")) row.updateColor();
  selectedPaletteId = null;
  updatePaletteCards();
  document.querySelector("#palette-status").textContent = "Choose a palette to apply it across the design; individual colors remain editable.";
  updatePriorityControls();
  updatePriorityOrder();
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
  const priorities = Object.fromEntries(p3Rules.map(rule => [rule, selectedPriority(rule)]));
  const activeRules = p3Rules
    .filter(rule => priorities[rule] !== "off")
    .sort((left, right) => Number(priorities[left]) - Number(priorities[right]));
  const inactiveRules = form.elements.p3_color_priority.value
    .split(",").filter(rule => !activeRules.includes(rule));
  const data = {
    shape: form.elements.shape.value, width, height,
    units: currentUnits, bleed: number("bleed"), min_tile_edge: number("min_tile_edge", true),
    ngen: number("ngen"), seed: form.elements.seed.value, rotate: number("rotate"),
    tiling_family: form.elements.tiling_family.value, edge_profile: form.elements.edge_profile.value,
    p3_sun_highlight: priorities.sun !== "off",
    p3_orientation_highlight: priorities.orientation !== "off",
    p3_vertex_highlight: priorities.vertex !== "off",
    p3_color_priority: [...activeRules, ...inactiveRules].join(","),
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
  savePng.disabled = true;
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
    currentOutputId = typeof result.output_id === "string" ? result.output_id : "";
    saveSvg.disabled = false;
    savePng.disabled = false;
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

function drawRotationDial(degrees) {
  const angle = ((degrees % 360) + 360) % 360;
  const rounded = Number(angle.toFixed(1));
  document.querySelector("#rotation-indicator").style.transform = `rotate(${rounded}deg)`;
  const dial = document.querySelector("#rotation-dial");
  dial.setAttribute("aria-valuenow", String(rounded));
  dial.setAttribute("aria-valuetext", `${rounded} degrees`);
  document.querySelector("#rotation-value").textContent = `${rounded}°`;
}

function updateRotationDial(degrees) {
  drawRotationDial(Number(degrees));
}

function setRotation(degrees) {
  const value = Number((((degrees % 360) + 360) % 360).toFixed(1));
  form.elements.rotate.value = String(value);
  drawRotationDial(value);
}

const rotationDial = document.querySelector("#rotation-dial");
function rotateFromPointer(event) {
  const bounds = rotationDial.getBoundingClientRect();
  const x = event.clientX - bounds.left - bounds.width / 2;
  const y = event.clientY - bounds.top - bounds.height / 2;
  setRotation(Math.atan2(y, x) * 180 / Math.PI + 90);
  refreshControls();
  invalidate();
}
rotationDial.addEventListener("pointerdown", event => {
  rotationDial.setPointerCapture(event.pointerId);
  rotateFromPointer(event);
});
rotationDial.addEventListener("pointermove", event => {
  if (rotationDial.hasPointerCapture(event.pointerId)) rotateFromPointer(event);
});
rotationDial.addEventListener("keydown", event => {
  const current = Number(form.elements.rotate.value);
  const step = event.shiftKey ? 10 : 1;
  if (event.key === "ArrowRight" || event.key === "ArrowUp") setRotation(current + step);
  else if (event.key === "ArrowLeft" || event.key === "ArrowDown") setRotation(current - step);
  else if (event.key === "Home") setRotation(0);
  else if (event.key === "End") setRotation(359.9);
  else return;
  event.preventDefault();
  refreshControls();
  invalidate();
});

function updatePaletteCards() {
  document.querySelectorAll(".palette-card").forEach((card) => {
    card.setAttribute("aria-pressed", String(card.dataset.paletteId === selectedPaletteId));
  });
}

function renderPaletteGallery() {
  const gallery = document.querySelector("#palette-gallery");
  gallery.replaceChildren();
  const selectedCategory = paletteCategory.value;
  colorPalettes
    .filter((palette) => selectedCategory === "all" || palette.kind === selectedCategory)
    .forEach((palette) => {
      const card = document.createElement("button");
      card.type = "button";
      card.className = "palette-card";
      card.dataset.paletteId = palette.id;
      card.setAttribute("aria-label", `${palette.name}, ${palette.category}`);
      card.setAttribute("aria-pressed", String(palette.id === selectedPaletteId));
      card.addEventListener("click", () => applyPalette(palette));

      const name = document.createElement("span");
      name.className = "palette-name";
      name.textContent = palette.name;
      const kind = document.createElement("span");
      kind.className = "palette-kind";
      kind.textContent = palette.category;
      const swatches = document.createElement("span");
      swatches.className = "palette-swatches";
      swatches.setAttribute("aria-hidden", "true");
      palette.colors.forEach((color) => {
        const swatch = document.createElement("span");
        swatch.style.backgroundColor = color;
        swatches.append(swatch);
      });
      card.append(name, kind, swatches);
      gallery.append(card);
    });
}

function applyPalette(palette) {
  document.querySelectorAll(".appearance-panel .color-row").forEach((row, index) => {
    row.querySelector('input[type="text"]').value = palette.colors[index % palette.colors.length];
    row.updateColor();
  });
  selectedPaletteId = palette.id;
  updatePaletteCards();
  document.querySelector("#palette-status").textContent = `${palette.name} applied across all color roles. Edit individual colors below if needed.`;
  invalidate();
}

paletteCategory.addEventListener("change", renderPaletteGallery);
renderPaletteGallery();

form.addEventListener("submit", event => {
  event.preventDefault();
  enabled = true;
  revision++;
  saveSvg.disabled = true;
  savePng.disabled = true;
  clearTimeout(timer);
  queuePreview();
});
function handleInput(event) {
  if (event.target.id === "palette-category") return;
  if (event.target.name === "units") return;
  if (event.target.id === "parabolic-slider") {
    form.elements.parabolic_intensity.value = event.target.value;
  } else if (event.target.id === "parabolic-apex-slider") {
    form.elements.parabolic_apex.value = event.target.value;
  }
  if (event.target.name.endsWith("_priority")) {
    updatePriorityControls();
    updatePriorityOrder();
  }
  refreshControls();
  invalidate();
}
form.addEventListener("input", handleInput);
appearanceDetails.addEventListener("input", handleInput);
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
    if (currentOutputId) {
      presetFilename.value = `${currentOutputId}.cfg`;
    } else {
      const result = await request("/api/suggest-preset", {out_dir: outputFolder.value});
      presetFilename.value = result.filename;
    }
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
    const result = await request("/api/save-preset", {settings: collect(), filename: presetFilename.value.trim()});
    presetDialog.close();
    saveStatus.textContent = `Saved ${result.filename}.`;
    await refreshPresets(result.filename);
  } catch (error) { presetError.textContent = error.message; }
  finally { button.disabled = false; }
});

function addPngResolution(bytes, dpi) {
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  const chunks = [bytes.slice(0, 8)];
  let offset = 8;
  let insertionIndex = -1;
  while (offset + 12 <= bytes.length) {
    const length = view.getUint32(offset);
    const type = String.fromCharCode(...bytes.slice(offset + 4, offset + 8));
    const end = offset + length + 12;
    if (end > bytes.length) throw new Error("The browser returned an invalid PNG.");
    if (type !== "pHYs") {
      if (type === "IDAT" && insertionIndex < 0) insertionIndex = chunks.length;
      chunks.push(bytes.slice(offset, end));
    }
    offset = end;
    if (type === "IEND") break;
  }
  if (insertionIndex < 0) throw new Error("The browser returned an invalid PNG.");
  const resolution = new Uint8Array(21);
  const resolutionView = new DataView(resolution.buffer);
  resolutionView.setUint32(0, 9);
  resolution.set([112, 72, 89, 115], 4);
  const pixelsPerMeter = Math.round(dpi / 0.0254);
  resolutionView.setUint32(8, pixelsPerMeter);
  resolutionView.setUint32(12, pixelsPerMeter);
  resolution[16] = 1;
  let crc = 0xFFFFFFFF;
  for (const byte of resolution.slice(4, 17)) {
    crc ^= byte;
    for (let bit = 0; bit < 8; bit++) {
      crc = (crc >>> 1) ^ ((crc & 1) ? 0xEDB88320 : 0);
    }
  }
  resolutionView.setUint32(17, (crc ^ 0xFFFFFFFF) >>> 0);
  chunks.splice(insertionIndex, 0, resolution);
  const result = new Uint8Array(chunks.reduce((sum, chunk) => sum + chunk.length, 0));
  let cursor = 0;
  for (const chunk of chunks) {
    result.set(chunk, cursor);
    cursor += chunk.length;
  }
  return new Blob([result], {type: "image/png"});
}

function encodeHeaderValue(value) {
  let binary = "";
  for (const byte of new TextEncoder().encode(value)) binary += String.fromCharCode(byte);
  return btoa(binary);
}

async function makePng(svg, settings) {
  const viewBox = svg.viewBox.baseVal;
  const pixelsPerUnit = settings.units === "mm" ? 300 / 25.4 : 300;
  const width = Math.round(viewBox.width * pixelsPerUnit);
  const height = Math.round(viewBox.height * pixelsPerUnit);
  if (width <= 0 || height <= 0 || width > 12000 || height > 12000 || width * height > 80000000) {
    throw new Error("This layout is too large to export as a 300 DPI PNG.");
  }
  const imageUrl = URL.createObjectURL(new Blob([svg.outerHTML], {type: "image/svg+xml"}));
  try {
    const image = new Image();
    const loaded = new Promise((resolve, reject) => {
      image.onload = resolve;
      image.onerror = () => reject(new Error("Could not render the preview as a PNG."));
    });
    image.src = imageUrl;
    await loaded;
    const canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;
    const context = canvas.getContext("2d");
    if (!context) throw new Error("PNG rendering is unavailable in this browser.");
    context.drawImage(image, 0, 0, width, height);
    const encoded = await new Promise(resolve => canvas.toBlob(resolve, "image/png"));
    if (!encoded) throw new Error("The browser could not encode the PNG image.");
    const blob = addPngResolution(new Uint8Array(await encoded.arrayBuffer()), 300);
    if (blob.size > 64 * 1024 * 1024) throw new Error("The PNG image exceeds the 64 MB save limit.");
    return blob;
  } finally {
    URL.revokeObjectURL(imageUrl);
  }
}

savePng.addEventListener("click", async () => {
  if (!lastSettings || !lastPreviews?.combined) return;
  savePng.disabled = true;
  saveSvg.disabled = true;
  try {
    saveStatus.textContent = "Rendering 300 DPI PNG…";
    const png = await makePng(lastPreviews.combined, lastSettings);
    const response = await fetch("/api/save-png", {
      method: "POST",
      headers: {
        "Content-Type": "image/png",
        "X-Dashboard-Token": token,
        "X-Output-Directory-Base64": encodeHeaderValue(outputFolder.value),
        ...(currentOutputId ? {"X-Output-Id": currentOutputId} : {}),
      },
      body: png,
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || "PNG save failed");
    saveStatus.textContent = result.message;
  } catch (error) {
    saveStatus.textContent = error.message;
  } finally {
    if (status.textContent === "Preview up to date.") {
      savePng.disabled = false;
      saveSvg.disabled = false;
    }
  }
});

saveSvg.addEventListener("click", async () => {
  if (!lastSettings || !confirm("Save the three SVG files and matching preset?")) return;
  saveSvg.disabled = true;
  savePng.disabled = true;
  try {
    saveStatus.textContent = "Saving SVGs…";
    const data = {...lastSettings, out_dir: outputFolder.value, output_id: currentOutputId || undefined};
    const result = await request("/api/save-svg", data);
    saveStatus.textContent = result.message;
    currentOutputId = result.id;
    await refreshPresets(`${result.id}.cfg`);
  } catch (error) { saveStatus.textContent = error.message; }
  finally {
    if (status.textContent === "Preview up to date.") {
      saveSvg.disabled = false;
      savePng.disabled = false;
    }
  }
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
  createColorControls();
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
  document.querySelector(".design-controls").inert = false;
  document.querySelector(".appearance-panel").inert = false;
  if (window.matchMedia("(max-width: 1200px)").matches) appearanceDetails.open = false;
}).catch(error => { status.textContent = error.message; });
