# SmartRoute

SmartRoute is an AI-powered delivery delay and logistics analysis system.

## Current stage

The authenticated React/Vite frontend is connected through Flask to the MySQL
database, including the dashboard, shipment management, data analytics, and
historical-data-based delay predictions, route analysis, and shipment progress
tracking, customer feedback and complaint management, plus shipment
notifications and alert history, rule-based business intelligence, and
dataset management with sample-data generation.

## Frontend

```powershell
cd frontend
npm install
npm run dev
```

In development, frontend requests use Vite's same-origin `/api` proxy to
`http://127.0.0.1:5000`. For a separately hosted API, set `VITE_API_URL` to
its origin (for example, `https://api.example.com`) and configure
`FRONTEND_ORIGINS` in the backend to include the frontend origin.

## Backend

```powershell
cd "E:\SMART ROUTE 1\backend"
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
python app.py
```

Verify the API directly at `http://localhost:5000/api/health` and through the
frontend proxy at `http://localhost:5173/api/health`. Both report whether the
configured database connection succeeds.

## Authentication

The login and registration pages use `/api/auth/login`,
`/api/auth/register`, `/api/auth/logout`, and `/api/auth/me`. Passwords are
stored as Werkzeug password hashes; sessions use HttpOnly, SameSite=Lax
cookies. Registration assigns the basic `user` role. Promote an account to
admin only through a trusted database administrator:

```sql
UPDATE users SET role = 'admin' WHERE email = 'admin@example.com';
```

For HTTPS deployments, set `SESSION_COOKIE_SECURE=1` and replace the
development secret values in `backend\.env`.

## Dashboard

The protected dashboard reads all KPI and chart values from MySQL through:

- `GET /api/dashboard/summary`
- `GET /api/dashboard/performance`
- `GET /api/dashboard/delays`

Each endpoint accepts optional `start_date` and `end_date` (`YYYY-MM-DD`) and
`location` query parameters. Date filters use shipment order dates; a location
matches either the route origin or destination. The dashboard includes
shipment totals, delivery status, on-time rate, delivery time and cost, route,
location, driver, warehouse, monthly, and delay-context views.

The high-risk KPI counts pending or in-transit shipments past their expected
delivery date. Delay-context charts show stored traffic and weather conditions
for delayed shipments and do not claim those conditions caused the delay.
When the database has no matching shipment records, the dashboard shows real
zero/empty states instead of sample figures.

## Data analytics

The protected analytics page and API provide route, location, driver, and
warehouse performance summaries:

- `GET /api/analytics/routes`
- `GET /api/analytics/locations`
- `GET /api/analytics/drivers`
- `GET /api/analytics/warehouses`

Each endpoint accepts the same optional date and location filters as the
dashboard and returns an `items` array. Location totals count a shipment at
both its origin and destination. Delay-context visualizations report recorded
traffic and weather associations and do not claim those conditions caused a
delay. Analytics are based on saved shipment records; missing data is shown as
an empty state.

## Route analysis and shipment tracking

The protected Route Analysis page uses `GET /api/analytics/routes` and
`GET /api/shipments/options` to compare shipment counts, late/delayed outcomes,
on-time delivery rates, delivery times, distances, and costs. Filters use order
dates and route locations. Corridor alternatives are only compared when
separate route records exist for the same origin and destination. The corridor
diagram is schematic, not a geographic map; empty history produces empty
states rather than sample metrics.

Shipment details include a progress estimate from recorded shipment status and
schedule dates through `GET /api/shipments/<id>/tracking`. This is simulated
status-derived tracking, not live GPS or a recorded location history; it does
not send route locations to third-party mapping services.

## Customer feedback and complaints

The protected Customer Feedback page lets an authenticated user submit a
1-5-star delivery rating, written experience, and/or a complaint tied to a
shipment. The shipment ID and customer name must match the shipment record.
Customers can look up their feedback and complaint status using those same
details. Customer records are stored in the `customer_feedback` and
`complaints` tables defined in `database/schema.sql`.
For an existing database missing either table, rerun the idempotent schema
script to create it.
The shipment ID and name check is a prototype reference check, not secure
customer-account verification; production deployments should link customer
accounts to customer records and require appropriate authentication.

Staff roles (`admin`, `analyst`, and `operator`) can view rating and complaint
analytics and recent records. Admins and operators can update complaint
statuses (`open`, `in_progress`, `resolved`, or `closed`). The protected API
provides `POST /api/feedback`, `GET /api/feedback/customer`,
`GET /api/feedback`, `GET /api/feedback/summary`, and
`PATCH /api/feedback/complaints/<id>`.

## Notifications and alerts

The protected Notifications page displays per-user history, unread counts,
critical alerts, and shipment status changes. Users can mark notifications as
read individually or in bulk. Updating a shipment status creates a
status-update notification for active users in the same transaction. Active
administrators can refresh shipment alerts; overdue pending/in-transit
shipments and delayed or late-delivered shipments create deduplicated
administrator alerts.

The API provides `GET /api/notifications`,
`GET /api/notifications/summary`, `PATCH /api/notifications/<id>/read`,
`POST /api/notifications/read-all`, and admin-only
`POST /api/notifications/refresh`. Administrators can generate or refresh
shipment alerts from the Notifications page.

## Business intelligence

The protected Business Insights page compares order-date periods and generates
transparent findings from saved shipments. It reports changes in on-time
delivery, location delay trends, routes below the current overall on-time rate,
warehouses with higher recorded processing time, and same-corridor routes with
lower recorded average costs. The API is `GET /api/business-intelligence` and
accepts the standard optional date and location filters.

When dates are omitted, the current period is the latest 30 days represented
in the matching shipment data; the preceding period has the same length.
Location increases require at least three shipments in each period and a delay
rate rise of at least five percentage points. route comparisons require at least three completed deliveries and a rate at
least ten percentage points below the overall rate. Warehouse processing
findings require at least three recorded processing measurements and an
average at least 25% above the measurement-weighted network average. Cost
comparisons require separate routes for the same corridor, at least three
completed deliveries per route, and on-time rates within five percentage
points.

These are deterministic, explainable comparisons—not generative AI, causal
claims, or guaranteed savings. Delay rates count delayed-status and delivered-
late shipments against all shipments. Missing or insufficient history is
shown as an empty state instead of sample data.

## Dataset management

The protected Data Management page summarizes the current shipment records and
customer ratings, downloads a CSV export of stored shipments, and imports
validated CSV or `.xlsx` files through the atomic shipment importer.

`GET /api/datasets/sample.csv` creates a downloadable CSV with exactly 1,000
synthetic shipment records. It includes the shipment dates, route, distance,
traffic and weather conditions, processing time, driver, cost, status, and
customer-rating fields required by the Stage 15 sample specification. The
records include delivered and delayed shipments; ratings are included for
some completed deliveries. Active driver and warehouse IDs are used when
available, otherwise those optional assignment values are blank. Generating
or downloading the sample does not write to the database.

`GET /api/datasets/summary` reports current record counts and data-quality
coverage. `GET /api/datasets/export.csv` exports the records currently stored
in MySQL, including the latest rating when one exists. Import remains a
separate user action, accepts up to 5,000 rows per file, validates the entire
file before saving, and stores an optional `Customer Rating` as shipment
feedback in the existing feedback table.

## Delay predictions

The protected Predictions page estimates delay probability, a Low/Medium/High
risk category, estimated delivery time, and model feature importance. The API
provides:

- `GET /api/predictions/status` for historical training-data readiness.
- `POST /api/predictions/delay` for a prediction using route, schedule,
  distance, traffic, weather, and warehouse-processing inputs.

The Random Forest models train from saved delayed and completed shipment
outcomes when a prediction is requested. At least five on-time and five delayed
historical records are required; otherwise the API reports what data is
missing and does not invent a prediction. Validation scores use a held-out
subset of that history. Feature importance describes model associations, not
causation, and results are estimates rather than guarantees.

## Shipment management

The protected shipment module supports:

- `GET /api/shipments` with Shipment ID search, status/origin/destination/date
  filters, whitelisted sorting, and bounded pagination.
- `POST /api/shipments`, `GET /api/shipments/<id>`,
  `PUT /api/shipments/<id>`, and `DELETE /api/shipments/<id>`.
- `POST /api/shipments/import` for CSV and `.xlsx` files, limited to 5,000
  rows and 10 MB. Imports validate every row before writing and commit as one
  transaction; a rejected row leaves the database unchanged.

Shipment IDs are user-provided. Customer and route records are matched by name
and origin/destination or created when needed. Driver and warehouse assignments
are optional and must reference existing records. Delivered shipments require
an actual delivery date. The import page provides a CSV template.

## Database

Install and start MySQL Server 8.0.16 or later, then create the database schema
using MySQL Workbench or the MySQL command-line client:

```powershell
Get-Content ..\database\schema.sql | mysql -u root -p
```

Set `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, and `MYSQL_PASSWORD` in
`backend\.env` to match your local MySQL setup. Keep `MYSQL_DATABASE=smartroute`
to match the supplied schema.

Run the backend tests with:

```powershell
python -m unittest discover -s tests
```
