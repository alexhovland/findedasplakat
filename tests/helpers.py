import io

from PIL import Image

ADMIN_KEY = "test-admin-key-0123456789abcdef"
TOKEN_A = "a" * 64
TOKEN_B = "b" * 64


def image_bytes(fmt="JPEG", size=(400, 300), mode="RGB", exif=None):
    buf = io.BytesIO()
    extra = {"exif": exif} if exif is not None else {}
    Image.new(mode, size).save(buf, fmt, **extra)
    return buf.getvalue()


def report_form(**fields):
    form = {
        "posters": "3",
        "category": "Cavalluna",
        "nickname": "Spürnase",
        "token": TOKEN_A,
        "lat": "48.1372",
        "lng": "11.5755",
        "photo": (io.BytesIO(image_bytes()), "foto.jpg"),
    }
    form.update(fields)
    return {key: value for key, value in form.items() if value is not None}
