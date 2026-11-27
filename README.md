# 🚆 SmartTransport — Unified Multi-Modal Transit & Journey Engine

SmartTransport is a full-stack journey-planning and booking platform integrating long-distance and intracity mobility across **Buses**, **Cabs**, **Trains**, and **Connected Multimodal Itineraries**.

---

## 📑 Table of Contents
1. [Architecture Overview](#-architecture-overview)
2. [Project Structure](#-project-structure)
3. [Quickstart & Local Development](#-quickstart--local-development)
4. [Environment Configuration](#-environment-configuration)
5. [Database Models & Migrations](#-database-models--migrations)
6. [API Catalog & Specification](#-api-catalog--specification)
7. [Phase 4 Multimodal & Recommendation Layer](#-phase-4-multimodal--recommendation-layer)
8. [External Providers & Adapter Architecture](#-external-providers--adapter-architecture)
9. [Admin Operations & Deep Analytics](#-admin-operations--deep-analytics)
10. [Automated Testing Suite](#-automated-testing-suite)
11. [Production Deployment Guide](#-production-deployment-guide)
12. [Feature-Status Matrix & Limitations](#-feature-status-matrix--limitations)

---

## 🏛 Architecture Overview

```
                                      +------------------------------------+
                                      |     Client Browser (HTML5/CSS3)    |
                                      |   Leaflet Map + Real-time Telemetry|
                                      +-----------------+------------------+
                                                        |
                                          HTTP REST / WebSocket Stream
                                                        |
                                                        v
                                      +------------------------------------+
                                      |     Reverse Proxy (Nginx)          |
                                      |  Gzip, SSL/TLS, Security Headers   |
                                      +-----------------+------------------+
                                                        |
                                                        v
                                      +------------------------------------+
                                      |     FastAPI Backend (Async Python) |
                                      |  JWT Auth, Routing, Fares, Bookings|
                                      +--------+------------------+--------+
                                               |                  |
                       +-----------------------+                  +-----------------------+
                       v                                                                  v
        +-----------------------------+                                    +-----------------------------+
        |   Database Layer            |                                    |   External Provider Layer   |
        |   - Async SQLAlchemy        |                                    |   - OSRM / Nominatim (Live) |
        |   - SQLite (Dev/Zero-setup) |                                    |   - IRCTC Rail (Sandbox)    |
        |   - PostgreSQL (Production) |                                    |   - RedBus Transit (Sandbox)|
        |   - Alembic Migrations      |                                    |   - CabFleet (Sandbox)      |
        +-----------------------------+                                    |   - Razorpay (Test Gateway) |
                                                                           +-----------------------------+
```

### Key Architectural Highlights
- **Unified Journey Engine**: Blends point-to-point on-demand cabs with scheduled long-haul buses and trains into unified multi-leg itineraries.
- **Authoritative Server-Side Pricing**: Frontend-supplied fares are never trusted. All fares are calculated from verified highway distance and database-backed fare rules.
- **Idempotency & Concurrency Safety**: Prevents duplicate submissions and concurrent double-charges via unique idempotency keys and database constraints.
- **Provider Adapter Pattern**: Complete separation of abstract contracts from concrete provider drivers, guaranteeing zero vendor lock-in.

---

## 📁 Project Structure

```
smarttransport/
├── index.html                   # Phase 1 & 3 & 4 Frontend interface
├── main.js                      # Centralized apiClient, Leaflet integration & UI state
├── style.css                    # Responsive design system & micro-animations
├── docker-compose.yml           # Production multi-container orchestration
├── nginx.conf                   # Production Nginx reverse proxy configuration
├── README.md                    # Project documentation
│
└── backend/
    ├── Dockerfile               # Production multi-stage backend container
    ├── requirements.txt         # Pinned backend dependencies
    ├── alembic.ini              # Alembic migration configuration
    ├── seed.py                  # Database demo seed script
    ├── .env.example             # Local development environment template
    ├── .env.production.example  # Production environment template
    ├── backups/                 # Automated database snapshots directory
    │
    ├── alembic/                 # Database migration versions
    │   └── versions/
    │
    ├── scripts/
    │   └── backup_db.py         # Automated database snapshot and rotation script
    │
    ├── app/
    │   ├── main.py              # FastAPI app lifecycle, security headers & error handlers
    │   ├── api/
    │   │   ├── router.py        # Central API router mount
    │   │   ├── auth.py          # Registration, login, profile & preferences
    │   │   ├── transport.py     # Highway route estimation & single-mode search
    │   │   ├── multimodal.py    # Phase 4 multimodal journey planner & interchange hubs
    │   │   ├── bookings.py      # Booking lifecycle, payments & cancellations
    │   │   ├── tracking.py      # WebSocket real-time GPS telemetry
    │   │   ├── admin.py         # Role-based admin hub & deep analytics
    │   │   ├── providers.py     # Provider status and adapter health
    │   │   └── health.py        # System health & liveness probes
    │   │
    │   ├── core/
    │   │   ├── config.py        # Environment settings (Pydantic Settings)
    │   │   ├── database.py      # Async SQLAlchemy engine & session factory
    │   │   └── security.py      # Bcrypt hashing, JWT encoding/decoding & role dependencies
    │   │
    │   ├── models/              # SQLAlchemy declarative ORM models
    │   │   ├── user.py          # Users & traveler preferences
    │   │   ├── booking.py       # Persistent booking records
    │   │   ├── payment.py       # Payment orders, verification & refunds
    │   │   ├── operator.py      # Transit operators
    │   │   ├── vehicle.py       # Fleet vehicles
    │   │   ├── route.py         # Verified transit routes
    │   │   ├── schedule.py      # Timetable departures & arrivals
    │   │   ├── fare_rule.py     # Per-km fare rules
    │   │   ├── notification.py  # Outbox audit log
    │   │   └── driver_location.py # Telemetry coordinates
    │   │
    │   ├── schemas/             # Pydantic v2 validation models
    │   │   ├── user.py
    │   │   ├── booking.py
    │   │   ├── transport.py
    │   │   └── multimodal.py
    │   │
    │   └── services/            # Core business logic services
    │       ├── routing.py       # OSRM + Nominatim route estimation & city cache
    │       ├── transport.py     # Deterministic fare calculation & sorting
    │       ├── multimodal.py    # Multimodal journey generator & timetable validator
    │       ├── recommendation.py# Multi-objective ranking & user personalization
    │       ├── payment.py       # Payment lifecycle & refunds
    │       ├── notification.py  # Notification dispatch & dev outbox
    │       ├── driver_simulator.py # Live GPS coordinate simulation
    │       └── providers/       # Phase 4 Third-Party Adapter Layer
    │           ├── base.py      # Abstract interfaces (Routing, Transport, Payment)
    │           ├── adapters.py  # Concrete adapters (OSRM, IRCTC, RedBus, CabFleet)
    │           └── registry.py  # Central provider registry & health reporting
    │
    └── tests/                   # Pytest test suite (32 tests passing)
        ├── conftest.py          # In-memory SQLite fixtures & test client
        ├── test_health.py       # Health check tests
        ├── test_auth.py         # Authentication & profile tests
        ├── test_transport.py    # Highway routing & search tests
        ├── test_bookings.py     # Booking lifecycle & persistence tests
        ├── test_phase3.py       # Idempotency, payments, refunds & admin tests
        └── test_phase4.py       # Multimodal, recommendations, adapters & analytics tests
```

---

## 🚀 Quickstart & Local Development

### Prerequisites
- Python 3.11+
- Node / HTTP server (or Python `http.server`)

### Step 1: Set up the Backend
```bash
cd backend

# Create virtual environment
python -m venv venv
# Windows:
.\venv\Scripts\activate
# Linux/macOS:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
copy .env.example .env

# Run database migrations and seed demo data
alembic upgrade head
python seed.py

# Start FastAPI development server
uvicorn app.main:app --reload --port 8000
```
API Documentation will be live at:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

### Step 2: Serve the Frontend
In a new terminal window:
```bash
# From repository root:
python -m http.server 8080
```
Open `http://localhost:8080` in your web browser.

---

## ⚙️ Environment Configuration

The backend is configured via `.env`. Available variables:

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `DATABASE_URL` | `sqlite+aiosqlite:///./smarttransport.db` | Database connection string. Use `postgresql+asyncpg://...` for production. |
| `SECRET_KEY` | `dev_smarttransport_phase2_...` | Cryptographic secret for signing JWT tokens. |
| `JWT_ALGORITHM` | `HS256` | JWT signing algorithm. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | Token expiration period. |
| `CORS_ORIGINS` | `http://localhost:8080,...` | Comma-separated list of allowed CORS origins. |
| `HOST` | `0.0.0.0` | Server listen host. |
| `PORT` | `8000` | Server listen port. |
| `DEBUG` | `false` | Enable SQL query logging and verbose traces. |

---

## 🗄 Database Models & Migrations

The database is built on SQLAlchemy 2.0 with asynchronous drivers (`aiosqlite` for local dev; `asyncpg` for production).

### Core Tables
1. `users`: Credentials, full names, roles (`user`, `admin`), and Phase 4 traveler preferences (`preferred_transport`, `travel_priority`, `max_transfers`).
2. `bookings`: Authoritative booking records, travel dates, passenger counts, status (`pending`, `confirmed`, `cancelled`, `completed`), and payment status (`unpaid`, `pending`, `paid`, `refunded`, `failed`).
3. `payments`: Payment orders, currency, gateway transaction IDs, and idempotency keys.
4. `operators`: Bus, Cab, and Train transport operators.
5. `vehicles`: Vehicle inventory, classes, and capacities.
6. `routes`: Origin/Destination pairs with verified road distances and durations.
7. `schedules`: Scheduled departure/arrival timetables and available seat counts.
8. `fare_rules`: Base fares and rate-per-kilometer rules.
9. `notifications`: Outbox audit log for booking confirmations, cancellations, and refunds.
10. `driver_locations`: Real-time driver GPS tracking points.

### Running Migrations
```bash
# Apply pending migrations
alembic upgrade head

# Generate a new migration
alembic revision --autogenerate -m "add_new_feature"
```

---

## 📡 API Catalog & Specification

### 1. System & Health
- `GET /` — Root service information.
- `GET /api/health` — Database connectivity probe and system health check.

### 2. Authentication & Profile (`/api/auth`)
- `POST /api/auth/register` — Register a new account; returns JWT token.
- `POST /api/auth/login` — Sign in with email and password.
- `GET /api/auth/me` — Retrieve current authenticated user profile and travel preferences.
- `PUT /api/auth/me` — Update full name, phone, preferred transport, and travel priority.

### 3. Transport & Single-Mode Search (`/api/transport`)
- `GET /api/transport/route-estimate?origin=Delhi&destination=Jaipur` — Geocodes cities and calculates driving distance/duration via OSRM.
- `POST /api/transport/search` — Search single-mode options (buses, cabs, trains) with deterministic sorting (`cheapest`, `fastest`, `balanced`).

### 4. Multimodal Journey Planning (`/api/multimodal`)
- `POST /api/multimodal/plan` — Plans and scores direct and multi-leg connected itineraries (Cab + Train, Bus + Train).
- `GET /api/multimodal/hubs` — Lists verified regional interchange hubs (e.g. Mathura, Gurgaon, Lonavala).

### 5. Bookings & Lifecycle (`/api/bookings`)
- `POST /api/bookings` — Create a new pending booking with server-side fare verification and idempotency duplicate prevention.
- `GET /api/bookings` — List authenticated user's booking history.
- `GET /api/bookings/{booking_ref}` — Fetch details for a specific booking.
- `PATCH /api/bookings/{booking_ref}/cancel` — Cancel a booking with reason; initiates automated refund.
- `POST /api/bookings/{booking_ref}/pay` — Generate a server payment order.
- `POST /api/bookings/{booking_ref}/pay/verify` — Verify payment completion and confirm booking.
- `POST /api/bookings/{booking_ref}/quick-confirm` — One-step simulated checkout (useful for demo/testing).

### 6. Live Telemetry (`/api/tracking` & `/api/ws`)
- `GET /api/tracking/{booking_ref}/driver` — Fetch current driver GPS coordinates.
- `WebSocket /api/ws/tracking/{booking_ref}` — Real-time GPS stream with vehicle progress and speed.

### 7. External Providers & Adapters (`/api/providers`)
- `GET /api/providers/status` — Operational health and credential status across all integrated third-party adapters.

### 8. Admin Operations Hub (`/api/admin`) *(Requires Admin Role)*
- `GET /api/admin/stats` — High-level dashboard aggregate counts.
- `GET /api/admin/analytics/detailed` — Route popularity rankings, cancellation rates, mode share distributions, and revenue totals.
- `GET /api/admin/bookings` — Filterable bookings management list.
- `PATCH /api/admin/bookings/{booking_ref}/status` — Manually transition booking status.
- `GET /api/admin/operators` / `POST /api/admin/operators` / `DELETE /api/admin/operators/{id}` — Manage operators.
- `GET /api/admin/fare-rules` / `POST /api/admin/fare-rules` / `DELETE /api/admin/fare-rules/{id}` — Manage pricing rules.
- `GET /api/admin/notifications` — View dev-mode outbox audit log.

---

## 🌐 Phase 4 Multimodal & Recommendation Layer

### Feasibility Checking & Transfer Buffers
When combining transport legs, the engine enforces strict schedule validation:
- **Minimum Transfer Buffer**: Platform transfers require at least 20 minutes between Leg 1 arrival and Leg 2 departure.
- **Infeasible Handling**: If connection buffer is violated (e.g. 5 minutes available), the itinerary is explicitly flagged (`is_feasible=False`) with a warning. **It is never hidden, faked, or marked optimal.**

### Recommendation Optimization Formula
Candidate itineraries are scored on a scale of **0.0 to 100.0**:
$$\text{Cost Penalty} = w_{\text{fare}} \cdot \tilde{F} + w_{\text{dur}} \cdot \tilde{D} + w_{\text{trans}} \cdot \tilde{T} + w_{\text{co2}} \cdot \tilde{C}$$
$$\text{Base Score} = \max(0, 100 - (\text{Cost Penalty} \times 80))$$
Where $\tilde{F}, \tilde{D}, \tilde{T}, \tilde{C}$ are normalized metrics (0 = best, 1 = worst) and weights depend on user priority:
- **Balanced**: $w = [0.35, 0.35, 0.20, 0.10]$
- **Cheapest**: $w = [0.60, 0.20, 0.10, 0.10]$
- **Fastest**: $w = [0.20, 0.60, 0.10, 0.10]$
- **Fewest Transfers**: $w = [0.25, 0.25, 0.40, 0.10]$
- **Eco-Friendly**: $w = [0.20, 0.20, 0.10, 0.50]$

### Personalization vs. Rule-Based Baseline
- **Baseline ($\le 1$ booking)**: Utilizes the balanced optimization formula. Explains: *"Rule-based baseline (balanced cost, duration, and transfer efficiency)"*.
- **Personalized ($\ge 2$ bookings)**: Analyzes user's historical mode share and spend sensitivity, awarding an affinity boost (+8 points) to matching modes. Explains: *"Personalized based on N previous journeys"*.

---

## 🔌 External Providers & Adapter Architecture

The system utilizes an abstract Adapter Pattern (`BaseTransportProvider`, `BaseRoutingProvider`, `BasePaymentProvider`):

| Provider | Category | Current Status | Required Production Credentials |
| :--- | :--- | :--- | :--- |
| **OSRM & Nominatim** | Highway Routing & Geocoding | **Live Operational** | None (Public OpenStreetMap API) |
| **IRCTC / CRIS** | Rail Schedule & Booking | **Sandbox Adapter** | `IRCTC_B2B_TOKEN`, `CRIS_MERCHANT_ID` |
| **RedBus / VRL** | Bus Inventory Aggregator | **Sandbox Adapter** | `REDBUS_PARTNER_API_KEY`, `OTA_CLIENT_SECRET` |
| **CabFleet Dispatch** | On-Demand Ride Hailing | **Sandbox Adapter** | `FLEET_DISPATCH_API_KEY`, `UBER_SERVER_TOKEN` |
| **Razorpay / Stripe** | Payment Gateway | **Test Mode** | `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET` |

---

## 🧪 Automated Testing Suite

SmartTransport features an automated test suite executed with pytest on an isolated in-memory SQLite schema.

### Running the Tests
```bash
pytest backend/tests -v
```

### Test Coverage Summary (32/32 Passing)
- `test_auth.py` (7 tests): Registration, duplicate handling, input validation, JWT login, profile updates, and travel preferences.
- `test_health.py` (2 tests): Liveness probes and root metadata.
- `test_transport.py` (5 tests): Geocoding, OSRM fallback, sorting algorithms (`cheapest`, `fastest`, `balanced`).
- `test_bookings.py` (3 tests): Booking persistence, access control, and cancellations.
- `test_phase3.py` (5 tests): Idempotency duplicate prevention, payment orders, auto-refunds, admin authorization, and driver GPS simulator.
- `test_phase4.py` (10 tests): Multimodal journey planning, infeasible connection handling, recommendation ranking, personalization vs baseline, adapter registry, provider status API, detailed analytics, security headers, and user preference persistence.

---

## 🚢 Production Deployment Guide

### Option 1: Docker Compose (Recommended)
```bash
# 1. Clone repository
git clone https://github.com/example/smarttransport.git
cd smarttransport

# 2. Configure production secrets
copy backend\.env.production.example backend\.env.production
# Edit backend\.env.production with real passwords and SECRET_KEY

# 3. Launch full stack (PostgreSQL + FastAPI + Nginx)
docker compose up -d --build
```
The application will be served at `http://localhost` (or your domain).

### Option 2: Automated Database Snapshots
Run the backup script manually or configure it as a daily cron job:
```bash
python backend/scripts/backup_db.py
```
Snapshots are stored in `backend/backups/` and rotated automatically (retains last 7 backups).

---

## 📊 Feature-Status Matrix & Limitations

| Feature | Implementation State | Verification Status | Notes |
| :--- | :--- | :--- | :--- |
| **Highway Geocoding & Routing** | **Completed (Live)** | Verified via OSRM + Nominatim | Real road distance and duration calculations. |
| **Single-Mode Search** | **Completed** | Verified | Bus, Cab, and Train inventory with sorting. |
| **Multimodal Journey Planner** | **Completed** | Verified via test suite & UI | Connects Cab + Train and Bus + Train with transfer hubs. |
| **Recommendation Engine** | **Completed** | Verified via test suite & UI | Multi-objective scoring and personalization. |
| **Booking Lifecycle** | **Completed** | Verified in SQLite / Postgres | `pending` $\to$ `confirmed` $\to$ `completed` / `cancelled`. |
| **Payment Orders & Verification** | **Simulated / Test Mode** | Verified with test gateway | Server-verified orders, test verification, and automated refunds. |
| **Live Telemetry & GPS Tracking** | **Completed** | Verified via WebSockets | Real-time coordinate interpolation and Leaflet car marker. |
| **Admin Operations & Analytics** | **Completed** | Verified via RBAC & Analytics API | Route popularity, conversion rates, and revenue breakdown. |
| **IRCTC / Rail Live Inventory** | **Simulated (Sandbox)** | Explicitly documented | Requires enterprise CRIS B2B credentials for live booking. |
| **RedBus / OTA Live Inventory** | **Simulated (Sandbox)** | Explicitly documented | Requires partner OTA merchant credentials. |
| **Live SMS/Email Dispatch** | **Dev Mode Outbox** | Logged to database | Switchable to SendGrid/Twilio by supplying SMTP credentials. |
