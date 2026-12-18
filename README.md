# Reserve

Manage one shared appointment calendar, services, opening hours and customer history. Administrators can edit services, archive them and close dates.

## Local use

Use Salam 0.7.6, SQLite 3.38+ with JSON functions, POSIX make and awk, and Python 3.10+ for black-box tests. Verified on macOS arm64.

```sh
make setup       # compile and migrate
make seed        # optional, empty development database only
make run         # or make dev · http://127.0.0.1:8101
```

Run from this directory. `make build` produces `build/server`. Run `./build/server` here so SQL and CSS files resolve. Stop with Ctrl+C. Export variables in the shell, e.g. `PORT=8201 DATABASE=local.db make dev`. See .env.example for defaults. No automatic dotenv loading. SECURE_COOKIE=1 requires HTTPS. The default local server binds only to loopback.

On a fresh demo database sign in as **admin@example.test** or **demo@example.test** with **Demo-pass-42**. Never seed a shared deployment. If users already exist, use a separate DATABASE for the demo.

## Architecture

Salam renders HTML on the server and handles same-origin forms and JSON in one executable. The frontend calls the same feature functions and POST routes as API clients. Make assembles source fragments into one compilation unit because multi-input compilation treats files separately. SQLite WAL, per-request connections, bound parameters and ordered user_version migrations keep state local. Sessions store SHA-256 token digests and expire after one day. Passwords use bcrypt cost 10.

## API

Prefix paths with `/api/v1/`. GET health is public. POST auth/register or auth/login with JSON email and password (10–72 bytes). Keep the reserve_sid cookie for GET auth/me and POST auth/logout (send {}). Responses contain data/meta or error.code, message and details. Page numbers start at zero. Browser forms require a matching local Origin. JSON requests are capped at 64 KiB.

GET services, availability, slots?day=YYYY-MM-DD&service=1 and appointments?q=&status=&page=0. POST appointments with service and start from slots. POST appointments/status with id and status (confirmed, cancelled or completed). Admins POST services with name, minutes, cents and optional id, services/archive with id, availability with day, start and end (HH:MM), or availability/close with day.

## Checks and boundaries

Run `make format`, `make lint` (compile and check formatting), and `make test` (native Salam unit checks, isolated databases, live HTTP and shutdown). Optional UI test with Playwright for Node and Google Chrome installed: run `node tests/browser.cjs` against a running disposable seeded instance. Set URL for another port. This test changes demo data.

Customer requests start as pending and reserve the time immediately. An administrator can filter by pending and select Confirm or Cancel. Customers can cancel their own pending or confirmed reservations. Administrator bookings start confirmed. Existing appointments keep their status on upgrade.

All times are UTC. One opening window per date, 15-minute increments, one shared resource. Changes to opening hours leave confirmed bookings intact. The same SQL view computes available slots and supplies the atomic INSERT, backed by a validation trigger. Only seeded administrators can manage the calendar. Completion requires the appointment to have ended. Local assessment build. No TLS termination, distributed rate limiting, or hosted deployment configuration. The request size check occurs after the Salam HTTP parser. Use a request-limiting reverse proxy and configure trusted origins before public deployment.
