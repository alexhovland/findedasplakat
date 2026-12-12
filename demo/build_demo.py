"""Build the static demo for GitHub Pages: python -m demo.build_demo [output folder, default _site]"""

import json
import math
import random
import shutil
import sys
from datetime import datetime, timedelta, timezone
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from app.export import write_export
from app.server import CSP, STATIC

ROOT = Path(__file__).resolve().parent.parent
CENTER = (48.1372, 11.5755)
RADIUS_KM = 40
# Neutral names on purpose: made-up entries must never look like claims about a real company.
CATEGORIES = ["Show A", "Show B", "Andere"]
COLORS = ["#c0392b", "#1f6fb2", "#5f6b7a"]
NICKNAMES = ["Plakatfuchs", "Zaungast", "Laternenblick", "Isarspatz", "Stadtauge", "Nachteule", "Radlkurier"]
# A fixed seed and start date, so every build writes the same data.
SEED = 7
START = datetime(2026, 11, 2, 8, 0, tzinfo=timezone.utc)
COUNT = 25


def make_reports():
    rng = random.Random(SEED)
    reports = []
    for _ in range(COUNT):
        angle = rng.uniform(0, 2 * math.pi)
        km = 8 * math.sqrt(rng.random())
        lat = CENTER[0] + km * math.cos(angle) / 111
        lng = CENTER[1] + km * math.sin(angle) / (111 * math.cos(math.radians(CENTER[0])))
        reports.append({
            "id": f"{rng.getrandbits(128):032x}",
            "created_at": (START + timedelta(minutes=rng.randint(0, 28 * 24 * 60))).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "lat": round(lat, 6),
            "lng": round(lng, 6),
            "posters": rng.randint(1, 12),
            "category": rng.choices(CATEGORIES, weights=[5, 3, 2])[0],
            "nickname": rng.choice(NICKNAMES),
        })
    return sorted(reports, key=lambda r: r["created_at"])


def placeholder_photo(color):
    img = Image.new("RGB", (800, 600), color)
    draw = ImageDraw.Draw(img)
    draw.rectangle((60, 60, 740, 540), outline="white", width=8)
    draw.text((400, 300), "Beispielfoto", fill="white", anchor="mm", font=ImageFont.load_default(size=72))
    out = BytesIO()
    img.save(out, "JPEG", quality=80)
    return out.getvalue()


def demo_index():
    # Pages cannot send headers, so the CSP goes into the page. frame-ancestors only works as a header.
    csp = "; ".join(part for part in CSP.split("; ") if not part.startswith("frame-ancestors"))
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    tag = f'<meta http-equiv="Content-Security-Policy" content="{csp}">'
    return html.replace('<meta charset="utf-8">', f'<meta charset="utf-8">\n  {tag}', 1)


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def build(out):
    out = Path(out)
    shutil.copytree(STATIC, out / "static", dirs_exist_ok=True, ignore=shutil.ignore_patterns("index.html"))
    (out / "index.html").write_text(demo_index(), encoding="utf-8")

    reports = make_reports()
    photo_dir = out / "photos"
    photo_dir.mkdir(exist_ok=True)
    for r in reports:
        (photo_dir / f"{r['id']}.jpg").write_bytes(placeholder_photo(COLORS[CATEGORIES.index(r["category"])]))

    # The page asks for api/config and api/reports. As plain files they work without a server.
    (out / "api").mkdir(exist_ok=True)
    config = {"title": "Finde das Plakat (Demo)", "categories": CATEGORIES,
              "center": list(CENTER), "radius_km": RADIUS_KM, "demo": True}
    write_json(out / "api" / "config", config)
    write_json(out / "api" / "reports", reports)

    # Same names as demoExportName in logic.js.
    exports = [("demo-export.zip", reports)]
    exports += [(f"demo-export-{i}.zip", [r for r in reports if r["category"] == c]) for i, c in enumerate(CATEGORIES)]
    for name, subset in exports:
        with open(out / name, "wb") as f:
            write_export(f, subset, photo_dir)


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else ROOT / "_site")
