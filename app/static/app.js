import {
  accuracyLabel,
  boundsAround,
  categoryClass,
  clampPosters,
  demoExportName,
  filterReports,
  formatDate,
  insideBounds,
  locationErrorText,
  newToken,
  postersLabel,
  ranking,
  readAdminKey,
  statsLabel,
} from "./logic.js";

const $ = (id) => document.getElementById(id);
const saved = window.localStorage;
const state = { config: null, reports: [], filter: "", photo: null, adminKey: "", draggedMap: false };
let map;
let pins;
let bounds;
let toastTimer;
let watchId = null;
let locateTimer;
let accuracyCircle = null;

// Every text from the server goes through textContent, never innerHTML.
function el(tag, className = "", text = "") {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text) node.textContent = text;
  return node;
}

function toast(message) {
  const box = $("toast");
  box.textContent = message;
  box.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => box.classList.remove("show"), 4000);
}

async function api(path, options = {}) {
  let res;
  try {
    res = await fetch(path, options);
  } catch {
    throw new Error("Keine Verbindung. Bitte prüfe dein Internet.");
  }
  if (res.ok) return res.status === 204 ? null : res.json();
  const body = await res.json().catch(() => ({}));
  const err = new Error(body.error || "Etwas ist schiefgelaufen. Bitte versuch es später nochmal.");
  err.status = res.status;
  throw err;
}

function token() {
  let value = saved.getItem("token");
  if (!value) {
    value = newToken();
    saved.setItem("token", value);
  }
  return value;
}

function myNickname() {
  return (saved.getItem("nickname") || "").toLocaleLowerCase("de");
}

// Map and pins

function setupMap() {
  bounds = boundsAround(state.config.center, state.config.radius_km);
  map = L.map("map", { maxBounds: L.latLngBounds(bounds).pad(0.2), minZoom: 9 }).setView(state.config.center, 12);
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
  }).addTo(map);
  pins = L.layerGroup().addTo(map);
  map.on("dragstart", () => {
    state.draggedMap = true;
  });
}

function renderPins() {
  pins.clearLayers();
  const visible = filterReports(state.reports, state.filter);
  for (const report of visible) {
    const icon = L.divIcon({
      className: `pin ${categoryClass(state.config.categories, report.category)}`,
      html: el("span", "", String(report.posters)),
      iconSize: [34, 34],
    });
    L.marker([report.lat, report.lng], { icon, title: postersLabel(report.posters) })
      .bindPopup(() => popupFor(report), { minWidth: 240, maxWidth: 260 })
      .addTo(pins);
  }
  $("stats").textContent = statsLabel(visible);
}

function canDelete(report) {
  return state.config.demo || state.adminKey || report.nickname.toLocaleLowerCase("de") === myNickname();
}

function popupFor(report) {
  const box = el("div", "popup");
  const link = el("a");
  link.href = report.photoUrl || `photos/${report.id}.jpg`;
  link.target = "_blank";
  link.rel = "noopener";
  const img = el("img", "popup-photo");
  img.src = link.href;
  img.alt = "Foto der Plakate";
  link.append(img);
  const meta = `${report.category} · ${formatDate(report.created_at)} · von ${report.nickname}`;
  box.append(link, el("p", "popup-count", postersLabel(report.posters)), el("p", "popup-meta", meta));
  if (canDelete(report)) {
    const remove = el("button", "link danger", "Eintrag löschen");
    remove.type = "button";
    remove.addEventListener("click", () => deleteReport(report));
    box.append(remove);
  }
  return box;
}

async function deleteReport(report) {
  if (!confirm("Diesen Eintrag wirklich löschen?")) return;
  const headers = { "X-Token": token() };
  if (state.adminKey) headers["X-Admin-Key"] = state.adminKey;
  try {
    if (!state.config.demo) await api(`api/reports/${report.id}`, { method: "DELETE", headers });
    state.reports = state.reports.filter((r) => r.id !== report.id);
    map.closePopup();
    renderPins();
    toast("Eintrag gelöscht.");
  } catch (err) {
    toast(err.message);
  }
}

async function loadReports() {
  state.reports = await api("api/reports");
  renderPins();
}

// Filter by category

function renderFilters() {
  const box = $("filters");
  box.replaceChildren();
  const options = [["", "Alle"], ...state.config.categories.map((c) => [c, c])];
  for (const [value, label] of options) {
    const chip = el("button", value ? `chip ${categoryClass(state.config.categories, value)}` : "chip all", label);
    chip.type = "button";
    chip.setAttribute("aria-pressed", String(value === state.filter));
    chip.addEventListener("click", () => setFilter(value));
    box.append(chip);
  }
  $("export").textContent = `Export: ${state.filter || "Alle"}`;
}

function setFilter(value) {
  state.filter = value;
  renderFilters();
  renderPins();
}

// Upload steps: photo, details, place

function showStep(id) {
  for (const sheet of document.querySelectorAll(".sheet")) sheet.hidden = sheet.id !== id;
  $("bar").hidden = Boolean(id);
  document.body.classList.toggle("placing", id === "step-place");
  if (id !== "step-place") clearLocation();
  map.invalidateSize();
}

function closeSteps() {
  showStep("");
  state.photo = null;
}

// Phones take photos of 5 MB or more. A smaller copy uploads fast on mobile data.
// The server cleans the photo again, this only saves time.
async function shrinkPhoto(file) {
  try {
    const bitmap = await createImageBitmap(file, { imageOrientation: "from-image" });
    const scale = Math.min(1, 1600 / Math.max(bitmap.width, bitmap.height));
    const canvas = document.createElement("canvas");
    canvas.width = Math.round(bitmap.width * scale);
    canvas.height = Math.round(bitmap.height * scale);
    canvas.getContext("2d").drawImage(bitmap, 0, 0, canvas.width, canvas.height);
    bitmap.close();
    const blob = await new Promise((resolve) => canvas.toBlob(resolve, "image/jpeg", 0.85));
    return blob || file;
  } catch {
    return file;
  }
}

// Two inputs, because Android's photo picker offers no camera. Only the "capture" attribute opens it there.
function openPicker(id) {
  const input = $(id);
  input.value = "";
  input.click();
}

async function photoChosen(event) {
  const file = event.target.files[0];
  if (!file) return;
  state.photo = await shrinkPhoto(file);
  const preview = $("preview");
  if (preview.src.startsWith("blob:")) URL.revokeObjectURL(preview.src);
  preview.src = URL.createObjectURL(state.photo);
  $("posters").value = "1";
  $("nickname").value = saved.getItem("nickname") || "";
  const wanted = [state.filter, saved.getItem("category")].find((c) => state.config.categories.includes(c));
  $("category").value = wanted || state.config.categories[0];
  showStep("step-details");
}

function startPlacing() {
  $("posters").value = clampPosters($("posters").value);
  if ($("nickname").value.trim().length < 2) {
    toast("Bitte gib einen Spitznamen mit mindestens 2 Zeichen ein.");
    $("nickname").focus();
    return;
  }
  map.closePopup();
  showStep("step-place");
  state.draggedMap = false;
  goToMyPosition(false);
}

function stopLocating() {
  if (watchId !== null) navigator.geolocation.clearWatch(watchId);
  watchId = null;
  clearTimeout(locateTimer);
  $("locate").disabled = false;
  $("locate").textContent = "Zu meinem Standort";
}

function clearLocation() {
  stopLocating();
  if (accuracyCircle) accuracyCircle.remove();
  accuracyCircle = null;
  $("accuracy").textContent = "";
}

function showAccuracy(here, meters) {
  if (accuracyCircle) accuracyCircle.setLatLng(here).setRadius(meters);
  else accuracyCircle = L.circle(here, { radius: meters, interactive: false, weight: 1, fillOpacity: 0.12 }).addTo(map);
  $("accuracy").textContent = accuracyLabel(meters);
}

// Phones often give a rough position first and a better one a few seconds later.
// So the position is watched for up to 10 seconds and the map follows every better fix.
function goToMyPosition(force) {
  if (!navigator.geolocation) {
    toast("Dein Browser gibt keinen Standort her. Schiebe die Karte zum Ort.");
    return;
  }
  stopLocating();
  if (force) state.draggedMap = false;
  $("locate").disabled = true;
  $("locate").textContent = "Suche Standort …";
  let best = Infinity;
  locateTimer = setTimeout(stopLocating, 10000);
  watchId = navigator.geolocation.watchPosition(
    (pos) => {
      const { latitude, longitude, accuracy } = pos.coords;
      if (accuracy >= best) return;
      best = accuracy;
      const here = [latitude, longitude];
      if (!insideBounds(here, bounds)) {
        stopLocating();
        toast("Du bist gerade nicht in München. Schiebe die Karte zum Ort.");
        return;
      }
      showAccuracy(here, accuracy);
      // Do not pull the map away once the person moved it by hand. No animation, because
      // Leaflet drops a new view that arrives while the last zoom is still animating.
      if (!state.draggedMap) map.setView(here, accuracy > 100 ? 16 : 18, { animate: false });
      if (accuracy <= 20) stopLocating();
    },
    (err) => {
      stopLocating();
      toast(locationErrorText(err.code));
    },
    { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 },
  );
}

// The demo on GitHub Pages has no server. New entries only live in this tab.
function saveReport(form) {
  if (!state.config.demo) return api("api/reports", { method: "POST", body: form });
  return {
    id: newToken().slice(0, 32),
    created_at: new Date().toISOString(),
    lat: Number(form.get("lat")),
    lng: Number(form.get("lng")),
    posters: Number(form.get("posters")),
    category: form.get("category"),
    nickname: form.get("nickname").trim().replace(/\s+/g, " "),
    photoUrl: URL.createObjectURL(form.get("photo")),
  };
}

async function send() {
  const button = $("send");
  const center = map.getCenter();
  const form = new FormData();
  form.append("photo", state.photo, "foto.jpg");
  form.append("posters", String(clampPosters($("posters").value)));
  form.append("category", $("category").value);
  form.append("nickname", $("nickname").value);
  form.append("token", token());
  form.append("lat", center.lat.toFixed(6));
  form.append("lng", center.lng.toFixed(6));
  button.disabled = true;
  button.textContent = "Wird gesendet …";
  try {
    const report = await saveReport(form);
    saved.setItem("nickname", report.nickname);
    saved.setItem("category", report.category);
    state.reports.push(report);
    closeSteps();
    if (state.filter && state.filter !== report.category) setFilter(report.category);
    else renderPins();
    toast(`Danke! ${postersLabel(report.posters)} gespeichert.`);
  } catch (err) {
    toast(err.message);
    if (err.status === 409) {
      showStep("step-details");
      $("nickname").focus();
    }
  } finally {
    button.disabled = false;
    button.textContent = "Senden";
  }
}

// Ranking

function openRanking() {
  const list = $("ranking-list");
  list.replaceChildren();
  const rows = ranking(filterReports(state.reports, state.filter));
  for (const row of rows) {
    const item = el("li", row.nickname.toLocaleLowerCase("de") === myNickname() ? "me" : "");
    item.append(el("span", "name", row.nickname), el("span", "count", postersLabel(row.posters)));
    list.append(item);
  }
  $("ranking-empty").hidden = rows.length > 0;
  $("ranking-title").textContent = state.filter ? `Rangliste: ${state.filter}` : "Rangliste";
  $("ranking").showModal();
}

// Admin mode: export and delete. The key comes once in the link after # and is never sent in a URL.

async function setupAdmin() {
  if (state.config.demo) return;
  const fromLink = readAdminKey(location.hash);
  if (location.hash.startsWith("#admin=")) history.replaceState(null, "", location.pathname);
  const key = fromLink || saved.getItem("adminKey");
  if (!key) return;
  try {
    await api("api/admin", { headers: { "X-Admin-Key": key } });
    state.adminKey = key;
    saved.setItem("adminKey", key);
    if (fromLink) toast("Admin-Modus ist aktiv.");
  } catch (err) {
    if (err.status === 403) {
      saved.removeItem("adminKey");
      toast("Der Admin-Schlüssel stimmt nicht.");
    }
  }
  showAdmin();
}

function showAdmin() {
  $("export").hidden = !(state.adminKey || state.config.demo);
  $("admin-off").hidden = !state.adminKey;
}

function adminOff() {
  state.adminKey = "";
  saved.removeItem("adminKey");
  showAdmin();
  $("info").close();
  toast("Admin-Modus beendet.");
}

function exportData() {
  if (state.config.demo) {
    location.assign(demoExportName(state.config.categories, state.filter));
    return;
  }
  $("export-key").value = state.adminKey;
  $("export-category").value = state.filter;
  $("export-form").submit();
  $("export-key").value = "";
}

// Start

function fillCategories() {
  const select = $("category");
  for (const name of state.config.categories) select.append(new Option(name, name));
  $("category-field").hidden = state.config.categories.length < 2;
}

function bindEvents() {
  $("camera").addEventListener("click", () => openPicker("camera-input"));
  $("gallery").addEventListener("click", () => openPicker("gallery-input"));
  $("camera-input").addEventListener("change", photoChosen);
  $("gallery-input").addEventListener("change", photoChosen);
  $("minus").addEventListener("click", () => {
    $("posters").value = clampPosters(Number($("posters").value) - 1);
  });
  $("plus").addEventListener("click", () => {
    $("posters").value = clampPosters(Number($("posters").value) + 1);
  });
  $("details-cancel").addEventListener("click", closeSteps);
  $("details-next").addEventListener("click", startPlacing);
  $("place-back").addEventListener("click", () => showStep("step-details"));
  $("locate").addEventListener("click", () => goToMyPosition(true));
  $("send").addEventListener("click", send);
  $("ranking-open").addEventListener("click", openRanking);
  $("export").addEventListener("click", exportData);
  $("admin-off").addEventListener("click", adminOff);
  $("info-open").addEventListener("click", () => $("info").showModal());
  $("info").addEventListener("close", () => saved.setItem("infoSeen", "1"));
  // Pasting the admin link into a tab that is already open only changes the part after #.
  window.addEventListener("hashchange", setupAdmin);
  // Coming back to the tab shows what others uploaded in the meantime.
  document.addEventListener("visibilitychange", () => {
    if (!document.hidden && !state.config.demo) loadReports().catch(() => {});
  });
}

async function start() {
  state.config = await api("api/config");
  document.title = state.config.title;
  $("title").textContent = state.config.title;
  $("demo-banner").hidden = !state.config.demo;
  setupMap();
  fillCategories();
  renderFilters();
  bindEvents();
  if (!saved.getItem("infoSeen")) $("info").showModal();
  await loadReports();
  await setupAdmin();
  showAdmin();
}

start().catch((err) => toast(err.message));
