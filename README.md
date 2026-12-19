# NovaBank — Simple Smart Bank Dashboard (Python / Django)

A clean, modern, deployable **Smart Digital Banking** web application built with **Python & Django**.

> **Disclaimer:** NovaBank is an educational / demo banking system using simulated funds. Do not use it to store real financial credentials or process real money.

## Features

- **Smart Dashboard**: Total balance, monthly income/spending KPIs, savings rate, 6-month Cash Flow bar chart, Spending by Category doughnut chart, accounts strip, recent transactions, and automated Smart Insights.
- **Authentication & Auto-Provisioning**: Sign up / Sign in / Sign out. Every new user automatically receives a **Smart Checking** account, **High-Yield Savings (4.25% APY)** account, a **Virtual Debit Card**, and a **$500.00 demo welcome bonus**.
- **Atomic Banking Operations**: Deposit, withdraw/record expense (with overdraft & freeze protection), internal transfers, and peer-to-peer transfers by Account Number (`NB-XXXX-XXXX`). All balance updates use `Decimal` arithmetic, `transaction.atomic()`, and `select_for_update()`.
- **Multi-Account Management**: Open Checking, Savings, or Reserve accounts; copy account numbers; freeze/unfreeze accounts instantly.
- **Virtual Debit Cards**: Issue styled cards, reveal/hide card number & CVV, freeze/unfreeze cards, and adjust monthly spending limits.
- **Smart Savings Goals**: Create targets, move funds in/out from any account, and track live progress bars.
- **Transactions Ledger & Exports**: Search and filter by account, type, category, or date; view printable receipts; export filtered statements as **CSV**.
- **Smart Financial Insights**: Rule-based analytics detecting savings rate, budget usage, top spending category, unusually large transactions, APY optimization opportunities, and goal completion forecasts.
- **Settings**: Customize currency symbol (`$`, `€`, `£`, `₹`), monthly spending budget, and profile details.
- **Cloud-Ready**: Pre-configured for **Render**, **Railway**, **Docker**, and **PythonAnywhere**, with `/health/` check endpoint, WhiteNoise static file serving, and PostgreSQL (`DATABASE_URL`) support.

## Demo Account

After running `python manage.py seed_demo`:

- **Username:** `demo`
- **Password:** `DemoBank@2026`
- **Peer-to-Peer Transfer Recipient:** `NB-7720-4109` (Alex Rivera)

## Run Locally

```bash
python manage.py makemigrations bank
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Then open **http://127.0.0.1:8000/** in your browser.

To run the automated test suite:

```bash
python manage.py test bank
```

## Deploy Online

### Option 1: Render (Recommended — Free Tier + Blueprint)

1. Push this folder to a **GitHub** repository.
2. Go to [render.com](https://render.com) → **New** → **Blueprint**.
3. Connect your GitHub repo. Render automatically reads `render.yaml`, creates the web service + PostgreSQL database, runs `bash build.sh` (`pip install`, `collectstatic`), runs `migrate` + `seed_demo --if-empty`, and starts **Gunicorn**.

### Option 2: Railway

1. Push to GitHub and create a new project on [railway.app](https://railway.app).
2. Add a **PostgreSQL** plugin (sets `DATABASE_URL` automatically).
3. Add environment variables: `SECRET_KEY`, `DEBUG=False`, `ALLOWED_HOSTS=.railway.app`, `CSRF_TRUSTED_ORIGINS=https://*.railway.app`.
4. Railway uses the included `Procfile` / `Dockerfile` automatically.

### Option 3: Docker (Any VPS / Fly.io / Cloud Run)

```bash
docker build -t novabank .
docker run -p 8000:8000 -e DEBUG=False -e SECRET_KEY=change-me -e ALLOWED_HOSTS=localhost,127.0.0.1 -e SECURE_SSL_REDIRECT=False novabank
```

### Option 4: PythonAnywhere (Zero-Config Free Hosting)

1. Upload/clone the repo on [pythonanywhere.com](https://www.pythonanywhere.com).
2. Create a virtualenv, run `pip install -r requirements.txt`, `python manage.py migrate`, `python manage.py seed_demo`, and `python manage.py collectstatic --no-input`.
3. Configure the Web tab with WSGI pointing to `cashier.wsgi.application` and static files mapping `/static/` → `staticfiles/`.
