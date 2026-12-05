# Changelog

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
