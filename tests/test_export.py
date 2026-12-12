import csv
import io
import json
import zipfile

from app.export import write_export

A = "a" * 32
B = "b" * 32
REPORTS = [
    {"id": A, "created_at": "2026-12-01T10:00:00Z", "lat": 48.1, "lng": 11.5,
     "posters": 3, "category": "Zirkus Krone", "nickname": "Jörg"},
    {"id": B, "created_at": "2026-12-02T11:00:00Z", "lat": 48.2, "lng": 11.6,
     "posters": 1, "category": "Cavalluna", "nickname": "Anna"},
]


def export(tmp_path, reports):
    (tmp_path / f"{A}.jpg").write_bytes(b"photo-a")
    (tmp_path / f"{B}.jpg").write_bytes(b"photo-b")
    out = io.BytesIO()
    write_export(out, reports, tmp_path)
    return zipfile.ZipFile(out)


def test_zip_has_table_map_file_and_photos(tmp_path):
    with export(tmp_path, REPORTS) as zf:
        assert sorted(zf.namelist()) == [f"fotos/{A}.jpg", f"fotos/{B}.jpg", "plakate.csv", "plakate.geojson"]
        assert zf.read(f"fotos/{A}.jpg") == b"photo-a"


def test_table_has_one_row_per_report(tmp_path):
    with export(tmp_path, REPORTS) as zf:
        raw = zf.read("plakate.csv")
    # The BOM makes Excel read the umlauts right.
    assert raw.startswith("﻿".encode())
    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))
    assert len(rows) == 2
    assert rows[0]["spitzname"] == "Jörg"
    assert rows[0]["kategorie"] == "Zirkus Krone"
    assert rows[0]["anzahl_plakate"] == "3"
    assert rows[0]["foto"] == f"fotos/{A}.jpg"
    assert rows[0]["karte"].startswith("https://www.openstreetmap.org/?mlat=48.1&mlon=11.5")


def test_map_file_is_geojson(tmp_path):
    with export(tmp_path, REPORTS) as zf:
        geo = json.loads(zf.read("plakate.geojson"))
    assert geo["type"] == "FeatureCollection"
    assert geo["features"][1]["geometry"]["coordinates"] == [11.6, 48.2]
    assert geo["features"][1]["properties"]["kategorie"] == "Cavalluna"


def test_only_given_reports_are_exported(tmp_path):
    with export(tmp_path, REPORTS[1:]) as zf:
        assert f"fotos/{A}.jpg" not in zf.namelist()
