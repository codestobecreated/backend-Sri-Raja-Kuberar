# backend-Sri-Raja-Kuberar

Django API for the Sri Navapasana Raja Murugan Temple website · version **1.1.2** (see `VERSION`, `CHANGELOG.md`)

Django 5.2 + SQLite. Stores the website content and everything devotees do on the site
(bookings, orders, donations, subscriptions, hospital appointments, darshan tickets, event
registrations, enquiries), handles OTP login and powers the website's `/admin` panel.

The Next.js frontend (`../frontend`) proxies every `/api/*` request to this server, so both run
on one origin (http://localhost:5173) and use Django's session + CSRF cookies.

## First-time setup

```powershell
cd backend
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python manage.py migrate
.venv\Scripts\python manage.py seed_catalog        # loads poojas, temples, products … from temple/seed/catalog.json
.venv\Scripts\python manage.py createsuperuser     # login for Django admin (/admin/)
```

## Run

```powershell
.venv\Scripts\python manage.py runserver 127.0.0.1:8000
```

Then start the frontend (`cd ..\frontend; npm run dev`) and open http://localhost:5173.

- **Django admin** – http://localhost:8000/admin/ : edit website content, see/edit all records, devotees, enquiries.
- **Website admin panel** – http://localhost:5173/admin : log in with a staff mobile (default `9876543210`, OTP `1234`)
  to work on every devotee's records.

## API (all under `/api/`)

| Endpoint | What it does |
|---|---|
| `GET catalog.js` | Website content from the database (replaces the defaults in `assets/data.js`) |
| `GET state.js` | `window.RK_SERVER`: signed-in devotee, their records, site settings, event seat counts |
| `POST auth/otp` `{mobile}` | Sends an OTP (demo: always `1234`, printed in the server log) |
| `POST auth/verify` `{mobile, code}` | Logs the devotee in; records made earlier in this browser are attached to them |
| `POST auth/logout` | |
| `POST profile` `{key, value}` | Saves `user`, `family` or `addresses` for the signed-in devotee |
| `POST records/<key>` `{upsert: [...], delete: [ids]}` | Saves `bookings`, `orders`, `donations`, `subs`, `appointments`, `darshan`, `eventRegs` |
| `GET admin/state` | Staff only: all records + settings for the website admin panel |
| `POST settings` `{key, value}` | Staff only: admin-panel settings (coupons, live streams, appointment limit …) |
| `POST contact`, `POST newsletter` | Contact form / newsletter sign-up |

Guests can create records; a record can then only be changed by its devotee, the same browser
session, or staff.

## Settings (environment variables, or a `.env` file next to `manage.py`)

| Variable | Default | |
|---|---|---|
| `RK_DEMO_OTP` | `1234` | Fixed demo OTP. Set to empty for random OTPs – then connect an SMS/WhatsApp gateway in `temple/views.py → otp_send` |
| `RK_STAFF_MOBILES` | `9876543210` | Comma-separated mobiles allowed into the website admin panel (or tick *is staff* on a devotee in Django admin) |
| `DJANGO_SECRET_KEY` | dev key | **Set in production** |
| `DJANGO_DEBUG` | `1` | `0` in production |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | |
| `DJANGO_BEHIND_PROXY` | `0` | `1` on the server: trust the frontend proxy's X-Forwarded-Host/-Proto (CSRF accepts the live site) |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | The frontend's address |

## Deploy

`.github/workflows/deploy.yml` deploys over SSH whenever a version tag is pushed (or by hand:
**Actions → Deploy → Run workflow**). It uses the repository secrets `SSH_HOST`, `SSH_USER`,
`SSH_PRIVATE_KEY` and `DEPLOY_PATH`, and optional repository variables `SSH_PORT` (22) and
`BACKEND_PORT` (8000).

- The code goes **straight into `DEPLOY_PATH`**. Only files whose content changed are written, files the
  project no longer has are removed (tracked in `.deploy-manifest`), and everything else there –
  `db.sqlite3`, `.env`, `.venv` – is left alone.
- PM2 runs gunicorn as `sri-raja-kuberar-backend` on `127.0.0.1:BACKEND_PORT` and is restarted only when
  something changed. Packages are reinstalled only when `requirements.txt` changes; migrations run every deploy.
- The first deploy creates `DEPLOY_PATH/.env` (random secret key, `DJANGO_DEBUG=0`, `DJANGO_BEHIND_PROXY=1`,
  `RK_DEMO_OTP`, `RK_STAFF_MOBILES`) and loads the website content into the empty database.
  Edit `.env` on the server to change these, then re-run the workflow.
- The server needs Python 3.10+ and rsync. Without Node.js/PM2, gunicorn runs in the background on its own
  (`gunicorn.pid`, logs in `logs/`). The frontend reaches the backend
  through its `BACKEND_URL` (default `http://127.0.0.1:8000`), so both should run on the same server.

Create a Django admin login on the server once:
`cd DEPLOY_PATH && .venv/bin/python manage.py createsuperuser`

To release: update `CHANGELOG.md` and `VERSION`, commit, then
`git tag -a vX.Y.Z -m "vX.Y.Z"` and `git push --follow-tags`.

## Content

Website content lives in `temple.CatalogItem` (one row per pooja, temple, product, article …, the
JSON exactly as the site uses it). Edit it in Django admin; hide an item with *Show on website*.
To reload it from the frontend's `data.js`:

```powershell
node scripts\export_data_js.js ..\frontend\public\assets\data.js
.venv\Scripts\python manage.py seed_catalog --reset
```

Before going live: switch to PostgreSQL, connect a payment gateway (Razorpay/Stripe) and an SMS/WhatsApp gateway.
