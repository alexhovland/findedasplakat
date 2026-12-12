import csv
import io
import json
import zipfile
from pathlib import Path

COLUMNS = ["id", "zeit_utc", "kategorie", "anzahl_plakate", "breitengrad", "laengengrad", "spitzname", "foto", "karte"]


def map_link(lat, lng):
    return f"https://www.openstreetmap.org/?mlat={lat}&mlon={lng}#map=19/{lat}/{lng}"


def rows(reports):
    for r in reports:
        yield [r["id"], r["created_at"], r["category"], r["posters"], r["lat"], r["lng"],
               r["nickname"], f"fotos/{r['id']}.jpg", map_link(r["lat"], r["lng"])]


def to_csv(reports):
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(COLUMNS)
    writer.writerows(rows(reports))
    # The BOM tells Excel the file is UTF-8, so umlauts show right.
    return "﻿" + buf.getvalue()


def to_geojson(reports):
    features = [
        {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [row[5], row[4]]},
            "properties": dict(zip(COLUMNS, row)),
        }
        for row in rows(reports)
    ]
    return json.dumps({"type": "FeatureCollection", "features": features}, ensure_ascii=False, indent=1)


def write_export(out, reports, photo_dir):
    """Write a ZIP with a table, a map file and all photos of the given reports."""
    photo_dir = Path(photo_dir)
    with zipfile.ZipFile(out, "w") as zf:
        zf.writestr("plakate.csv", to_csv(reports), compress_type=zipfile.ZIP_DEFLATED)
        zf.writestr("plakate.geojson", to_geojson(reports), compress_type=zipfile.ZIP_DEFLATED)
        for r in reports:
            photo = photo_dir / f"{r['id']}.jpg"
            if photo.exists():
                # JPEGs are already compressed, so they are stored as they are.
                zf.write(photo, f"fotos/{r['id']}.jpg")
