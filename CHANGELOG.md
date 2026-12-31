# Changelog

## 2.4.1 – 2026-12-31

- Photos still loaded from expired Google Maps links are now the ones on our own server (migration `0029`).

## 2.4.0 – 2026-12-31

- For the admin panel (`temple/office.py`): staff change pooja dates, prices and booking, product prices, MRP and stock, hide products, and see the
  enquiries of the contact page and the newsletter addresses.
- An order can't be larger than the stock, and a product's stock goes down when an order is paid online.

## 2.3.0 – 2026-12-31

- A new donation needs the donor's PAN, name and address. After the payment the receipt goes to the donor's email address, once `GMAIL_APP_PASSWORD` is set.
  Deploy the frontend (4.3.0) first: the earlier donation form does not ask for the address.

## 2.2.0 – 2026-12-31

- Reviews by devotees (`temple/reviews.py`, migration `0028`): one for each paid pooja, order or darshan that is over, on the website after staff
  approve it. `/api/catalog` sends only these; `REVIEWS` items typed in under website content are no longer shown.

## 2.1.0 – 2026-12-31

- Refunds made in the Razorpay dashboard are noted on the record (webhook events `refund.created`, `refund.processed`, `refund.failed`). A full refund
  cancels it and frees the seat; of a subscription only the refunded month ends.

## 2.0.0 – 2026-12-30

- Deploy: files that are still needed are no longer removed, the database is copied to `backups/` before each migration, and without PM2 the
  backend starts again after a server restart (`@reboot` line in the user's crontab) and writes the staff login codes to `logs/error.log`.
- Razorpay payment and Shiprocket courier booking (shop orders and prasadam parcels), off until their keys are in `.env`.
- Seed content uses the photos stored in the frontend; the default frontend address is now port 3000.
- Without Razorpay keys: bookings, orders, donations and tickets are saved as unpaid requests. Staff mark them paid.
- The server decides prices, coupons and seats (`temple/rules.py`); visitors cannot set an amount, mark a record
  paid, edit or delete a saved record, or give themselves a membership. Tests: `python manage.py test`.
- Demo OTP `1234` and demo staff number `9876543210` never work when `DJANGO_DEBUG=0`. **Set `RK_STAFF_MOBILES` in
  the server's `.env`**; staff codes are in the server log until an SMS/WhatsApp gateway is connected.
- `GET /api/catalog` and `GET /api/state` (JSON) for the React version of the site. `scripts/export_content.mjs` replaces
  `export_data_js.js`.
- Migration `0003` gives poojas, articles and annadhanam their new pictures, where the shipped one was still in use. Deploy the frontend first.
- Migration `0004` does the same for Special Darshan.
- Migration `0005` switches the product photos to the copies stored in the frontend and corrects the interchanged photos of Triphala
  Choornam and Navalkottai Powder. Deploy the frontend first.
- Migration `0006` adds Tamil texts to the prasadam items.
- Special darshan: dates blocked by staff (setting `darshanClosed`), unknown times and times already passed are refused.
- Subscriptions and memberships are paid online too. A subscription is paid month by month (`paidUntil`, `payments`), nothing is taken
  automatically; a paid membership shows on the devotee's account until it ends. New table: migration `0014`.
- Articles, poojas, products and temples keep their earlier titles (`old_titles`) when the title is changed, so that shared links still open it.
- An enquiry needs a mobile number or an email, so that the office can reply.
- An enquiry sends an alert to the temple's Gmail and a thank-you (Tamil or English) to the devotee who gave an email address, once
  `GMAIL_APP_PASSWORD` is in `.env`. Texts: `temple/templates/mail`. New column `mail`: migration `0022`.
- Accounts with a password (`temple/accounts.py`, migration `0027`): `auth/signup`, `auth/login`, `auth/forgot`, `auth/reset`, `auth/credentials`.
  Staff rights still need the OTP; a number that is known or belongs to staff cannot be signed up again. The code for a new password goes by
  email and needs `GMAIL_APP_PASSWORD`.
- Shiprocket: the pickup is booked with the courier, staff can print the label (`POST ship/label`), and parcels are marked as shipped and
  delivered by Shiprocket's webhook (`POST courier/status`, `SHIPROCKET_WEBHOOK_TOKEN`). A courier cancelled in Shiprocket can be booked again.
- Paying a second time first asks Razorpay whether the earlier payment was received. `manage.py check_gateways` checks the keys; `.env.example` lists them.
- `POST track`: the state of a request for anyone who knows its ID and mobile number. Migration `0026` updates the answer about it in the FAQ.
- Members pay less for every pooja: `off` percent of their plan (migration `0025`), decided by the server for the signed-in member or the
  browser the membership was bought in. The larger of this and a coupon counts.
- Migration `0024` adds Tamil names and benefits to the shipped memberships.
- Migration `0023` replaces the shipped questions (FAQ) with 19 new ones by topic, in English and Tamil. Deploy the frontend first.
- Migration `0021` adds the temple's email address (contact page, footer, policies, receipt).
- Migration `0020` gives the Salem temple a picture of Goddess Varahi.
- Migration `0019` adds place and deity of the shipped temples in Tamil (`city_ta`, `deity_ta`).
- Migration `0018` adds the Tamil history of the shipped temples (`history_ta`).
- Migration `0017` gives each shipped article its own text (`body`, `body_ta`).
- Migration `0016` adds Tamil letters and English meanings to the shipped mantras.
- Migration `0015` gives the Navagraha pooja its own photo.
- Migration `0013` gives Brahmotsavam and Kumbabishekam their own photos.
- Migration `0012` adds Tamil texts to the subscription plans.
- Migration `0011` adds Tamil texts to the events and hides the pooja "Special Darshan (VIP)" (darshan has its own page).
- Migration `0010` gives the goshala, education and bricks causes their own photos.
- Migration `0009` adds Tamil descriptions to the donation causes.
- Migration `0008` gives the prasadam items their photos. Deploy the frontend first.
- Migration `0007` adds Tamil texts to the hospital details. In development the hospital's address `hospital.localhost:3000` may send forms.
- Migration `0002` hides the sample reviews and streams, corrects three FAQ answers, removes the example email
  and signs devotees out once.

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
