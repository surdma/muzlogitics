# MuzLogistics

**MuzLogistics** is a full-stack freight and parcel logistics web platform built with **Django 5**. It combines a customer-facing courier portal with a customized **Django Unfold** operations console for managing shippers, receivers, multi-mode shipments (Air, Sea, and Land), itemized packages, and shipment status history.

- **Live Deployment:** [muzlogitics.onrender.com](https://muzlogitics.onrender.com/)

---

## What the Platform Does

### 1. Customer-Facing Portal
- **Logistics Storefront (`/`):** Presents MuzLogistics' Air, Sea, and Land freight offerings, delivery highlights, and business logistics value propositions.
- **Interactive Tracking & Rate Estimator:** Built with Alpine.js inside a modular `django-cotton` component, allowing visitors to toggle between:
  - **Shipment Tracking** — look up a shipment by tracking ID and freight mode.
  - **Delivery Cost Estimator** — configure pickup origin, destination zone (Near Region, Domestic, International), dimensions (width, height, weight), fragility, express delivery, insurance, and packaging options.
- **Multi-Page Navigation:** Dedicated pages for **Home** (`/`), **Our Service** (`/service`), **Track Shipment** (`/shipment`), **About** (`/about`), **FAQ** (`/faq`), and **Contact** (`/contact`).

### 2. Operations & Admin Console (`/admin/`)
Powered by **Django Unfold** (branded as *MuzLogistics — OTG*), the back-office console serves as the operational control plane for dispatchers and administrators:
- **Automatic Tracking & Reference Generation:** Every new shipment automatically generates:
  - A mode-prefixed tracking number: `AIR<YYMMDD><6-CHAR-HEX>ILG`, `SEA<YYMMDD><6-CHAR-HEX>ILG`, or `LAN<YYMMDD><6-CHAR-HEX>ILG`
  - A unique carrier reference number: `MUZ<YYMMDD>REF<6-CHAR-HEX>`
- **Inline Package & Checkpoint Management:** Add and edit itemized `Package` records (dimensions, weight, piece type, multi-currency pricing) and `ShipmentHistory` status updates inline on each shipment.
- **Delivery Immutability Guard:** Shipments progress through `PENDING` → `ENROUTE` → `DELIVERED`. Once a shipment is marked `DELIVERED`, its core fields automatically lock as read-only and deletion is blocked to preserve delivery audit integrity.
- **Bulk Actions & Reporting:**
  - Bulk **Mark selected shipments as delivered**
  - One-click **Export selected shipments to CSV** (`shipments_export.csv`)
- **Filtering & Role Hygiene:** Custom status filters, pickup date hierarchy, search across tracking numbers/parties/routes, and superuser-only deletion rules for `Shipper` and `Receiver` records.

---

## Tech Stack & Tools

| Layer | Technologies |
| --- | --- |
| **Backend Framework** | Python 3.12+, Django 5.1.7 |
| **Admin Console** | `django-unfold` 0.52 (`filters`, `forms`, `inlines`, `import_export`, `guardian`, `simple_history`) |
| **Domain & Data Packages** | `django-money` (`py-moneyed`), `django-simple-history`, `django-guardian`, `django-import-export`, `python-decouple`, `python-dotenv` |
| **Frontend & UI** | `django-cotton` (component templates), Tailwind CSS v4 (`@tailwindcss/cli`), Flowbite 3.1.2, Alpine.js 3, HTMX 2.0.4 |
| **Asset Pipeline** | `django-compressor` (`rcssmin`, `rjsmin`), WhiteNoise 6.9 |
| **Database** | SQLite (default local dev) / PostgreSQL-ready (`psycopg2-binary`) |
| **WSGI Server & Containers** | Gunicorn 23.0, Docker (`python:3.12-slim`), Docker Compose |
| **Dependency Management** | Poetry (`pyproject.toml` / `poetry.lock`), `requirements.txt`, npm (`package.json`) |
| **Deployment Targets** | Render & Railway |

---

## Project Architecture

```text
muzlogitics/
├── core/                       # Django project configuration
│   ├── settings.py             # App settings, Unfold admin config, WhiteNoise & Compressor
│   ├── urls.py                 # Root URL routing (/admin/ and logistic app)
│   ├── log_config.py           # Dual-mode logging (console in dev, rotating app.log + admin email in prod)
│   ├── wsgi.py / asgi.py       # WSGI & ASGI entrypoints
├── logistic/                   # Core logistics application
│   ├── models.py               # Shipper, Receiver, Shipment, Package, ShipmentHistory, FAQ
│   ├── admin.py                # Unfold ModelAdmin configs, inline tables, CSV export & bulk actions
│   ├── callbacks.py            # Unfold dashboard, badge, permission & environment callbacks
│   ├── views.py / urls.py      # Storefront page views and routes
│   └── migrations/             # Django database migrations
├── templates/                  # Django templates
│   ├── _base.html              # Base layout (HTMX, Flowbite, Alpine.js, compressed Tailwind CSS)
│   ├── index.html, service.html, shipment.html, about.html, contact.html, faq.html
│   └── cotton/                 # Reusable django-cotton UI components (navbar, hero, calculator, footer, etc.)
├── static/                     # Static assets (Tailwind input/output CSS, Alpine.js scripts, images)
├── Dockerfile                  # Production container image (Python 3.12-slim + Gunicorn)
├── docker-compose.yml          # Local Docker Compose setup
├── pyproject.toml              # Poetry project & dependency manifest
├── requirements.txt            # Pinned Python dependencies for container builds
└── package.json                # Tailwind CSS v4 & Flowbite frontend dependencies
```

---

## Data Model Overview

- **`Shipper`** & **`Receiver`**: Sender and recipient profiles (name, full address, international phone number) with audit timestamps.
- **`Shipment`**: Central delivery entity linking a `Shipper` and `Receiver` with auto-generated `tracking_number` and `carrier_reference_no`, origin/destination, weight, product description, total freight, carrier, `shipment_mode` (`AIR` / `SEA` / `LAND`), `payment_mode` (`CASH` / `ONLINE`), `status` (`PENDING` / `ENROUTE` / `DELIVERED`), and pickup/departure/expected delivery timestamps.
- **`Package`**: One-to-many items belonging to a `Shipment`, storing quantity, piece type, description, dimensions (`length`, `width`, `height`), weight, and multi-currency `price` (`MoneyField`, default `USD`).
- **`ShipmentHistory`**: Chronological tracking checkpoints tied to a `Shipment` (timestamp, location, status, updated_by, remarks).
- **`FAQ`**: Frequently asked questions managed directly from the admin console.

---

## Local Development Setup

### Prerequisites
- Python 3.12+
- Poetry (or `pip` + virtualenv)
- Node.js & npm (optional, only needed when recompiling Tailwind CSS)

### 1. Clone & Configure Environment

```bash
git clone https://github.com/surdma/muzlogitics.git
cd muzlogitics
```

Create a `.env` file in the project root:

```env
SECRET_KEY=your-django-secret-key
DEBUG=True
ALLOWED_HOSTS=127.0.0.1,localhost
CSRF_TRUSTED_ORIGINS=http://127.0.0.1:8000,http://localhost:8000
```

### 2. Install Python Dependencies

Using **Poetry**:

```bash
poetry install
```

Or using **pip**:

```bash
python -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Run Migrations & Create an Admin User

```bash
python manage.py migrate
python manage.py createsuperuser
```

### 4. Start the Development Server

```bash
python manage.py runserver
```

- **Storefront:** `http://127.0.0.1:8000/`
- **Admin Console:** `http://127.0.0.1:8000/admin/`

### 5. Rebuilding Tailwind CSS (Optional)

```bash
npm install
npx @tailwindcss/cli -i ./static/src/input.css -o ./static/src/output.css --watch
```

---

## Running with Docker

```bash
docker compose up --build
```

The container runs `makemigrations`, `migrate`, `collectstatic --noinput`, and serves the application via **Gunicorn** on port `8000` (`http://localhost:8000`).

---

## Logging & Production Notes

- **Development (`DEBUG=True`):** Logs stream to the console at `DEBUG` level.
- **Production (`DEBUG=False`):** Logs write to `logs/app.log` via a `RotatingFileHandler` (5 MB per file, 5 backups) and route `ERROR`-level request exceptions to `AdminEmailHandler`.
- **Static Assets:** Served efficiently in production using **WhiteNoise** and minified with **Django Compressor**.
