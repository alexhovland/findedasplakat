import pytest

from app.settings import load_settings


def test_defaults_work_without_config():
    settings = load_settings({})
    assert settings["categories"] == ["Zirkus Krone", "Cavalluna", "Andere"]
    assert settings["admin_key"] == ""
    assert settings["trust_proxy"] is False


def test_categories_come_from_config():
    settings = load_settings({"CATEGORIES": " Zirkus Krone , Cavalluna ,, "})
    assert settings["categories"] == ["Zirkus Krone", "Cavalluna"]


@pytest.mark.parametrize("key", ["short", "x" * 30 + " $", "ä" * 30])
def test_weak_or_odd_admin_key_stops_the_start(key):
    with pytest.raises(ValueError):
        load_settings({"ADMIN_KEY": key})
