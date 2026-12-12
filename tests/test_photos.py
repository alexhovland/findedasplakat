from io import BytesIO

import pytest
from helpers import image_bytes
from PIL import Image

from app.photos import clean_photo


def open_result(data):
    return Image.open(BytesIO(clean_photo(data)))


def test_removes_all_metadata():
    exif = Image.Exif()
    exif[0x010F] = "SecretPhoneMaker"
    exif[0x8825] = {1: "N", 2: (48.0, 8.0, 0.0)}
    src = image_bytes(exif=exif)
    assert b"SecretPhoneMaker" in src

    out = clean_photo(src)
    assert b"SecretPhoneMaker" not in out
    assert len(Image.open(BytesIO(out)).getexif()) == 0


def test_applies_rotation_from_metadata():
    exif = Image.Exif()
    exif[0x0112] = 6  # phone was held upright
    assert open_result(image_bytes(size=(400, 200), exif=exif)).size == (200, 400)


def test_shrinks_big_photos():
    assert open_result(image_bytes(size=(4000, 3000))).size == (1600, 1200)


def test_png_and_webp_become_jpeg():
    assert open_result(image_bytes("PNG")).format == "JPEG"
    assert open_result(image_bytes("WEBP")).format == "JPEG"


def test_rejects_files_that_are_not_photos():
    assert clean_photo(b"") is None
    assert clean_photo(b"not an image") is None
    assert clean_photo(image_bytes("GIF", mode="P")) is None
    assert clean_photo(image_bytes()[:400]) is None


@pytest.mark.filterwarnings("ignore::PIL.Image.DecompressionBombWarning")
def test_rejects_huge_pixel_count():
    # 48 million pixels in a file of a few KB. Decoding it would eat the server's memory.
    assert clean_photo(image_bytes("PNG", size=(8000, 6000), mode="1")) is None
