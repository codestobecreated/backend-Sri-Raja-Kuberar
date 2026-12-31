# backend-Sri-Raja-Kuberar

Django API for the Sri Navapasana Raja Murugan Temple website · version **1.1.2** (see `VERSION`, `CHANGELOG.md`)

Django 5.2 + SQLite. Stores the website content and everything devotees do on the site
(bookings, orders, donations, subscriptions, hospital appointments, darshan tickets, event
registrations, enquiries), handles OTP login and powers the website's `/admin` panel.

The Next.js frontend (`../frontend`) proxies every `/api/*` request to this server, so both run
on one origin (http://localhost:3000) and use Django's session + CSRF cookies.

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

Then start the frontend (`cd ..\frontend; npm run dev`) and open http://localhost:3000.

- **Django admin** – http://localhost:8000/admin/ : edit website content, see/edit all records, devotees, enquiries.
- **Website admin panel** – http://localhost:3000/admin : log in with a staff mobile (development: `9876543210`, OTP `1234`; live site: a number in `RK_STAFF_MOBILES`, code from the server log)
  to work on every devotee's records.

## API (all under `/api/`)

| Endpoint | What it does |
|---|---|
| `GET catalog` | Website content from the database (replaces the defaults in the frontend's `src/data`) |
| `GET state` | Signed-in devotee, their records, site settings, places taken |
| `GET catalog.js`, `GET state.js` | The same for the website version before the React rewrite; remove once the new one is live |
| `POST track` `{id, mobile}` | State of one booking, order, darshan ticket or event seat, without names, address or amounts. 10 wrong tries an hour for one mobile number |
| `POST auth/otp` `{mobile}` | Sends an OTP. Development: always `1234`. Live site: staff only, a 6-digit code in the server log, until an SMS/WhatsApp gateway is connected |
| `POST auth/verify` `{mobile, code}` | Logs the devotee in; records made earlier in this browser are attached to them |
| `POST auth/signup` `{name, mobile, password, email?, dob?, gender?, idProof?, idLast4?}` | New account, logged in at once. Refused for a mobile number or email that is known, and for staff numbers |
| `POST auth/login` `{login, password, remember}` | `login`: mobile number or email. 10 wrong passwords in 15 minutes, then a pause. Staff use the OTP |
| `POST auth/forgot` `{login, lang}` | Emails a 6-digit code (10 minutes, 3 an hour). Same answer whether or not the account exists; 503 while mails are off |
| `POST auth/reset` `{login, code, password}` | New password with that code; other devices are logged out |
| `POST auth/credentials` `{current, password}` or `{current, email}` | Changes the password or the email in My Account |
| `POST auth/logout` | |
| `POST profile` `{key, value}` | Saves `user`, `family` or `addresses` for the signed-in devotee |
| `POST records/<key>` `{upsert: [...], delete: [ids]}` | Saves `bookings`, `orders`, `donations`, `subs`, `appointments`, `darshan`, `eventRegs` |
| `GET admin/state` | Staff only: all records + settings for the website admin panel |
| `POST settings` `{key, value}` | Staff only: admin-panel settings (coupons, live streams, appointment limit …) |
| `POST pay/start`, `POST pay/finish`, `POST pay/webhook` | Razorpay payment of a saved request (`temple/payments.py`) |
| `POST ship` `{key, id, kg, state?}` | Staff only: books a Shiprocket courier and its pickup for a paid shop order or prasadam booking |
| `POST ship/label` `{key, id}` | Staff only: address of the PDF label (asks for the pickup first if that is still missing) |
| `POST courier/status` | Shiprocket's webhook: where a parcel is. Marks it as shipped, delivered or returned |
| `POST contact`, `POST newsletter` | Contact form / newsletter sign-up |

Guests can create records; a record can then only be changed by its devotee, the same browser
session, or staff.

## Settings (environment variables, or a `.env` file next to `manage.py`)

| Variable | Default | |
|---|---|---|
| `RK_DEMO_OTP` | `1234` | Fixed OTP for development only, ignored when `DJANGO_DEBUG=0`. For devotee logins on the live site, connect an SMS/WhatsApp gateway in `temple/views.py → otp_send` |
| `RK_STAFF_MOBILES` | `9876543210` (development only) | **Set this on the live site.** The demo number is ignored there. Comma-separated mobiles allowed into the website admin panel (or tick *is staff* on a devotee in Django admin) |
| `DJANGO_SECRET_KEY` | dev key | **Set in production** |
| `DJANGO_DEBUG` | `1` | `0` in production |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | |
| `DJANGO_BEHIND_PROXY` | `0` | `1` on the server: trust the frontend proxy's X-Forwarded-Host/-Proto (CSRF accepts the live site) |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000` | The frontend's address |
| `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET` | – | Online payment; off while empty. Start with the *test* keys. In the Razorpay dashboard set payment capture to automatic |
| `RAZORPAY_WEBHOOK_SECRET` | – | Webhook `https://<site>/api/pay/webhook`, events `payment.captured`, `refund.created`, `refund.processed` and `refund.failed`, with this secret. Refunds are made in the Razorpay dashboard; a full refund cancels the record here |
| `SHIPROCKET_EMAIL`, `SHIPROCKET_PASSWORD` | – | Shiprocket **API user** (Settings → API); courier booking (shop orders and prasadam parcels) is off while empty |
| `SHIPROCKET_PICKUP` | `Primary` | Pickup location name in Shiprocket |
| `SHIPROCKET_WEBHOOK_TOKEN` | – | Any long text. The same one goes into Shiprocket → Settings → API → Webhooks, type `x-api-key`, with the address `https://<site>/api/courier/status`. Shiprocket refuses addresses that contain `shiprocket`, and asks to avoid `sr` and `kr` (also in the domain name) |
| `GMAIL_APP_PASSWORD` | – | Mails about enquiries (alert to the office, thank-you to the devotee); off while empty. From Google Account → Security → 2-Step Verification → App passwords. Restart the backend after setting it |
| `GMAIL_ADDRESS`, `ENQUIRY_EMAIL` | the temple's Gmail | The Gmail account that sends, and who gets the alert |
| `SHIPROCKET_ORDER_EMAIL`, `SHIPROCKET_BOX_CM` | API user, `20x15x10` | E-mail on the shipment, parcel size in cm |

### Payment and courier keys

`.env.example` has the lines to fill in. Afterwards run the check and restart the backend:

```powershell
.venv\Scripts\python manage.py check_gateways
```

It only reads: it says whether the keys work, whether they are test or live keys, whether the pickup address exists and how much is in the
Shiprocket wallet. Razorpay has a test mode; **Shiprocket has none**, every courier booked is real and is paid from the wallet.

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
  `RK_STAFF_MOBILES`, empty until you fill it in) and loads the website content into the empty database.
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
To reload it from the frontend's defaults (`src/data`):

```powershell
node scripts\export_content.mjs
.venv\Scripts\python manage.py seed_catalog --reset
```

Before going live: switch to PostgreSQL, set the live Razorpay and Shiprocket keys (see above) and connect an SMS/WhatsApp gateway.
