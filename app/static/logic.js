// Pure functions without DOM access, so they can be tested with node --test.

export const MAX_POSTERS = 100;

export function filterReports(reports, category) {
  return category ? reports.filter((r) => r.category === category) : reports;
}

export function ranking(reports) {
  const byName = new Map();
  for (const r of reports) {
    const row = byName.get(r.nickname) ?? { nickname: r.nickname, posters: 0, places: 0 };
    row.posters += r.posters;
    row.places += 1;
    byName.set(r.nickname, row);
  }
  return [...byName.values()].sort(
    (a, b) => b.posters - a.posters || b.places - a.places || a.nickname.localeCompare(b.nickname, "de"),
  );
}

export function postersLabel(n) {
  return n === 1 ? "1 Plakat" : `${n} Plakate`;
}

export function statsLabel(reports) {
  const posters = reports.reduce((sum, r) => sum + r.posters, 0);
  const places = reports.length;
  return `${postersLabel(posters)} an ${places} ${places === 1 ? "Ort" : "Orten"}`;
}

export function categoryClass(categories, category) {
  const i = categories.indexOf(category);
  return i < 0 ? "cat-x" : `cat-${i % 6}`;
}

export function clampPosters(value) {
  const n = Math.round(Number(value));
  return Number.isFinite(n) ? Math.min(MAX_POSTERS, Math.max(1, n)) : 1;
}

// Must match the file names written by demo/build_demo.py.
export function demoExportName(categories, category) {
  const i = categories.indexOf(category);
  return i < 0 ? "demo-export.zip" : `demo-export-${i}.zip`;
}

export function readAdminKey(hash) {
  const match = /^#admin=([A-Za-z0-9_-]{24,})$/.exec(hash || "");
  return match ? match[1] : null;
}

export function newToken() {
  const bytes = crypto.getRandomValues(new Uint8Array(32));
  return Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
}

export function formatDate(iso) {
  return new Date(iso).toLocaleDateString("de-DE", {
    timeZone: "Europe/Berlin",
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  });
}

export function accuracyLabel(meters) {
  const m = Math.round(meters);
  return m > 30 ? `Standort ungenau (± ${m} m). Bitte prüfe die Nadel.` : `Standort auf ± ${m} m genau.`;
}

// Codes from the Geolocation API: 1 blocked, 2 not available, 3 too slow.
export function locationErrorText(code) {
  if (code === 1) return "Standortzugriff ist blockiert. Erlaube ihn in den Browser-Einstellungen oder schiebe die Karte zum Ort.";
  if (code === 3) return "Die Standortsuche dauert zu lange. Schiebe die Karte zum Ort.";
  return "Standort nicht gefunden. Schiebe die Karte zum Ort.";
}

export function boundsAround([lat, lng], radiusKm) {
  const dLat = radiusKm / 111;
  const dLng = radiusKm / (111 * Math.cos((lat * Math.PI) / 180));
  return [[lat - dLat, lng - dLng], [lat + dLat, lng + dLng]];
}

export function insideBounds([lat, lng], [[south, west], [north, east]]) {
  return lat >= south && lat <= north && lng >= west && lng <= east;
}
