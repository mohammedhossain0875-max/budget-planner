# Multi-Currency Budget Planner

A budgeting app for international students whose money comes from home in one
currency (e.g. Saudi riyals) but who spend in another (e.g. Canadian dollars).
Every balance and expense is shown in **both** currencies.

> Status: week 2 of 6. FastAPI backend + React frontend with a dashboard and charts.

## Features so far
- **Sign up / log in** with email + password (Argon2 hashing, JWT tokens)
- Each user picks a **home currency** (e.g. SAR) and **local currency** (e.g. CAD)
- **Accounts** in any supported currency (Saudi bank, Canadian bank, cash...)
- **Expenses and income** with categories, converted at **the exchange rate on the day they happened**
- **Monthly summary**: income, expenses and spending per category, in both currencies
- **Exchange rates and converter**, with history
- **Web app**: sign-up/login screens, accounts, transactions with filters, and a dashboard
- **Dashboard charts**: spending by category (doughnut) and income vs expenses over 6 months (bar)
- Works on phones and desktops
- 31 automated backend tests

## Design decisions
| Decision | Choice | Why |
|---|---|---|
| Storing money | Integers in minor units (cents/halalas) | Floats cause rounding errors: `0.1 + 0.2 != 0.3` |
| SAR exchange rates | Calculated via the official peg (3.75 SAR = 1 USD) + USD rates from the Frankfurter API | The free API has no SAR; the peg is exact and gives full history |
| API is down | Use the last saved rate | The app keeps working; it only fails if no rate was ever saved |
| Which rate converts an expense | The rate on the expense's date, saved with it | History stays stable and shows what it really cost then |
| Money in vs out | Positive amount + `kind` (expense/income) | Easy to validate and filter; no sign mistakes |
| Categories | Fixed list (for now) | Clean charts, no typos; custom categories later |
| Future-dated expenses | Not allowed yet | No exchange rate exists for a future day; planned expenses come with the forecast feature |
| Login | Built in-house from day one | Every table has an owner from the start; Argon2 + JWT |
| Currencies | Each user picks at sign-up | Useful to students from any country, not just Saudi Arabia |
| Other users' data | Returns 404, not 403 | Doesn't reveal which IDs exist |
| Frontend setup | Vite + React | Simple and fast; FastAPI is already the backend, so no need for Next.js |
| Language | TypeScript (strict) | Catches mistakes before running, like Pydantic does for the backend |
| Styling | Tailwind CSS | Fast to build with and keeps the design consistent |
| Charts | Chart.js (via react-chartjs-2) | Widely used, covers everything the dashboard needs |
| Login token | localStorage | Stay logged in after a refresh; tokens expire after 60 minutes to limit risk |
| Loading data | TanStack Query | Handles loading, errors, caching and refreshing after changes |
| Navigation | React Router | Real URLs (/accounts, /transactions) and a working back button |

Only currencies with 2 decimal places are supported for now (JPY, KWD, BHD etc. are not yet).

## Tech stack
**Backend:** Python 3.13 · FastAPI · SQLAlchemy 2 · SQLite (PostgreSQL later) · Pydantic · pytest
**Frontend:** React 19 · TypeScript · Vite · Tailwind CSS · TanStack Query · React Router · Chart.js

## Run it locally
You need two terminals: one for the backend, one for the frontend.

**1. Backend** (http://127.0.0.1:8000)
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
uvicorn app.main:app --reload
```
**2. Frontend** (http://localhost:5173)
```bash
cd frontend
npm install
npm run dev
```
Open **http://localhost:5173**, create an account, and add your first bank account.
In development, the frontend forwards `/api/...` requests to the backend (see `frontend/vite.config.ts`).

**API docs:** open **http://127.0.0.1:8000/docs** to try the backend directly:
1. `POST /auth/register` to create an account
2. Click **Authorize** (top right) and log in with your email as the username
3. Try `POST /accounts`, `POST /transactions` and `GET /summary`

Set a `SECRET_KEY` environment variable to keep logins working across restarts.

## Run the checks
```bash
cd backend
pytest
```
```bash
cd frontend
npm run build    # type-checks with TypeScript, then builds
npm run lint
```

## Project structure
```
backend/
  app/
    main.py          app setup, routes registered here
    config.py        settings, supported currencies, categories
    database.py      database connection
    models.py        tables: users, accounts, transactions, exchange_rates
    schemas.py       request/response shapes and validation
    money.py         integer money helpers
    rates.py         exchange rates: peg, API, caching, fallback
    auth.py          password hashing, tokens, current user
    routers/         endpoints: auth, accounts, transactions, summary, rates
  tests/             pytest suite (fake rates, in-memory database)
frontend/
  src/
    main.tsx         app setup: TanStack Query, router, login state
    App.tsx          routes and login protection
    api/             backend calls: types, fetch wrapper, query hooks
    auth/            login state (token in localStorage)
    pages/           Dashboard, Accounts, Transactions, Login, Register
    components/      layout, navigation and shared UI pieces
    lib/             money/date formatting, chart setup
```

## Roadmap
- [x] Week 1: backend, login, accounts, expenses, exchange rates
- [x] Week 2: React frontend + dashboard charts
- [ ] Week 3: monthly budgets per category, rate history charts
- [ ] Week 4: runway forecast ("your money lasts until...") + recurring expenses
- [ ] Week 5: rate alerts by email, true transfer-cost calculator
- [ ] Week 6: PostgreSQL + Alembic migrations, deploy, demo GIF

*Not financial advice. Rates are informational, from European Central Bank data via Frankfurter.*
