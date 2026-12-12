import hashlib
import math
import re
import threading
import time

MAX_POSTERS = 100
# Starts with a letter or digit, so a nickname can never become a formula in Excel.
NICKNAME = re.compile(r"[^\W_][\w .-]{1,23}")
TOKEN = re.compile(r"[A-Za-z0-9_-]{32,128}")
REPORT_ID = re.compile(r"[0-9a-f]{32}")


def clean_posters(text):
    if not isinstance(text, str) or not re.fullmatch(r"[0-9]{1,3}", text):
        return None
    number = int(text)
    return number if 1 <= number <= MAX_POSTERS else None


def clean_nickname(text):
    if not isinstance(text, str):
        return None
    name = " ".join(text.split())
    return name if NICKNAME.fullmatch(name) else None


def nickname_key(name):
    return name.casefold()


def clean_category(text, categories):
    return text if text in categories else None


def token_hash(text):
    if not isinstance(text, str) or not TOKEN.fullmatch(text):
        return None
    return hashlib.sha256(text.encode()).hexdigest()


def distance_km(a, b):
    lat1, lng1, lat2, lng2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


def clean_place(lat_text, lng_text, center, radius_km):
    try:
        lat, lng = float(lat_text), float(lng_text)
    except (TypeError, ValueError):
        return None
    # This also rejects nan and inf, which float() accepts.
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        return None
    if distance_km((lat, lng), center) > radius_km:
        return None
    return round(lat, 6), round(lng, 6)


def make_limiter(limit, window_s, clock=time.monotonic):
    """Return allow(key): True while key has used fewer than limit calls in the last window_s seconds."""
    hits = {}
    lock = threading.Lock()

    def allow(key):
        now = clock()
        with lock:
            recent = [t for t in hits.get(key, ()) if now - t < window_s]
            allowed = len(recent) < limit
            if allowed:
                recent.append(now)
            hits[key] = recent
            # Addresses only live in memory. Drop old ones so the dict stays small.
            if len(hits) > 10_000:
                for old in [k for k, times in hits.items() if not times or now - times[-1] >= window_s]:
                    del hits[old]
            return allowed

    return allow
