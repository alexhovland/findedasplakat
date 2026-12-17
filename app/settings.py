import os
import re
from pathlib import Path

DEFAULT_CATEGORIES = "Zirkus Krone,Cavalluna,Andere"


def read_env_file(path):
    """Read KEY=VALUE lines from a .env file. A missing file gives an empty dict."""
    path = Path(path)
    if not path.exists():
        return {}
    env = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            env[key.strip()] = value.strip()
    return env


def load_settings(env=None):
    env = os.environ if env is None else env
    admin_key = env.get("ADMIN_KEY", "")
    # A short key can be guessed, and odd characters break the admin link. Better not to start.
    if admin_key and not re.fullmatch(r"[A-Za-z0-9_-]{24,}", admin_key):
        raise ValueError("ADMIN_KEY needs at least 24 characters: letters, digits, - or _")
    return {
        "title": env.get("SITE_TITLE", "Finde das Plakat"),
        "data_dir": env.get("DATA_DIR", "data"),
        "admin_key": admin_key,
        "categories": [c.strip() for c in env.get("CATEGORIES", DEFAULT_CATEGORIES).split(",") if c.strip()],
        "center": (float(env.get("CENTER_LAT", "48.1372")), float(env.get("CENTER_LNG", "11.5755"))),
        "radius_km": float(env.get("RADIUS_KM", "40")),
        "uploads_per_hour": int(env.get("UPLOADS_PER_HOUR", "30")),
        "uploads_per_hour_total": int(env.get("UPLOADS_PER_HOUR_TOTAL", "600")),
        "client_ip_header": env.get("CLIENT_IP_HEADER", ""),
    }
