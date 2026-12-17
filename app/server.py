import hmac
import mimetypes
import re
import secrets
import tempfile
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from flask import Flask, g, jsonify, request, send_file, send_from_directory

from . import export, photos, rules, store
from .settings import load_settings

# Windows can map .js to text/plain, and browsers refuse to run modules with that type.
mimetypes.add_type("text/javascript", ".js")

STATIC = Path(__file__).parent / "static"
MAX_UPLOAD_BYTES = 15 * 1024 * 1024
PHOTO_NAME = re.compile(r"[0-9a-f]{32}\.jpg")

CSP = "; ".join([
    "default-src 'self'",
    "img-src 'self' data: blob: https://tile.openstreetmap.org",
    "style-src 'self'",
    "script-src 'self'",
    "connect-src 'self'",
    "object-src 'none'",
    "base-uri 'none'",
    "form-action 'self'",
    "frame-ancestors 'none'",
])

SECURITY_HEADERS = {
    "Content-Security-Policy": CSP,
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    # OpenStreetMap asks for a referrer on tile requests. Only the site address is sent, never the path.
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "geolocation=(self), camera=(), microphone=()",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    # Browsers ignore this over plain http, so local runs are not affected.
    "Strict-Transport-Security": "max-age=31536000",
}


def error(message, status):
    return jsonify(error=message), status


def now_utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def create_app(settings=None):
    settings = settings or load_settings()
    app = Flask(__name__, static_folder=str(STATIC), static_url_path="/static")
    app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_BYTES

    data_dir = Path(settings["data_dir"])
    photo_dir = data_dir / "photos"
    photo_dir.mkdir(parents=True, exist_ok=True)
    db_path = data_dir / "reports.db"
    with closing(store.connect(db_path)) as conn:
        store.init(conn)

    allow_address = rules.make_limiter(settings["uploads_per_hour"], 3600)
    allow_total = rules.make_limiter(settings["uploads_per_hour_total"], 3600)

    def db():
        if "db" not in g:
            g.db = store.connect(db_path)
        return g.db

    @app.teardown_appcontext
    def close_db(_exc):
        conn = g.pop("db", None)
        if conn is not None:
            conn.close()

    def client_address():
        # Behind a proxy every request comes from the proxy. It puts the visitor address in a header,
        # otherwise all visitors would share one upload limit.
        header = settings["client_ip_header"]
        return (request.headers.get(header) if header else None) or request.remote_addr

    def is_admin():
        key = settings["admin_key"]
        given = request.headers.get("X-Admin-Key") or request.form.get("key", "")
        return bool(key) and hmac.compare_digest(given.encode(), key.encode())

    @app.after_request
    def add_headers(response):
        for name, value in SECURITY_HEADERS.items():
            response.headers[name] = value
        if request.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.errorhandler(413)
    def too_big(_e):
        return error("Das Foto ist zu groß.", 413)

    @app.get("/")
    def index():
        return send_from_directory(STATIC, "index.html")

    @app.get("/api/config")
    def config():
        return jsonify(
            title=settings["title"],
            categories=settings["categories"],
            center=list(settings["center"]),
            radius_km=settings["radius_km"],
        )

    @app.get("/api/reports")
    def list_reports():
        return jsonify(store.list_reports(db()))

    @app.post("/api/reports")
    def add_report():
        # Check the address first, so one sender cannot use up the total limit for everyone.
        if not allow_address(client_address()) or not allow_total("all"):
            return error("Zu viele Uploads. Bitte versuch es später nochmal.", 429)

        form = request.form
        posters = rules.clean_posters(form.get("posters"))
        place = rules.clean_place(form.get("lat"), form.get("lng"), settings["center"], settings["radius_km"])
        category = rules.clean_category(form.get("category"), settings["categories"])
        nickname = rules.clean_nickname(form.get("nickname"))
        token_hash = rules.token_hash(form.get("token"))
        if posters is None:
            return error(f"Die Anzahl muss zwischen 1 und {rules.MAX_POSTERS} liegen.", 400)
        if place is None:
            return error("Der Ort liegt nicht in München oder Umgebung.", 400)
        if category is None:
            return error("Bitte wähle eine Kategorie.", 400)
        if nickname is None:
            return error("Spitzname: 2 bis 24 Zeichen, am Anfang ein Buchstabe oder eine Zahl.", 400)
        if token_hash is None:
            return error("Ungültige Anfrage. Bitte lade die Seite neu.", 400)

        upload = request.files.get("photo")
        jpeg = photos.clean_photo(upload.read()) if upload else None
        if jpeg is None:
            return error("Das Foto konnte nicht gelesen werden.", 400)

        report = {
            "id": secrets.token_hex(16),
            "created_at": now_utc(),
            "lat": place[0],
            "lng": place[1],
            "posters": posters,
            "category": category,
        }
        conn = db()
        with conn:
            name = store.claim_nickname(conn, nickname, rules.nickname_key(nickname), token_hash)
            if name is None:
                return error("Diesen Spitznamen nutzt schon jemand anderes. Bitte wähle einen anderen.", 409)
            report["nickname"] = name
            store.add_report(conn, report)
            (photo_dir / f"{report['id']}.jpg").write_bytes(jpeg)
        return jsonify(report), 201

    @app.delete("/api/reports/<report_id>")
    def delete_report(report_id):
        conn = db()
        report = store.get_report(conn, report_id) if rules.REPORT_ID.fullmatch(report_id) else None
        if report is None:
            return error("Eintrag nicht gefunden.", 404)
        token_hash = rules.token_hash(request.headers.get("X-Token"))
        owner = store.owner_token_hash(conn, rules.nickname_key(report["nickname"]))
        is_owner = token_hash is not None and hmac.compare_digest(token_hash, owner)
        if not (is_owner or is_admin()):
            return error("Du darfst diesen Eintrag nicht löschen.", 403)
        with conn:
            store.delete_report(conn, report_id)
        (photo_dir / f"{report_id}.jpg").unlink(missing_ok=True)
        return "", 204

    @app.get("/api/admin")
    def admin_check():
        return ("", 204) if is_admin() else error("Falscher Admin-Schlüssel.", 403)

    @app.post("/api/export")
    def export_zip():
        if not is_admin():
            return error("Falscher Admin-Schlüssel.", 403)
        category = request.form.get("category", "")
        if category and category not in settings["categories"]:
            return error("Unbekannte Kategorie.", 400)
        # On disk next to the data, because /tmp in the container lives in RAM and the ZIP can be large.
        out = tempfile.TemporaryFile(dir=data_dir)
        export.write_export(out, store.list_reports(db(), category or None), photo_dir)
        out.seek(0)
        name = f"plakate-{now_utc()[:10]}-{slug(category) or 'alle'}.zip"
        return send_file(out, mimetype="application/zip", as_attachment=True, download_name=name)

    @app.get("/photos/<name>")
    def photo(name):
        if not PHOTO_NAME.fullmatch(name):
            return error("Foto nicht gefunden.", 404)
        return send_from_directory(photo_dir, name, max_age=31536000)

    return app
