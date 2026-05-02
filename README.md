# CoinDCX Backend

CoinDCX-style backend built with Django and Django REST Framework. The project keeps the existing UI pages, but the core of the repo is the API backend for markets, wallets, trading, positions, and simulated crypto funding flows.

## Run locally

```bash
python manage.py migrate
python manage.py price_feed
python manage.py runserver
```

SQLite is the default database. Set `DB_ENGINE=postgres` in `.env` if you want PostgreSQL instead.

## Auth

There is no real end-user authentication. Protected API routes accept:

```http
X-User-Id: demo-user
X-CRM-Slug: public
```

Admin endpoints use:

```http
X-Admin-Key: coindcx-admin-demo
```

Override the admin key with `ADMIN_API_KEY` in `.env`.

## Main API groups

- Auth/session: `GET /api/session`
- Markets: `GET /api/prices`, `GET /api/markets`, `GET /api/markets/<symbol>`
- Wallet: `POST /api/wallet/create`, `POST /api/wallet/add`, `GET /api/wallet`
- Portfolio: `GET /api/portfolio/summary`, `GET /api/orders`, `GET /api/trades`, `GET /api/position`
- Trading: `POST /api/trade/spot`, `POST /api/trade/margin`, `POST /api/trade/futures`, `POST /api/position/close`, `POST /api/orders/cancel`
- Crypto funding: `GET /api/crypto/currencies`, `GET /api/crypto/estimate`, `POST /api/crypto/deposit/create`, `POST /api/crypto/deposit/complete`, `GET /api/crypto/deposit/history`, `POST /api/crypto/withdraw/create`, `GET /api/crypto/withdraw/history`
- Admin: `GET /api/admin/summary`, `GET /api/admin/users`, `POST /api/admin/users/seed`, `GET /api/admin/deposits`, `GET /api/admin/withdrawals`, `GET /api/admin/positions`, `GET /api/admin/crm-clients`, `POST /api/admin/crm-clients`

## Notes

- Tiingo is the intended primary live price source via `python manage.py price_feed`.
- If Redis has no `ref_price:*` data, the backend falls back to static market prices.
- Crypto deposit and withdrawal flows are simulated; no real payment provider is called.
- Schema/docs remain available at `/api/schema/` and `/api/docs/`.
- Tests run with `python manage.py test`.
- Postman collection: `postman/CoinDCX_Fake_Backend.postman_collection.json`
