# MINZA — EV Charging Platform

**Find. Charge. Go.**

MINZA is a full-stack EV charging station discovery, pricing comparison, and slot reservation web application built with **Python Flask**, **SQLAlchemy**, **Flask-Login**, **MySQL / SQLite**, **Leaflet (OpenStreetMap)**, and **Vercel** serverless compatibility.

> **Demo Data Notice:** The 9 pre-seeded charging stations across Coimbatore, Tamil Nadu (and their charger availability/tariffs) are realistic academic demonstration data labeled in the UI as **Sample Demo Data**.

---

## Key Features

- **Landing & Product Overview (`/`)**: Clean SaaS-inspired marketing homepage with featured Coimbatore stations, workflow overview, and demo platform metrics.
- **Secure Authentication (`/register`, `/login`, `/logout`, `/profile`)**: Password hashing via Werkzeug, CSRF protection via Flask-WTF, session-based authentication via Flask-Login, open-redirect validation, and secure password changes.
- **User Dashboard (`/dashboard`)**: Booking KPI summary (total, upcoming, completed), quick station search, recent activity, and recommended stations.
- **Station Discovery & Map (`/stations`)**: Search by station/road/city, filter by connector (`CCS2`, `Type 2`, `CHAdeMO`, `Bharat DC-001`, `Bharat AC-001`), charging speed, max price per kWh, and availability; sort by price, availability, speed, or Haversine distance (when browser geolocation is enabled); interactive **Leaflet + OpenStreetMap** markers.
- **Station Details (`/stations/<id>`)**: Full address, operating hours, location map, and charger specifications table.
- **Transaction-Safe Slot Booking (`/book/<station_id>`)**: Dynamic slot availability API (`/bookings/api/slots`), server-side past-date/past-time/operating-hours validation, row-level locking (`.with_for_update()`) to prevent overlapping double bookings, upfront estimated cost calculation, and unique booking references (`MNZ-YYYYMMDD-XXXXXX`).
- **Booking Management (`/my-bookings`, `/bookings/<ref>`)**: Filter upcoming/completed/cancelled reservations, view booking confirmations, and cancel eligible future bookings.
- **Admin & Operator Console (`/admin`)**: Server-side `@admin_required` RBAC protecting station CRUD, safe deletion (blocked while active bookings exist), charger/tariff management, booking status updates, user account controls, and operational reports.

---

## Project Structure

```text
MINZA/
├── api/
│   └── index.py                # Vercel serverless WSGI entry point
├── app/
│   ├── __init__.py             # Flask app factory, error handlers, CLI commands
│   ├── extensions.py           # SQLAlchemy, Migrate, LoginManager, CSRFProtect
│   ├── models.py               # User, Station, Charger, Booking ORM models
│   ├── seed.py                 # 9 Coimbatore demo stations + env-based admin bootstrap
│   ├── utils.py                # IST time helpers, Haversine distance, cost estimator
│   ├── admin/                  # Admin RBAC decorators, forms, routes
│   ├── auth/                   # Registration, login, logout, profile routes
│   ├── bookings/               # Slot API, transaction-safe booking, cancellation
│   ├── main/                   # Landing page and user dashboard
│   ├── stations/               # Discovery, filtering, map data, station detail
│   ├── static/
│   │   ├── css/minza.css       # Design system stylesheet
│   │   └── js/minza.js         # Leaflet maps, geolocation, modals, UI helpers
│   └── templates/              # Jinja2 templates (auth, main, stations, bookings, admin, errors)
├── migrations/                 # Flask-Migrate / Alembic database migrations
├── tests/
│   └── test_minza.py           # Automated workflow test suite
├── .env.example                # Environment variable template
├── .gitignore
├── config.py                   # Development, Testing, and Production configs
├── requirements.txt
├── run.py                      # Local development server entry point
├── vercel.json                 # Vercel routing configuration
└── README.md
```

---

## Running Locally

1. **Create and activate a virtual environment (recommended):**
   ```bash
   python -m venv .venv
   # Windows PowerShell:
   .venv\Scripts\Activate.ps1
   # macOS / Linux:
   source .venv/bin/activate
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure environment variables:**
   Copy `.env.example` to `.env` and set a strong `SECRET_KEY`:
   ```bash
   cp .env.example .env
   ```
   In local `development` mode, MINZA automatically creates `instance/minza_dev.db` (SQLite) and seeds the 9 Coimbatore demo stations on first launch.

   Local development creates an administrator account on startup if one does not exist. Sign in with `admin@gmail.com` and `admin@123`; these are development-only credentials and must not be used for a public deployment.

4. **Create an admin account (optional for testing `/admin`):**
   ```bash
   flask --app run create-admin --email admin@example.com
   ```

5. **Run the development server:**
   ```bash
   python run.py
   ```
   Open `http://127.0.0.1:5000` in your browser.

6. **Run the automated test suite:**
   ```bash
   python -m unittest discover -s tests -v
   ```

---

## Configuring External MySQL Database (Production)

Because Vercel runs on an **ephemeral serverless filesystem**, local SQLite files are wiped between cold starts and are **not** persistent. Use an external hosted MySQL-compatible database (such as **TiDB Cloud**, **Aiven for MySQL**, **Railway MySQL**, or **Clever Cloud**).

1. Create a MySQL database (e.g., `minza_db`).
2. Set `DATABASE_URL` in `.env` or Vercel Environment Variables:
   ```text
   mysql+pymysql://<username>:<password>@<host>:<port>/minza_db
   ```
   If your provider requires TLS/SSL, set `MYSQL_SSL_REQUIRED=1` (or provide `MYSQL_SSL_CA`).
3. Apply migrations and seed demo stations from your local machine against the remote database:
   ```bash
   set FLASK_CONFIG=production
   set SECRET_KEY=<your-random-secret>
   set DATABASE_URL=mysql+pymysql://...
   flask --app run db upgrade
   flask --app run seed-db
   flask --app run create-admin --email you@yourdomain.com
   ```

---

## Deploying to Vercel

1. **Push your repository to GitHub:**
   ```bash
   git init
   git add .
   git commit -m "Initial MINZA EV Charging Platform"
   git branch -M main
   git remote add origin https://github.com/<your-username>/minza-ev.git
   git push -u origin main
   ```

2. **Import into Vercel:**
   - Go to [vercel.com](https://vercel.com) → **Add New Project** → import your GitHub repo.
   - Vercel reads `vercel.json` and routes requests to `api/index.py`.

3. **Set Environment Variables in Vercel Project Settings:**
   - `FLASK_CONFIG` = `production`
   - `SECRET_KEY` = *(64-char random hex string)*
   - `DATABASE_URL` = `mysql+pymysql://...`
   - `MYSQL_SSL_REQUIRED` = `1` *(if required by your MySQL provider)*
   - `AUTO_INIT_DB` = `false` *(set to `true` only if you did not run `flask db upgrade` beforehand)*
   - `MINZA_ADMIN_EMAIL` and `MINZA_ADMIN_PASSWORD` = credentials for the initial administrator (use a unique strong password, never the local development password).

   If the database is already migrated but has no admin account, create one against that database with `flask --app run create-admin`. If you rely on the Vercel cold-start bootstrap instead, set the admin variables and `AUTO_INIT_DB=true` for the initial deployment, then turn `AUTO_INIT_DB` off after the tables and account are created.

4. **Deploy** and test `/`, `/stations`, `/register`, `/login`, `/book/1`, and `/admin` on your live `.vercel.app` URL.

---

## Serverless Architecture Notes & Limitations

- **Database Connections:** Serverless functions spin up and freeze quickly. `config.py` configures `pool_pre_ping=True` and `pool_recycle=280` to prevent stale MySQL connection errors across warm lambda reuses.
- **Sessions:** Flask-Login uses signed HTTP-only cookies rather than server disk files. This works seamlessly across multiple Vercel instances as long as `SECRET_KEY` remains constant.
- **File Storage:** Vercel serverless instances have a read-only code directory and ephemeral `/tmp`. MINZA avoids local user file uploads; if future features add station image uploads, integrate external object storage (e.g., S3, Cloudinary, or Vercel Blob).

---

## Troubleshooting

- **`RuntimeError: DATABASE_URL environment variable (MySQL) is required in production`**: Ensure `DATABASE_URL` is added to Vercel Environment Variables (and redeploy).
- **Vercel shows “MINZA Startup Error” or is unavailable**: Check the deployment's Function Logs for the startup exception. Production startup requires `FLASK_CONFIG=production`, `SECRET_KEY`, and a reachable external MySQL `DATABASE_URL`; add admin bootstrap variables if an initial admin is needed, then redeploy.
- **MySQL SSL handshake error**: Set `MYSQL_SSL_REQUIRED=1` in Vercel Environment Variables.
- **CSRF errors on login**: Verify `SECRET_KEY` is set and consistent across deployments, and ensure HTTPS is used in production (`SESSION_COOKIE_SECURE=True`).
- **403 Forbidden on `/admin`**: Sign in with a user whose `role` is `'admin'` (created via `flask --app run create-admin`).
#   M I N Z A 
 
 