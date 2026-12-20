<div align="center">

<img src="fleet_track/public/images/fleettrack-logo.svg" width="72" alt="FleetTrack logo">

# FleetTrack

**Fleet, trip and vehicle maintenance management for Frappe**

Vehicles · Drivers · Trips & Proof of Delivery · Live Map · Fuel Analytics · Preventive Maintenance · Tyres · Compliance · Mobile Driver App

![Frappe](https://img.shields.io/badge/Frappe-v14%20%7C%20v15%20%7C%20v16-0089FF?logo=frappe&logoColor=white)
![ERPNext](https://img.shields.io/badge/ERPNext-optional-2F9E44)
![Vue](https://img.shields.io/badge/Vue-2%20on%20v14-42b883?logo=vuedotjs&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-yellow)

</div>

---

FleetTrack runs a delivery or service fleet end to end. Dispatchers plan and dispatch trips. Drivers run them from a **mobile driver app** that captures odometer readings, live GPS, signatures and photos. Managers watch the fleet on a **live map**, and the system keeps every vehicle serviced, insured and fuel-efficient.

It runs on **plain Frappe**. When **ERPNext** is installed as well, FleetTrack adds accounting fields and books maintenance, fuel and trip expenses as Journal Entries.

## Table of contents

- [Features](#features)
- [How a trip flows](#how-a-trip-flows)
- [Modules and DocTypes](#modules-and-doctypes)
- [Installation](#installation)
- [Getting started](#getting-started)
- [The driver app](#the-driver-app)
- [Roles and permissions](#roles-and-permissions)
- [Reports and dashboard](#reports-and-dashboard)
- [Automation](#automation)
- [Business rules](#business-rules)
- [ERPNext integration (optional)](#erpnext-integration-optional)
- [API](#api)
- [Running tests](#running-tests)
- [Project structure](#project-structure)
- [Technical highlights](#technical-highlights)
- [Roadmap](#roadmap)
- [License](#license)

## Features

### Fleet
- **Vehicles**:
  - the license plate is the ID
  - make, model, fuel type, tank size, payload and target fuel efficiency
  - lifetime statistics: trips, distance, fuel, and fuel and maintenance cost
- **Vehicle status is automatic**:
  - **On Trip** while a trip is running
  - **In Maintenance** while a workshop job is open
  - **Out of Service** when an incident leaves it undrivable
  - back to **Available** when that ends
- **Drivers**:
  - licence details with expiry tracking
  - a 12-month **safety score** and **on-time %**
  - one-click invite to the driver app
- **Assignment is two-way**: setting a vehicle's driver also updates the driver's vehicle.

### Trips and delivery
- **Trip lifecycle**: Planned → Dispatched → In Progress → Completed, or Cancelled with a reason.
- **Stops**: each has a contact, coordinates, items and its own progress (Pending → Arrived → Completed / Failed / Skipped).
- **Dispatch checks** before a vehicle leaves:
  - no double-booking of the vehicle or driver
  - vehicle condition
  - expired or missing insurance and registration
  - overdue service
  - driver status and licence
  - payload
- **Proof of delivery**:
  - recipient name, on-screen **signature**, photo and GPS position
  - failed deliveries record a reason
- **Trip profitability**: revenue minus fuel and approved expenses.
- **Calendar view** of all trips, and a printable **Trip Sheet**.

### Live tracking
- **Fleet Map** desk page:
  - Leaflet map with every vehicle colour-coded by status
  - positions update in **realtime** through Socket.IO as drivers move
- **Trip routes**: the GPS trail with stops drawn on the map.
- **Location history** is kept for a configurable number of days, then purged.

### Fuel
- **Fuel logs** with full-tank to full-tank efficiency. Partial top-ups are counted correctly.
- **Anomaly detection**: fills are flagged when efficiency deviates from the vehicle's target, or the quantity is larger than the tank.
- **Backdated fills** recalculate the next full fill automatically.

### Maintenance
- **Preventive maintenance plans**:
  - created automatically for each new vehicle from the Service Type catalogue
  - intervals by **distance and/or time**, whichever comes first
  - status OK / Due Soon / Overdue
- **Service records** (work orders):
  - parts and labour lines
  - downtime tracking
  - completing a service resets the plan; cancelling it rolls the plan back
- **Tyres**: fit, rotate, remove, inspect and scrap, with a movement history, distance per fitment, wear % (from tread depth or distance) and cost per km.

### Compliance and safety
- **Vehicle documents** (insurance, registration, road tax, fitness and more):
  - expiry status
  - reminders at 30 days, 7 days, 1 day, on the day, then weekly
  - one-click renewal
- **Driver licence** expiry with the same reminder schedule.
- **Incidents** (accidents, breakdowns, fines, theft):
  - severity, injuries, fault
  - insurance claim tracking
  - linked repair records
  - managers are alerted immediately for serious incidents

### Expenses
- **Trip expenses** (tolls, parking, food, repairs) submitted from the driver app with a receipt photo.
- Optional auto-approval below a limit; otherwise approve or reject with a reason, and the driver is notified.

## How a trip flows

```mermaid
sequenceDiagram
    participant D as Dispatcher
    participant FT as FleetTrack
    participant Dr as Driver app
    participant M as Fleet Map

    D->>FT: Create trip (vehicle, driver, stops)
    FT-->>D: Readiness check (bookings, documents, service, licence)
    D->>FT: Dispatch
    FT-->>Dr: Notification "New trip"
    Dr->>FT: Start trip + odometer + GPS
    FT-->>FT: Vehicle On Trip, odometer validated
    loop While driving
        Dr->>FT: GPS ping (every 60 s)
        FT-->>M: Realtime position update
    end
    Dr->>FT: Arrived / Proof of delivery (signature, photo)
    Dr->>FT: Fuel log, expense, incident
    Dr->>FT: Complete trip + odometer
    FT-->>FT: Distance, on-time, costs, profit, driver score
    FT-->>FT: Maintenance plan re-checked against new odometer
```

## Modules and DocTypes

| Module | DocTypes |
|---|---|
| **Fleet Setup** | Fleet Settings *(single)*, Vehicle Type, Fleet Vehicle, Fleet Driver, Service Type |
| **Fleet Operations** | Fleet Trip, Fleet Trip Stop *(child)*, Delivery Proof, Fuel Log, Trip Expense, Vehicle Location Log |
| **Fleet Maintenance** | Maintenance Plan, Maintenance Plan Item *(child)*, Service Record *(submittable)*, Service Record Item *(child)*, Tyre, Tyre Movement *(child)* |
| **Fleet Compliance** | Vehicle Document Type, Vehicle Document, Fleet Incident |

That is 20 DocTypes, plus 1 desk page, 6 script reports, 8 number cards, 5 dashboard charts, 3 print formats and a workspace.

> The DocTypes are prefixed with *Fleet* (`Fleet Vehicle`, `Fleet Driver`, `Fleet Trip`) so they never clash with ERPNext's own `Vehicle`, `Driver` and `Delivery Trip`.

## Installation

Use the branch that matches your bench:

| Branch | Frappe | ERPNext (optional) | Python |
|---|---|---|---|
| [`version-16`](https://github.com/usama425/fleet_track/tree/version-16) | v16 | v16 | 3.14 |
| [`version-15`](https://github.com/usama425/fleet_track/tree/version-15) | v15 | v15 | 3.10 or newer |
| [`version-14`](https://github.com/usama425/fleet_track/tree/version-14) | v14 | v14 | 3.10 or newer |

```bash
cd ~/frappe-bench

# get the app (the branch must match your Frappe version)
bench get-app https://github.com/usama425/fleet_track --branch version-14

# install on any site (ERPNext is optional)
bench --site your-site.local install-app fleet_track
bench build --app fleet_track
bench --site your-site.local migrate
```

Requirements:
- Frappe v14, v15 or v16
- ERPNext v14, v15 or v16, optional

The driver app is a Vue 3 single-page app compiled by Frappe's own asset pipeline (esbuild with the Vue SFC plugin). `bench build` builds it, with no separate `npm install`. Frappe 14 ships Vue 2, so the `version-14` branch carries the same app written for Vue 2.

On install, FleetTrack creates:
- **Roles**: Fleet Manager, Dispatcher, Fleet Mechanic and Driver (the Driver role has no desk access)
- **Vehicle Types**: Car, Van, Light Truck, Heavy Truck, Motorbike and Bus, with target efficiencies
- **Service Types** with intervals: oil change, tyre rotation, brakes, air filter, general service and coolant
- **Vehicle Document Types**: insurance, registration, road tax, fitness, permit and emission
- **Fleet Settings** filled with sensible defaults

## Getting started

1. Open **FleetTrack** from the apps screen (the sidebar on v14), or go to `/app/fleettrack`.
2. Check **Fleet Settings**: units (km/mi, litre/gallon), alert days, dispatch blocking rules and driver app options.
3. Add a **Fleet Vehicle**. A **Maintenance Plan** is created for it automatically.
4. Add its **Vehicle Documents** (insurance, registration and so on).
5. Add a **Fleet Driver** with their email, then click **Invite to Driver App**.
6. Create a **Fleet Trip** with stops, check the readiness banner, then click **Dispatch**.
7. The driver opens `/driver` on their phone and runs the trip. Watch it on the **Fleet Map**.

## The driver app

The driver app is at `/driver`. It is mobile-first and built with **Vue 3**, and runs in any phone browser.

| Screen | What the driver can do |
|---|---|
| **Trips** | See current and upcoming trips, licence and document warnings, and GPS status |
| **Trip** | Start with an odometer reading, navigate to each stop (Google Maps), call the contact, mark arrived, complete the trip |
| **Deliver** | Choose an outcome (delivered / partial / failed), enter the recipient, capture a **signature** on the canvas, take a **photo**. GPS is attached automatically |
| **Fuel** | Log a fill: odometer, quantity, price, full tank, receipt photo. Shows the measured efficiency instantly |
| **Expense** | Pick the type, enter the amount and attach the receipt. It goes to the dispatcher for approval |
| **Report** | Report an accident, breakdown or fine, with severity, injuries, drivability and a photo |
| **History / Me** | Completed trips, safety score, on-time %, licence, and the vehicle's documents |

The app also handles the practical details:
- **Live tracking**: while a trip is in progress, the phone sends its position every *N* seconds (set in Fleet Settings). The server ignores pings that arrive too close together.
- **Photos are downscaled on the phone** before upload, so a 12 MB camera photo becomes a few hundred KB, and stored as **private** files.
- **Every write is checked on the server**: the driver can only touch their own trips, and odometer readings must be in sequence.

## Roles and permissions

| Role | Access |
|---|---|
| **Fleet Manager** | Everything, including settings. Receives the alerts |
| **Dispatcher** | Trips, drivers, fuel logs and expense approval. Read access to maintenance and compliance |
| **Fleet Mechanic** | Maintenance plans, service records and tyres |
| **Driver** | Website user. The driver app only, and only their own trips, fuel logs, expenses, proofs and incidents, plus their vehicle and its documents |

Driver scoping uses `permission_query_conditions` and `has_permission`. A driver cannot read other drivers' data, even through `/api/resource`.

## Reports and dashboard

| Report | Shows |
|---|---|
| **Trip Summary** | Trips with stops done, distance, hours, on-time, revenue, cost and profit, plus a daily completed/late chart |
| **Fuel Efficiency** | Per-vehicle efficiency against target, variance %, cost per km and flagged fills, plus an actual vs target chart |
| **Vehicle Cost Analysis** | Fuel, maintenance, trip expenses and net incident cost per vehicle, cost per km and profit, as a stacked chart |
| **Driver Performance** | Trips, distance, on-time %, delivery success %, fuel efficiency, incidents and a period safety score |
| **Maintenance Due** | Every service that is due soon or overdue, with distance and days left. Can book the services in one click |
| **Compliance Expiry** | Expiring, expired and **missing** vehicle documents, plus driver licences, with a donut chart |

The **FleetTrack workspace** has:
- **8 number cards**: Total Vehicles, On Trip, In Maintenance, Active Drivers, Overdue Services, Expiring Documents, Open Incidents, Pending Expenses
- **5 charts**: Fleet by Status, Trips per Day, Fuel Spend, Maintenance Spend, Incidents by Type
- shortcuts and link cards

**Print formats**:
- **Trip Sheet**: manifest with stops and signature lines
- **Service Record**: workshop job card
- **Proof of Delivery**: with the signature image and photo

## Automation

| Schedule | Job |
|---|---|
| Hourly | Flag trips running past their planned end and alert fleet managers (once per trip) |
| Daily | Refresh every maintenance plan. Alert daily when overdue, weekly when due soon |
| Daily | Refresh tyre wear from the latest odometer |
| Daily | Update vehicle document and licence statuses and send expiry reminders |
| Daily | Recalculate driver safety scores and on-time rates |
| Daily | Purge GPS history older than the retention period |
| Weekly | Email the fleet manager a summary: trips, late trips, distance, fuel and maintenance spend, incidents, and what needs attention |

Each record is processed and committed separately, so one bad record never stops a run. Emails are only sent when an outgoing email account exists. In-app notifications always work.

## Business rules

- **Odometer integrity.** Every reading (trip start/end, fuel fill, service) is checked against the readings recorded before and after it in time. A typo is rejected, whether it is lower than last week's reading, higher than a later one, or an unrealistic jump.
- **The odometer never goes backwards.** Cancelling or deleting a reading recalculates it from the remaining records.
- **Preventive maintenance.** The next service is due when either the distance or the time interval is reached. A new plan is measured from the vehicle's starting odometer and acquisition date, so it is not overdue the day it is created.
- **Fuel efficiency.** Fuel used is everything filled after the previous full tank, including partial top-ups, divided into the distance since that full tank.
- **Dispatch.** A planned trip only warns about problems that might be fixed before departure. Dispatching and starting the trip enforce them. Double-booking always blocks.
- **Incidents.** A non-drivable vehicle is grounded until the incident is resolved. At-fault incidents reduce the driver's safety score by severity.

## ERPNext integration (optional)

ERPNext is not required. When it is installed, FleetTrack (on install, or on the next `bench migrate` if ERPNext comes later) adds:

| Where | Added |
|---|---|
| Fleet Settings | Company, Cost Center, Paid From (cash/bank), Maintenance / Fuel / Trip Expense accounts |
| Service Record | Supplier, Journal Entry |
| Fuel Log, Trip Expense | Journal Entry |
| Fleet Driver | Employee |

It also adds these buttons:
- **Service Record → Book Expense**: a draft Journal Entry that debits maintenance expense and credits the supplier's payable account (or cash/bank)
- **Fuel Log → Book Expense**
- **Trip Expense → Book Reimbursement**: submitting the Journal Entry marks the expense *Reimbursed*, and cancelling it reverts the expense

Journal Entries are created as **drafts**, for an accountant to review.

## API

All endpoints are in `fleet_track.api`. The driver endpoints resolve the logged-in user's driver profile and check ownership.

| Endpoint | Method | Purpose |
|---|---|---|
| `get_driver_context` | GET | Driver profile, vehicle, documents, settings and form options |
| `get_my_trips?scope=active\|upcoming\|history` | GET | Driver's trips with stop progress |
| `get_trip?trip=` | GET | Trip with stops, expenses and fuel logs |
| `start_trip` / `complete_trip` | POST | Start or finish with an odometer reading (and GPS) |
| `arrive_at_stop` / `submit_delivery` | POST | Stop arrival and proof of delivery (signature, photo, GPS) |
| `log_fuel` / `add_expense` / `report_incident` | POST | Driver logs |
| `post_location` | POST | GPS ping (rate limited) |
| `get_fleet_map_data` | GET | Desk: vehicles with last position, status and current trip |

Example:

```bash
curl -X POST https://your-site/api/method/fleet_track.api.post_location \
  -H "Authorization: token <api_key>:<api_secret>" \
  -H "Content-Type: application/json" \
  -d '{"latitude": 24.8607, "longitude": 67.0011, "speed": 42}'
```

## Running tests

```bash
bench --site your-site.local set-config allow_tests true
bench --site your-site.local run-tests --app fleet_track
```

The suite covers:
- **`tests/test_calculations.py`**: maintenance due logic, full-tank efficiency, expiry and alert schedule, tyre wear and safety score. These are pure functions, with no database needed.
- **Fleet Trip**: double booking, the full lifecycle with proof of delivery, odometer sequence, and pending stops.
- **Fuel Log**: efficiency, anomaly flags, out-of-sequence readings, and backdated fills.
- **Maintenance Plan**: auto-created plan, due → overdue, service reset and cancel rollback.
- **Tyre**: fit, rotate and remove distance tracking, and position conflicts.
- **Vehicle Document**: status, renewal, and dispatch blocking.

## Project structure

```
fleet_track/
├── fleet_track/
│   ├── hooks.py                  # permissions, scheduler, doc events, portal, boot
│   ├── install.py                # roles, starter masters, optional ERPNext fields
│   ├── api.py                    # driver app + fleet map endpoints
│   ├── tasks.py                  # scheduled jobs
│   ├── utils/
│   │   ├── calculations.py       # pure business rules (unit tested)
│   │   ├── odometer.py           # reading validation and odometer sync
│   │   ├── dispatch.py           # readiness checks
│   │   ├── fleet.py              # vehicle status, vehicle and driver stats, realtime
│   │   ├── accounting.py         # optional ERPNext Journal Entries
│   │   ├── permissions.py        # driver row-level security
│   │   └── notify.py             # in-app and email alerts
│   ├── fleet_setup/              # vehicles, drivers, settings, Fleet Map page, workspace
│   ├── fleet_operations/         # trips, stops, proof of delivery, fuel, expenses, GPS
│   ├── fleet_maintenance/        # plans, service records, tyres
│   ├── fleet_compliance/         # documents, incidents
│   ├── www/driver.html|py        # driver app shell
│   ├── public/js/driver_app/     # Vue 3 driver app (App, views, components, store, api)
│   ├── public/js/fleet_track.js  # shared desk helpers
│   ├── templates/emails/         # alert and weekly digest emails
│   └── tests/
├── pyproject.toml
└── README.md
```

## Technical highlights

- **Realtime fleet map**: the server publishes vehicle updates to the `doctype:Fleet Vehicle` Socket.IO room, and the map subscribes and moves markers without polling.
- **Vue 3 SPA with no build-tool lock-in**: the app uses `<script setup>` single-file components, a reactive store and a hash router, all compiled by Frappe's esbuild pipeline.
- **Defence in depth for portal users**: read-only DocType permissions, query conditions, `has_permission` hooks and explicit ownership checks in every API.
- **Temporal consistency**: odometer readings are validated against both earlier and later readings across three document types.
- **Works on first install** on a bare Frappe site:
  - no ERPNext dependency
  - email is optional
  - safe defaults throughout
- **Clean domain logic**: rules live in pure functions with unit tests, and the controllers stay thin.

## Roadmap

- [ ] Offline queue in the driver app (sync when back online)
- [ ] Route optimisation for multi-stop trips
- [ ] Telematics / OBD-II integration via the location API
- [ ] Driver timesheets and hours-of-service limits
- [ ] Purchase Invoice creation for workshop bills (ERPNext)

## Screenshots

_Add screenshots of the Fleet Map, the trip form and the driver app here._

## Contributing

Bug reports, ideas and pull requests are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for the development setup, code style and how to run the tests, and use the [issue forms](https://github.com/usama425/fleet_track/issues/new/choose) to report a bug or request a feature.

Security problems should be reported privately as described in [SECURITY.md](SECURITY.md).

## License

MIT. See [license.txt](license.txt).
