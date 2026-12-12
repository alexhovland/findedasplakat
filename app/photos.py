from io import BytesIO

from PIL import Image, ImageOps

MAX_SIDE = 1600
MAX_PIXELS = 40_000_000

Image.MAX_IMAGE_PIXELS = MAX_PIXELS


def clean_photo(data):
    """Return the photo as a new JPEG without any metadata, or None if it is not a usable photo."""
    try:
        # Only these decoders run on uploads. Fewer decoders, fewer ways in.
        with Image.open(BytesIO(data), formats=["JPEG", "PNG", "WEBP"]) as img:
            if img.width * img.height > MAX_PIXELS:
                return None
            img = ImageOps.exif_transpose(img).convert("RGB")
        img.thumbnail((MAX_SIDE, MAX_SIDE))
        out = BytesIO()
        img.save(out, "JPEG", quality=82, optimize=True)
        return out.getvalue()
    # Broken or hostile files raise many different errors. Any of them means "not a photo".
    except Exception:
        return None
