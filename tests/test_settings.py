import importlib

import pytest

from app.settings import load_settings, read_env_file


def test_defaults_work_without_config():
    settings = load_settings({})
    assert settings["categories"] == ["Zirkus Krone", "Cavalluna", "Andere"]
    assert settings["admin_key"] == ""
    # Without a proxy in front, a visitor could fake this header. So it is off by default.
    assert settings["client_ip_header"] == ""


def test_env_file_is_read_without_comments(tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text("# comment\n\nSITE_TITLE = Plakate München\nCATEGORIES=A,B\nbroken line\n", encoding="utf-8")
    assert read_env_file(env_file) == {"SITE_TITLE": "Plakate München", "CATEGORIES": "A,B"}
    assert read_env_file(tmp_path / "missing") == {}


def test_wsgi_entry_builds_the_app(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.delenv("ADMIN_KEY", raising=False)
    wsgi = importlib.import_module("wsgi")
    assert wsgi.application.test_client().get("/api/config").status_code == 200
    assert (tmp_path / "reports.db").exists()


def test_categories_come_from_config():
    settings = load_settings({"CATEGORIES": " Zirkus Krone , Cavalluna ,, "})
    assert settings["categories"] == ["Zirkus Krone", "Cavalluna"]


@pytest.mark.parametrize("key", ["short", "x" * 30 + " $", "ä" * 30])
def test_weak_or_odd_admin_key_stops_the_start(key):
    with pytest.raises(ValueError):
        load_settings({"ADMIN_KEY": key})
