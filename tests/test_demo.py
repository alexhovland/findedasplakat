import json
import zipfile

import pytest

from app.rules import distance_km
from demo.build_demo import CATEGORIES, CENTER, RADIUS_KM, build


@pytest.fixture(scope="module")
def site(tmp_path_factory):
    out = tmp_path_factory.mktemp("site")
    build(out)
    return out


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def photo_count(zip_path):
    with zipfile.ZipFile(zip_path) as zf:
        return len([name for name in zf.namelist() if name.startswith("fotos/")])


def test_config_marks_the_demo(site):
    config = read_json(site / "api" / "config")
    assert config["demo"] is True
    assert config["categories"] == CATEGORIES


def test_reports_are_inside_the_area_and_have_photos(site):
    reports = read_json(site / "api" / "reports")
    assert len(reports) == 25
    for r in reports:
        assert r["category"] in CATEGORIES
        assert 1 <= r["posters"] <= 12
        assert distance_km((r["lat"], r["lng"]), CENTER) <= RADIUS_KM
        assert (site / "photos" / f"{r['id']}.jpg").exists()


# Made-up entries under a real company name could be read as real claims about it.
def test_demo_uses_no_real_company_names(site):
    text = (site / "api" / "reports").read_text(encoding="utf-8") + (site / "api" / "config").read_text(encoding="utf-8")
    assert "Krone" not in text
    assert "Cavalluna" not in text


def test_every_build_gives_the_same_data(tmp_path):
    build(tmp_path / "a")
    build(tmp_path / "b")
    assert (tmp_path / "a" / "api" / "reports").read_bytes() == (tmp_path / "b" / "api" / "reports").read_bytes()


def test_page_has_csp_and_only_relative_paths(site):
    html = (site / "index.html").read_text(encoding="utf-8")
    assert 'http-equiv="Content-Security-Policy"' in html
    assert "script-src 'self'" in html
    # frame-ancestors does nothing in a meta tag and browsers warn about it.
    assert "frame-ancestors" not in html
    assert 'src="/' not in html
    assert 'href="/' not in html
    assert (site / "static" / "app.js").exists()
    assert (site / "static" / "vendor" / "leaflet" / "leaflet.js").exists()


def test_exports_open_and_follow_the_category(site):
    reports = read_json(site / "api" / "reports")
    assert photo_count(site / "demo-export.zip") == len(reports)
    for i, category in enumerate(CATEGORIES):
        expected = sum(r["category"] == category for r in reports)
        assert photo_count(site / f"demo-export-{i}.zip") == expected
