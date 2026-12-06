# Qeazy

Qeazy is a queue app for a university registrar's office. Students take a ticket online, watch their place in line, and walk in when they're called. Registrar staff get a dashboard to call, serve and track students, plus simple reports.

Built with Flask, PostgreSQL and SQLAlchemy for CCC181.

## What it does

**For students**
- Join the queue by picking a type of concern and entering a name, student ID and an optional email.
- Get a numbered ticket with a live position and estimated wait.
- Look up an existing ticket with the ticket number and student ID.
- Leave the queue at any time.

**For staff**
- See everyone waiting, with per-concern counts and a filter by concern.
- Call the next student, then mark them served or a no-show.
- Manage concerns: add, rename, set average minutes, turn off, or delete.
- View daily summaries, today's totals per concern, and the no-show rate.

## Tech stack

Flask, Flask-SQLAlchemy, Flask-Migrate, PostgreSQL (via Docker), Jinja2 templates, python-dotenv.

## Getting started

**Docker Desktop is required.** It runs the PostgreSQL database in a container, so install it and make sure it is open and running before you begin. You also need Python 3.

### 1. Configure the environment

Create a `.env` file in the project folder with your database connection string:

```
DATABASE_URL=postgresql://qeazy:<password>@localhost:<port>/qeazy
```

Use the same credentials and port that are set in `docker-compose.yml`.
Optional: add `SQLALCHEMY_ECHO=1` to print every SQL statement while debugging.

### 2. Start the database

```bash
docker compose up -d
docker compose ps        # the db service should show as running
```

### 3. Install dependencies

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # macOS/Linux
pip install -r requirements.txt
```

### 4. Create the tables and starting data

```bash
flask --app app db upgrade
flask --app app seed
```

`seed` adds four concerns: Late enrollment, Change of subjects, Crediting and Record correction. It is safe to run more than once.

### 5. Run the app

```bash
flask --app app run --debug
```

Open http://127.0.0.1:5000 on your browser.

### Useful database commands

```bash
# open a psql shell for manual queries
docker compose exec db psql -U qeazy -d qeazy

# stop the database, keep the data
docker compose down

# stop the database and wipe all data (fresh start)
docker compose down -v
```

Postman is optional, for testing the API endpoints.

## Ticket lifecycle

```
waiting ──► called ──► served
   │           └─────► no-show
   └─────► left   (student leaves the queue)
```

Staff can only call a `waiting` ticket, and can only mark a ticket served or no-show once it is `called`. Position and wait are computed from the number of waiting tickets ahead in the same concern.

## Routes

### Students

| Method | URL | Purpose |
|---|---|---|
| GET | `/` | Home page |
| GET | `/join` | Join-queue form |
| POST | `/join` | Validate the form and create a ticket |
| GET | `/find` | Ticket lookup form |
| POST | `/find` | Find a ticket by number and student ID |
| GET | `/queue/<ticket_id>` | Ticket page with status, position and estimated wait |
| GET | `/queue/<ticket_id>/status.json` | Live status for the ticket page (JSON) |
| POST | `/queue/<ticket_id>/leave` | Leave the queue |

### Staff

| Method | URL | Purpose |
|---|---|---|
| GET | `/staff` | Dashboard of waiting tickets; filter with `?service_id=<id>` |
| POST | `/staff/call-next` | Call the next waiting ticket for a concern |
| POST | `/staff/tickets/<ticket_id>/<action>` | `call`, `serve` or `no-show` |
| POST | `/staff/tickets/<ticket_id>/delete` | Delete a ticket |
| GET | `/staff/reports` | Daily summaries and no-show rate |
| GET | `/staff/services` | List concerns |
| POST | `/staff/services` | Add a concern |
| POST | `/staff/services/<service_id>` | Edit a concern |
| POST | `/staff/services/<service_id>/delete` | Delete a concern (only if it has no tickets) |

The REST API is registered from `api.py` as a blueprint. See [docs/api.md](docs/api.md) for its endpoints.

## Project structure

```
Qeazy/
├── app.py               # app setup, routes, seed command
├── docs/               
├── models.py            # User, Service and Ticket models
├── queries.py           # queue position, wait estimate, reports, call-next
├── api.py               # REST API blueprint
├── migrations/          # Flask-Migrate database migrations
├── docker-compose.yml   # PostgreSQL service
├── requirements.txt
├── .env                 # local config (not committed)    
├── templates/           # base, index, join, find, ticket, staff, reports, services
└── static/              # css and js
```

## Known limitations

- The staff pages have no login yet. Do not expose them publicly. Staff login is planned for Week 11.
- `app.secret_key` is a development placeholder. Load a real secret from the environment before deploying.
- The Flask debug server is for local development only.
- Wait time is an estimate based on each concern's average minutes, not a measured value as of yet.
