# MuzLogistics

**MuzLogistics** is an open-source fleet and delivery management platform built for courier teams, freight operators, and growing businesses. It gives you everything you need to run your own shipping and fleet operations—from a customer-facing tracking and rate-estimation website to an operations dashboard for managing every shipment from pickup to doorstep delivery.

- **Live Demo:** [muzlogitics.onrender.com](https://muzlogitics.onrender.com/)

---

## Why MuzLogistics?

Running a fleet or delivery business shouldn't require paying for expensive, locked-in software just to track packages and coordinate dispatch.

MuzLogistics is **100% open source**, meaning you can host it yourself, tailor it to your brand and routes, own all of your customer and delivery records, and grow it alongside your fleet.

---

## Who It's For

- **Fleet & Delivery Operators** managing daily pickups, transit updates, and final deliveries
- **Courier & Freight Startups** looking for a ready-to-use customer website and dispatch dashboard
- **Businesses with In-House Delivery Teams** moving goods by **Air, Sea, or Land**
- **Open-Source Contributors** who want to build practical tools for modern logistics

---

## What Customers Can Do

- **Explore Delivery Services:** Browse available shipping options across Air, Sea, and Land freight.
- **Track Shipments Easily:** Enter a tracking number and freight mode to check delivery status.
- **Estimate Delivery Costs:** Get an instant cost estimate by choosing pickup and destination zones, package size and weight, and extras like fragile handling, express delivery, insurance, or packaging.
- **Find Quick Answers:** Access clear service details, FAQs, and contact information in one place.

---

## What Fleet Teams Can Do

- **Manage Shippers & Receivers:** Keep organized contact profiles and addresses for everyone sending and receiving goods.
- **Automatic Tracking Numbers:** Every new shipment automatically receives a unique tracking ID (tailored to Air, Sea, or Land) and a carrier reference number.
- **Track Every Package & Milestone:** Record package counts, weights, dimensions, and step-by-step location updates as shipments move from **Pending** to **Enroute** to **Delivered**.
- **Protected Delivery Records:** Once a shipment is marked **Delivered**, its details are locked so completed delivery records stay accurate and tamper-proof.
- **Save Time with Bulk Actions:** Mark multiple shipments as delivered at once or export shipment lists to a spreadsheet (CSV) for reporting and record-keeping.
- **Keep Your Site Up to Date:** Add or update customer FAQs directly from your operations dashboard.

---

## Running Your Own Copy

You can run MuzLogistics on your own machine or deploy it for your fleet in a few steps:

### Quick Start with Docker

```bash
git clone https://github.com/surdma/muzlogitics.git
cd muzlogitics
cp .env.example .env
docker compose up --build
```

Then open:
- **Customer Website:** `http://localhost:8000`
- **Fleet Operations Dashboard:** `http://localhost:8000/admin`

### Running Locally

1. Clone the repository and copy `.env.example` to `.env`.
2. Generate a new `SECRET_KEY` and paste it into your `.env` file:
   ```bash
   python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
   ```
3. Install the project dependencies (`pip install -r requirements.txt` or `poetry install`).
4. Set up the database and create your admin login:
   ```bash
   python manage.py migrate
   python manage.py createsuperuser
   ```
5. Start the app:
   ```bash
   python manage.py runserver
   ```

By default, MuzLogistics works out of the box locally with zero database setup, and connects to a production database automatically when `DATABASE_URL` is provided.

---

## Open Source & Contributing

MuzLogistics is built in the open for the logistics and fleet community. Contributions of all kinds are welcome:

- Report bugs or share real-world fleet workflow ideas by opening an **Issue**
- Improve the customer experience, tracking features, or fleet dashboard via a **Pull Request**
- Customize and deploy it for your own delivery operation

If you find MuzLogistics useful for your fleet or project, consider starring the repository!
