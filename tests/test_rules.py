import pytest

from app import rules

MUNICH = (48.1372, 11.5755)


@pytest.mark.parametrize("text, expected", [("1", 1), ("12", 12), ("100", 100)])
def test_posters_accepts_1_to_100(text, expected):
    assert rules.clean_posters(text) == expected


@pytest.mark.parametrize("text", [None, "", "0", "-1", "101", "1000", "2.5", "abc", " 3", "²", "１"])
def test_posters_rejects_everything_else(text):
    assert rules.clean_posters(text) is None


@pytest.mark.parametrize(
    "text, expected",
    [("Anna", "Anna"), ("  Jörg   Müller ", "Jörg Müller"), ("x_1.2-3", "x_1.2-3"), ("42", "42")],
)
def test_nickname_is_trimmed(text, expected):
    assert rules.clean_nickname(text) == expected


# A leading = + - @ would turn the nickname into a formula when the export is opened in Excel.
@pytest.mark.parametrize(
    "text", [None, "", "A", "a" * 25, "=SUMME(A1)", "-Anna", "@Anna", "_anna", "<b>x</b>", "Anna‮"]
)
def test_nickname_rejects_bad_values(text):
    assert rules.clean_nickname(text) is None


def test_nickname_key_ignores_case():
    assert rules.nickname_key("Spürnase") == rules.nickname_key("SPÜRNASE")


def test_place_inside_area_is_rounded():
    assert rules.clean_place("48.13721234", "11.5755", MUNICH, 40) == (48.137212, 11.5755)


@pytest.mark.parametrize(
    "lat, lng",
    [
        ("52.52", "13.405"),  # Berlin
        ("nan", "11.5"),
        ("48.1", "inf"),
        ("1e308", "11.5"),
        ("48.1", "371.5755"),  # same spot as Munich if the range were not checked
        ("abc", "11.5"),
        (None, None),
    ],
)
def test_place_outside_area_or_invalid_is_rejected(lat, lng):
    assert rules.clean_place(lat, lng, MUNICH, 40) is None


def test_category_must_be_in_list():
    categories = ["Zirkus Krone", "Cavalluna"]
    assert rules.clean_category("Cavalluna", categories) == "Cavalluna"
    assert rules.clean_category("Andere", categories) is None
    assert rules.clean_category(None, categories) is None


def test_token_must_be_long_and_plain():
    assert len(rules.token_hash("a" * 64)) == 64
    assert rules.token_hash("short") is None
    assert rules.token_hash("a" * 63 + "!") is None
    assert rules.token_hash(None) is None


def test_limiter_blocks_after_limit_and_frees_after_window():
    now = [0.0]
    allow = rules.make_limiter(2, 60, clock=lambda: now[0])
    assert allow("1.1.1.1")
    assert allow("1.1.1.1")
    assert not allow("1.1.1.1")
    assert allow("2.2.2.2")
    now[0] = 61
    assert allow("1.1.1.1")
