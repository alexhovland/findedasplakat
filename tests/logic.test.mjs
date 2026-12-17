import assert from "node:assert/strict";
import { test } from "node:test";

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
} from "../app/static/logic.js";

const reports = [
  { nickname: "Anna", posters: 3, category: "Zirkus Krone" },
  { nickname: "Ben", posters: 5, category: "Cavalluna" },
  { nickname: "Anna", posters: 4, category: "Cavalluna" },
];

test("filter by category, empty filter keeps all", () => {
  assert.equal(filterReports(reports, "").length, 3);
  assert.deepEqual(filterReports(reports, "Cavalluna").map((r) => r.nickname), ["Ben", "Anna"]);
});

test("ranking sums posters per nickname, most first", () => {
  assert.deepEqual(ranking(reports), [
    { nickname: "Anna", posters: 7, places: 2 },
    { nickname: "Ben", posters: 5, places: 1 },
  ]);
});

test("ranking ties go to more places, then to the name", () => {
  const tie = [
    { nickname: "Zoe", posters: 4 },
    { nickname: "Max", posters: 2 },
    { nickname: "Max", posters: 2 },
    { nickname: "Ali", posters: 4 },
  ];
  assert.deepEqual(ranking(tie).map((r) => r.nickname), ["Max", "Ali", "Zoe"]);
});

test("labels in German", () => {
  assert.equal(postersLabel(1), "1 Plakat");
  assert.equal(postersLabel(2), "2 Plakate");
  assert.equal(statsLabel(reports), "12 Plakate an 3 Orten");
  assert.equal(statsLabel(reports.slice(0, 1)), "3 Plakate an 1 Ort");
});

test("each category gets its own color class", () => {
  const categories = ["Zirkus Krone", "Cavalluna", "Andere"];
  assert.equal(categoryClass(categories, "Cavalluna"), "cat-1");
  assert.equal(categoryClass(categories, "Gelöscht"), "cat-x");
});

test("poster count stays between 1 and 100", () => {
  assert.equal(clampPosters("7"), 7);
  assert.equal(clampPosters(0), 1);
  assert.equal(clampPosters(500), 100);
  assert.equal(clampPosters("abc"), 1);
});

test("admin key is read from the link", () => {
  assert.equal(readAdminKey("#admin=abcdefghijklmnopqrstuvwx"), "abcdefghijklmnopqrstuvwx");
  assert.equal(readAdminKey("#admin=short"), null);
  assert.equal(readAdminKey("#admin=<script>alert(1)</script>xxxxxxxxx"), null);
  assert.equal(readAdminKey(""), null);
});

test("device token is long and random", () => {
  const a = newToken();
  assert.match(a, /^[0-9a-f]{64}$/);
  assert.notEqual(a, newToken());
});

test("dates use German format and Munich time", () => {
  assert.equal(formatDate("2026-12-31T23:30:00Z"), "01.01.2027");
});

test("demo export file follows the category filter", () => {
  const categories = ["Show A", "Show B", "Andere"];
  assert.equal(demoExportName(categories, ""), "demo-export.zip");
  assert.equal(demoExportName(categories, "Show B"), "demo-export-1.zip");
});

test("accuracy label warns when the position is rough", () => {
  assert.equal(accuracyLabel(12.4), "Standort auf ± 12 m genau.");
  assert.match(accuracyLabel(150), /ungenau \(± 150 m\)/);
});

test("each location error gets its own hint", () => {
  assert.match(locationErrorText(1), /blockiert/);
  assert.match(locationErrorText(3), /zu lange/);
  assert.match(locationErrorText(2), /nicht gefunden/);
});

test("area bounds contain the center but not Berlin", () => {
  const bounds = boundsAround([48.1372, 11.5755], 40);
  assert.ok(insideBounds([48.1372, 11.5755], bounds));
  assert.ok(insideBounds([48.4, 11.7], bounds));
  assert.ok(!insideBounds([52.52, 13.405], bounds));
});
