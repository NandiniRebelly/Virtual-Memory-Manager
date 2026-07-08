# Smart Virtual Memory Manager

A full-stack simulator of an OS virtual memory subsystem — page tables, a
TLB cache, and four interchangeable page-replacement algorithms — with
multi-user JWT authentication, a persistent SQLite history/audit trail,
and a live analytics dashboard.

## Features

- **Authentication**: JWT-based register/login (`PyJWT` + salted password
  hashes via `werkzeug.security`). Every simulation and history route is
  protected; each user's simulator state and history are isolated.
- **Four replacement algorithms**: FIFO, LRU, MRU, and an AI-based
  predictor (a `DecisionTreeClassifier` trained live on the observed
  access sequence to guess likely eviction victims).
- **Live memory/TLB visualization**: frames and TLB slots update in
  real time as pages are accessed.
- **Dashboard analytics**: TLB hit / memory hit / page fault counters,
  thrashing percentage, a page-fault trend line chart, a status
  distribution donut chart, and a top-accessed-pages bar chart.
- **Algorithm comparison simulator**: run one access sequence through
  all four algorithms side by side and compare fault counts, without
  touching your live session or saved history.
- **History tools**: search/filter by page, algorithm, or status;
  clear history; export to CSV or PDF.
- **Persistent storage**: SQLite (`virtual_memory.db`), created
  automatically on first run — `users` and `page_history` tables.

## Tech stack

- Backend: Flask, SQLite, PyJWT, scikit-learn, reportlab
- Frontend: vanilla HTML/CSS/JS, Chart.js

## Running locally

```bash
pip install -r requirements.txt
python app.py
```

Then open `http://localhost:5000` — you'll be redirected to `/login` to
register an account, then land on the dashboard.

## Running with Docker

```bash
docker build -t smart-vmm .
docker run -p 5000:5000 smart-vmm
```

## Environment variables

- `SECRET_KEY` — used to sign JWTs. Set this to a strong random value in
  any real deployment (the code falls back to a dev default otherwise).

## API overview

| Method | Route              | Auth | Description                              |
|--------|---------------------|------|-------------------------------------------|
| POST   | `/api/register`     | No   | Create an account                        |
| POST   | `/api/login`        | No   | Get a JWT                                |
| GET    | `/api/me`            | Yes  | Current user info                        |
| POST   | `/access`            | Yes  | Access a page under a chosen algorithm   |
| POST   | `/reset`             | Yes  | Reset the live simulator state           |
| GET    | `/history`           | Yes  | List history (optional filters)          |
| POST   | `/history/clear`     | Yes  | Delete this user's history                |
| GET    | `/analytics`         | Yes  | Dashboard metrics                        |
| POST   | `/compare`           | Yes  | Compare all 4 algorithms on a sequence   |
| GET    | `/export/csv`        | Yes  | Download history as CSV                  |
| GET    | `/export/pdf`        | Yes  | Download history as PDF                  |

Protected routes accept the token either as `Authorization: Bearer <token>`
or, for plain-link downloads, as a `?token=` query parameter.

## Notes / possible extensions

- Live simulator state (frames/TLB) lives in memory per user and resets
  on server restart; only the access *history* is persisted to disk.
- Natural next steps: configurable frame/TLB sizes per user, WebSocket
  push updates instead of polling, role-based admin view across users.
