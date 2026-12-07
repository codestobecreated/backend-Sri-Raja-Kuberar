# Changelog

## 1.1.2 – 2026-12-07

- Deploy works without Node.js/PM2 on the server: gunicorn then runs in the background on its own
  (`gunicorn.pid`, logs in `logs/`) and is restarted by the next deploy when something changed.
- Django admin (`/admin/`) has its styles on the server: WhiteNoise serves the static files, which the deploy
  collects with `collectstatic`.

## 1.1.1 – 2026-12-07

- Deploy works on servers without `python3-venv` (no sudo needed): the virtualenv is created without pip and
  pip is added with PyPA's official installer.

## 1.1.0 – 2026-12-07

- Deploy workflow (`.github/workflows/deploy.yml`): deploys straight into `DEPLOY_PATH` over SSH, writing only
  changed files and never touching the database, `.env` or `.venv`; gunicorn under PM2; migrations each deploy;
  content loaded on the first deploy.
- Settings can be read from a `.env` file next to `manage.py`.
- `DJANGO_BEHIND_PROXY=1`: trusts the Next.js proxy's forwarded host/scheme, so the live site passes the CSRF check.
- `gunicorn` added to `requirements.txt`.

## 1.0.0 – 2026-12-05

First release of the Django backend for the Sri Navapasana Raja Murugan Temple website.

- Django 5.2 project (`config`) with the `temple` app, SQLite database (WAL mode)
- Website content (poojas, temples, priests, products, prasadam, donation causes, membership, events,
  live streams, mantras, articles, reviews, FAQs, site and hospital details) stored as `CatalogItem`s,
  seeded from the frontend's `data.js` with `manage.py seed_catalog`
- Records saved from the site: pooja bookings, shop/prasadam orders, donations, subscriptions,
  hospital appointments, darshan tickets, event registrations
- OTP login for devotees (demo OTP `1234`), profile, family profiles and addresses
- Staff access for the website admin panel (all records, admin settings)
- Contact messages and newsletter sign-ups
- Django admin for all data
