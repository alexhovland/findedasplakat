import io
import zipfile

import pytest
from helpers import ADMIN_KEY, TOKEN_A, TOKEN_B, image_bytes, report_form
from PIL import Image

from app.server import create_app
from app.settings import load_settings


def test_page_and_config_load(client):
    page = client.get("/")
    assert page.status_code == 200
    # Relative paths, so the same page also works on GitHub Pages under /findedasplakat/.
    assert b'src="/' not in page.data
    assert b'href="/' not in page.data
    config = client.get("/api/config").get_json()
    assert config["categories"] == ["Zirkus Krone", "Cavalluna", "Andere"]
    assert config["center"] == [48.1372, 11.5755]


# Android's photo picker has no camera. Only capture opens the camera there, so the gallery needs its own input.
def test_page_has_camera_and_gallery_inputs(client):
    html = client.get("/").data.decode()
    assert '<input id="camera-input" type="file" accept="image/*" capture="environment" hidden>' in html
    assert '<input id="gallery-input" type="file" accept="image/*" hidden>' in html
    assert 'id="gallery"' in html


def test_upload_shows_up_on_map(client, post_report):
    res = post_report()
    assert res.status_code == 201
    report = res.get_json()
    assert report["posters"] == 3
    assert report["category"] == "Cavalluna"
    assert report["nickname"] == "Spürnase"
    assert client.get("/api/reports").get_json() == [report]


def test_uploaded_photo_is_served_without_metadata(client, post_report):
    exif = Image.Exif()
    exif[0x010F] = "SecretPhoneMaker"
    report = post_report(photo=(io.BytesIO(image_bytes(exif=exif)), "f.jpg")).get_json()
    res = client.get(f"/photos/{report['id']}.jpg")
    assert res.status_code == 200
    assert res.mimetype == "image/jpeg"
    assert b"SecretPhoneMaker" not in res.data


@pytest.mark.parametrize(
    "fields",
    [
        {"posters": "0"},
        {"posters": "abc"},
        {"lat": "52.52", "lng": "13.405"},
        {"category": "Unbekannt"},
        {"nickname": "x"},
        {"token": "short"},
        {"photo": None},
        {"photo": (io.BytesIO(b"no image"), "f.jpg")},
    ],
)
def test_upload_rejects_bad_input(client, post_report, fields):
    res = post_report(**fields)
    assert res.status_code == 400
    assert res.get_json()["error"]
    assert client.get("/api/reports").get_json() == []


def test_upload_too_big_is_rejected(post_report):
    res = post_report(photo=(io.BytesIO(b"0" * (16 * 1024 * 1024)), "f.jpg"))
    assert res.status_code == 413
    assert res.get_json()["error"]


def test_nickname_belongs_to_the_first_device(post_report):
    assert post_report(token=TOKEN_A).status_code == 201
    assert post_report(token=TOKEN_B, nickname="spürnase").status_code == 409


def test_same_device_keeps_first_spelling(post_report):
    post_report(nickname="Spürnase")
    assert post_report(nickname="SPÜRNASE").get_json()["nickname"] == "Spürnase"


def test_too_many_uploads_from_one_address(make_client):
    client = make_client(UPLOADS_PER_HOUR="2")
    assert client.post("/api/reports", data=report_form()).status_code == 201
    assert client.post("/api/reports", data=report_form()).status_code == 201
    assert client.post("/api/reports", data=report_form()).status_code == 429


def test_too_many_uploads_in_total(make_client):
    client = make_client(UPLOADS_PER_HOUR_TOTAL="1")
    assert client.post("/api/reports", data=report_form()).status_code == 201
    res = client.post("/api/reports", data=report_form(), environ_base={"REMOTE_ADDR": "10.0.0.9"})
    assert res.status_code == 429


def test_behind_proxy_the_limit_uses_the_visitor_address(make_client):
    client = make_client(UPLOADS_PER_HOUR="1", CLIENT_IP_HEADER="X-Real-IP")

    def post(ip):
        return client.post("/api/reports", data=report_form(), headers={"X-Real-IP": ip})

    assert post("1.1.1.1").status_code == 201
    assert post("2.2.2.2").status_code == 201
    assert post("1.1.1.1").status_code == 429


def test_without_proxy_a_faked_header_is_ignored(make_client):
    client = make_client(UPLOADS_PER_HOUR="1")

    def post(ip):
        return client.post("/api/reports", data=report_form(), headers={"X-Real-IP": ip})

    assert post("1.1.1.1").status_code == 201
    assert post("2.2.2.2").status_code == 429


def test_owner_can_delete_own_report(client, post_report):
    rid = post_report().get_json()["id"]
    assert client.delete(f"/api/reports/{rid}", headers={"X-Token": TOKEN_A}).status_code == 204
    assert client.get("/api/reports").get_json() == []
    assert client.get(f"/photos/{rid}.jpg").status_code == 404


def test_others_cannot_delete(client, post_report):
    rid = post_report().get_json()["id"]
    assert client.delete(f"/api/reports/{rid}", headers={"X-Token": TOKEN_B}).status_code == 403
    assert client.delete(f"/api/reports/{rid}").status_code == 403
    wrong = {"X-Admin-Key": "wrong-key-0123456789abcdefgh"}
    assert client.delete(f"/api/reports/{rid}", headers=wrong).status_code == 403
    assert len(client.get("/api/reports").get_json()) == 1


def test_admin_can_delete_any_report(client, post_report):
    rid = post_report().get_json()["id"]
    assert client.delete(f"/api/reports/{rid}", headers={"X-Admin-Key": ADMIN_KEY}).status_code == 204


def test_delete_unknown_report(client):
    headers = {"X-Admin-Key": ADMIN_KEY}
    assert client.delete("/api/reports/" + "f" * 32, headers=headers).status_code == 404
    assert client.delete("/api/reports/not-an-id", headers=headers).status_code == 404


def test_admin_check(client):
    assert client.get("/api/admin", headers={"X-Admin-Key": ADMIN_KEY}).status_code == 204
    assert client.get("/api/admin", headers={"X-Admin-Key": "nope"}).status_code == 403
    assert client.get("/api/admin").status_code == 403


def test_admin_is_off_without_key(tmp_path):
    client = create_app(load_settings({"DATA_DIR": str(tmp_path)})).test_client()
    assert client.get("/api/admin", headers={"X-Admin-Key": ""}).status_code == 403
    assert client.post("/api/export", data={"key": ""}).status_code == 403


def test_export_needs_admin_key(client, post_report):
    post_report()
    assert client.post("/api/export", data={"key": "wrong"}).status_code == 403
    assert client.post("/api/export").status_code == 403


def photo_names(res):
    with zipfile.ZipFile(io.BytesIO(res.data)) as zf:
        return [name for name in zf.namelist() if name.startswith("fotos/")]


def test_export_all_or_one_category(client, post_report):
    post_report(category="Zirkus Krone")
    post_report(category="Cavalluna")

    res = client.post("/api/export", data={"key": ADMIN_KEY, "category": ""})
    assert res.status_code == 200
    assert res.mimetype == "application/zip"
    assert "alle" in res.headers["Content-Disposition"]
    assert len(photo_names(res)) == 2

    res = client.post("/api/export", data={"key": ADMIN_KEY, "category": "Zirkus Krone"})
    assert "zirkus-krone" in res.headers["Content-Disposition"]
    assert len(photo_names(res)) == 1


def test_export_rejects_unknown_category(client):
    assert client.post("/api/export", data={"key": ADMIN_KEY, "category": "x"}).status_code == 400


def test_pages_send_security_headers(client):
    headers = client.get("/").headers
    assert "default-src 'self'" in headers["Content-Security-Policy"]
    assert "script-src 'self'" in headers["Content-Security-Policy"]
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["X-Frame-Options"] == "DENY"
    assert headers["Strict-Transport-Security"].startswith("max-age=")


def test_api_answers_are_not_cached(client):
    assert client.get("/api/reports").headers["Cache-Control"] == "no-store"


@pytest.mark.parametrize("name", ["reports.db", "..%2Freports.db", "abc.jpg", "A" * 32 + ".jpg"])
def test_photo_route_only_serves_photo_names(client, name):
    assert client.get(f"/photos/{name}").status_code == 404
