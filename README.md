# Finde das Plakat

A small website to collect posters of animal shows that were probably put up without permission (wild posting) in and around Munich.

People open the site on their phone, take a photo, say how many posters there are and for which show, and confirm the place on the map. Every entry shows up as a pin with the number of posters. A tap on the pin shows the photo, the show, the date and the nickname. A ranking shows who found the most. Organizers can download everything as one ZIP for the report.

## How it works

- No accounts and no cookies. The browser keeps a random key that owns the nickname, so nobody else can post under it.
- The server re-encodes every photo. All metadata (GPS, phone model, time) is removed and large photos are scaled down.
- Uploads are only accepted within `RADIUS_KM` of Munich, at most `UPLOADS_PER_HOUR` per address and `UPLOADS_PER_HOUR_TOTAL` in total.
- IP addresses only live in memory for the rate limit, at most one hour. Nothing writes them to disk.
- Admin mode (export and delete) needs a secret key. Without `ADMIN_KEY` it is off.
- Strict security headers: only scripts from this site, no frames, no third-party code. Map tiles come from OpenStreetMap.

Code layout:

| Path | What it does |
| --- | --- |
| `app/settings.py` | Reads the config from environment variables |
| `app/rules.py` | Checks every input and the rate limit. Pure functions |
| `app/photos.py` | Cleans photos |
| `app/store.py` | SQLite |
| `app/export.py` | Builds the ZIP |
| `app/server.py` | Routes and headers |
| `app/static/` | The page. `logic.js` holds the pure functions, `app.js` the screen |
| `demo/build_demo.py` | Builds the GitHub Pages demo with test data |
| `tests/` | One test file per module |

## Run it locally

Needs Python 3.12. Node is only needed for the JavaScript tests.

```
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # macOS, Linux
pip install -r requirements-dev.txt
flask --app "app.server:create_app()" run
```

Open http://localhost:5000. Data goes to `./data`.

GPS only works on `localhost` or over HTTPS. On a phone in the local network the map opens without your position, and you move it by hand.

## Tests

```
pytest
node --test tests/logic.test.mjs
```

## Demo on GitHub Pages

A demo with test data runs on GitHub Pages. It uses the same page as the real site, but has no server:

- `demo/build_demo.py` writes the page, 25 made-up entries, placeholder photos and sample exports into `_site/`.
- The categories are `Show A`, `Show B` and `Andere`, so made-up entries never look like claims about a real company.
- New uploads only stay in the open browser tab. Nothing is sent anywhere.
- `.github/workflows/pages.yml` runs all tests, builds the demo and publishes it on every push to `main`.

To turn it on once: in the repository on GitHub, open **Settings**, then **Pages**, and set **Source** to **GitHub Actions**. The link shows up there after the first run.

To build and look at it locally:

```
python -m demo.build_demo
python -m http.server 8000 --directory _site
```

Then open http://localhost:8000.

## Put it online

You need a small Linux server with Docker (1 GB RAM is enough, ARM or x86), a domain with its DNS record pointing to the server, and ports 80 and 443 open.

```
cp .env.example .env            # fill in DOMAIN and ADMIN_KEY
docker compose up -d --build
```

Caddy gets the HTTPS certificate on its own. To update after a change: `git pull` and `docker compose up -d --build`.

## Admin mode

Open `https://YOUR-DOMAIN/#admin=YOUR_ADMIN_KEY` once on your phone or laptop. The key stays in that browser and is removed from the address bar. The part after `#` never reaches the server as part of the URL.

Then:

- **Export** (bottom right) downloads the entries of the category selected on the map, or all of them.
- Every pin gets **Eintrag löschen**.
- To leave admin mode: `?` button, then **Admin-Modus beenden**.
- To lock out every admin device at once: change `ADMIN_KEY` in `.env` and run `docker compose up -d`.

## Export

The ZIP has:

- `plakate.csv`: one row per place. Opens in Excel, LibreOffice and Google Sheets.
- `plakate.geojson`: the same data for map tools like uMap or QGIS.
- `fotos/`: all photos, named like the `id` column.

## Categories

Set `CATEGORIES` in `.env`, separated by commas, and run `docker compose up -d`. Keep old names in the list while entries use them, so they keep their color and can still be filtered.

## Backup

The export ZIP has all entries and photos. For a full copy that also keeps the nickname keys, back up the Docker volume:

```
docker compose stop app
docker run --rm -v findedasplakat_data:/data -v "$PWD":/backup alpine tar czf /backup/backup.tgz -C /data .
docker compose start app
```

The volume name is the folder name plus `_data`. Check it with `docker volume ls`.
