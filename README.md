# Multi-Currency Budget Planner

A budgeting app for international students whose money comes from home in one
currency (e.g. Saudi riyals) but who spend in another (e.g. Canadian dollars).
Every balance and expense is shown in **both** currencies.

> Status: week 5 of 6, plus transfers. FastAPI backend + React frontend with a dashboard, budgets, forecast and charts.

## Features so far
- **Sign up / log in** with email + password (Argon2 hashing, JWT tokens)
- Each user picks a **home currency** (e.g. SAR) and **local currency** (e.g. CAD)
- **Accounts** in any supported currency (Saudi bank, Canadian bank, cash...)
- **Expenses and income** with categories, converted at **the exchange rate on the day they happened**
- **Monthly summary**: income, expenses and spending per category, in both currencies
- **Exchange rates and converter**, with history
- **Web app**: sign-up/login screens, accounts, transactions with filters, and a dashboard
- **Dashboard charts**: spending by category (doughnut) and income vs expenses over 6 months (bar)
- **Transfers between your own accounts** (e.g. SAR at home → CAD here): not counted as spending,
  and shows **how much the bank's exchange rate really cost you** compared with the market rate
- **Monthly budgets per category** with progress bars and a warning at 80%; changing a budget never rewrites past months
- **Recurring expenses and income** (weekly, monthly, yearly) that add themselves on their due date
- **Forecast**: the date your money runs out, with a month-by-month breakdown
- **Rates page** with a currency converter; works without any accounts
- **Exchange rate history chart** (30 days, 90 days, 1 year) with the average, highest and lowest rate
- **Transfer provider comparison**: enter each provider's fee and rate, see which one gets the most money across
- **Rate alerts by email**: "tell me when 1 SAR reaches 0.39 CAD"
- **Forgot password** with a one-time emailed link
- **Database migrations** with Alembic, so updates never lose data
- Works on phones and desktops
- 116 automated backend tests

## Design decisions
| Decision | Choice | Why |
|---|---|---|
| Storing money | Integers in minor units (cents/halalas) | Floats cause rounding errors: `0.1 + 0.2 != 0.3` |
| SAR exchange rates | Calculated via the official peg (3.75 SAR = 1 USD) + USD rates from the Frankfurter API | The free API has no SAR; the peg is exact and gives full history |
| API is down | Use the last saved rate | The app keeps working; it only fails if no rate was ever saved |
| Which rate converts an expense | The rate on the expense's date, saved with it | History stays stable and shows what it really cost then |
| Money in vs out | Positive amount + `kind` (expense/income) | Easy to validate and filter; no sign mistakes |
| Categories | Fixed list (for now) | Clean charts, no typos; custom categories later |
| Future-dated expenses | Not allowed yet | No exchange rate exists for a future day; planned payments are recurring items instead |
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
| Transfers: storage | One transfer record + a linked row in each account's history | Balances and histories just work; summaries skip transfer rows; both sides are deleted together |
| Transfers: amounts | Enter what was sent and what actually arrived (pre-filled at market rate) | Records your real rate, so the app can show the cost hidden in the bank's rate |
| Transfers: fees | Optional fee, counted as spending in a "fees" category | A fee is money really lost, unlike the transfer itself |
| "transfer" category | Renamed to "family support" | Money from family is real income; "transfer" now means moving your own money |
| Database changes | Alembic migrations | Versioned, reviewable changes that keep existing data; the app applies them on startup |
| Budgets: repeating | Each budget has a start month and applies until a newer one replaces it | No monthly re-typing, and changing a budget doesn't change whether past months were over or under |
| Budgets: currency | The local currency | It's what you spend day to day; a moving exchange rate doesn't use up your budget |
| Rate history: source | Frankfurter's date-range request, saved in our database | One request for a whole period; later visits only ask for the days still missing |
| Rate history: chart | 30-day, 90-day and 1-year buttons, next to the converter on the Rates page | Compare short and long trends for any two currencies, even with only one bank account |
| Recurring: when due | Added automatically the next time the app is used | No typing and no background job; missed dates are caught up at each date's exchange rate |
| Recurring: no duplicates | A request must first move the due date forward (one atomic update) before adding the transaction | Pages load several things at once, and only one of those requests can win |
| Forecast: everyday spending | Your budgets, spread evenly over each month | Shows what your plan leads to; it warns about spending that has no budget |
| Forecast: budget + recurring in one category | The recurring payment uses up the budget first | Rent with both is only counted once |
| Forecast: income | Only income marked as recurring | A one-time gift isn't assumed to happen again |
| Email | Plain SMTP, set up in a private `.env` file; saved to a folder during development | Works with any email service, and can be tested without one |
| Alerts: when to check | A separate script that runs once a day | Works while the website sleeps; rates are only published once per working day |
| Alerts: repeating | One email, then the alert switches off | No daily spam. A failed email is tried again on the next run |
| Provider prices | Entered by the user | Built-in fees go out of date and would give wrong answers about real money |
| Password reset links | Random, stored only as a hash, work once, for 30 minutes | A leaked database doesn't leak working links |
| After a password reset | Every existing login ends | If someone else was in the account, they're out |
| Reset for an unknown email | Same answer as for a real one | Doesn't reveal who has an account |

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

**Settings:** copy `backend/.env.example` to `backend/.env`. Set `SECRET_KEY` there to keep logins working across restarts.

**Emails:** until you fill in the `SMTP_...` settings, emails are saved as text files in `backend/outbox/`.

**Rate alerts:** run this once a day (in `backend/`), after about 16:00 Central European Time:
```bash
python -m app.check_alerts
```

**Database changes:** the backend applies migrations automatically on startup. To work with them yourself (in `backend/`):
```bash
alembic upgrade head                                  # apply all migrations
alembic revision --autogenerate -m "describe change"  # draft a migration after editing models.py
```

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
    models.py        tables: users, accounts, transactions, transfers, budgets,
                     recurring_items, rate_alerts, password_resets, exchange_rates
    schemas.py       request/response shapes and validation
    money.py         integer money helpers
    rates.py         exchange rates: peg, API, caching, fallback
    recurring.py     due dates, adds recurring items when due
    forecast.py      simulates your balance day by day
    mail.py          sends email, or saves it to a folder
    check_alerts.py  daily script that emails rate alerts
    migrate.py       runs Alembic migrations on startup
    auth.py          password hashing, tokens, current user
    routers/         endpoints: auth, accounts, transactions, transfers, budgets, recurring,
                     forecast, summary, rates, alerts
  migrations/        Alembic migration files (database version history)
  tests/             pytest suite (fake rates, in-memory database, migrations)
frontend/
  src/
    main.tsx         app setup: TanStack Query, router, login state
    App.tsx          routes and login protection
    api/             backend calls: types, fetch wrapper, query hooks
    auth/            login state (token in localStorage)
    pages/           Dashboard, Accounts, Transactions, Budgets, Forecast, Transfers, Rates, Login, Register,
                     ForgotPassword, ResetPassword
    components/      layout, navigation and shared UI pieces
    lib/             money/date formatting, chart setup
```

## Roadmap
- [x] Week 1: backend, login, accounts, expenses, exchange rates
- [x] Week 2: React frontend + dashboard charts
- [x] Week 3: monthly budgets per category, rate history charts
- [x] Week 4: runway forecast ("your money lasts until...") + recurring expenses
- [x] Extra: transfers between accounts, with the real cost of the bank's rate; Alembic migrations
- [x] Week 5: rate alerts by email, compare transfer providers, password reset
- [ ] Week 6: PostgreSQL, deploy, demo GIF

*Not financial advice. Rates are informational, from European Central Bank data via Frankfurter.*
