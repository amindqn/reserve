# Reserve

Manage one shared appointment calendar, services, opening hours and customer history. Administrators can edit services, archive them and close dates.

## Set up, seed and run Reserve

Use Salam 0.7.6, SQLite 3.38+ with JSON functions, make, and Python 3.10+ for black-box tests. Verified on macOS arm64.

### First run

Open a terminal in the folder containing `reserve/`. If you are already in the repository root next to `Makefile`, skip the `cd` line. Check that `salam --version` reports `0.7.6` before continuing.

```sh
cd reserve
make setup
make seed
make run
```

1. **Set up** with `make setup`. It builds `build/server`, creates `reserve.db` if needed and applies pending SQLite migrations. No separate database server is required.
2. **Seed** with `make seed` for a local demo. Skip this step to start without sample data. Seeding only runs when the database has no users. It does not reset existing accounts or passwords.
3. **Run** with `make run` (also available as `make dev`). Leave the terminal open. One process serves both the web interface and the API.

Open [Reserve](http://127.0.0.1:8101/). To check the server, visit [the health endpoint](http://127.0.0.1:8101/api/v1/health) and look for `"ok":true`.

### Demo sign-in

| Account | Email | Password |
| --- | --- | --- |
| Administrator | `admin@example.test` | `Demo-pass-42` |
| Customer | `demo@example.test` | `Demo-pass-42` |

The demo includes three services, 14 days of opening hours and one confirmed appointment. Sign in as the customer to request a new appointment, then as the administrator to confirm it.

### Stop and restart

Press **Ctrl+C** in the server terminal. To restart with your saved data, run `make run` from the repository root. You can run all three projects together in separate terminals.

To build without starting the server, run `make build`. Run `./build/server` from the repository root so the SQL and CSS files resolve.

### Optional separate demo database

If your database already contains users, choose a fresh filename for a separate demo. Run these commands from the repository root. The alternate port lets both instances run at once.

```sh
DATABASE=reserve-demo.db make setup
DATABASE=reserve-demo.db make seed
DATABASE=reserve-demo.db PORT=8201 make run
```

Open [the separate demo](http://127.0.0.1:8201/). The overrides apply only to those commands. See [.env.example](.env.example) for defaults. Set variables in the shell because the app does not load dotenv files. The server binds to loopback. `SECURE_COOKIE=1` requires HTTPS. Never seed a shared deployment.

## Source layout

- [main.salam](main.salam) starts the service. Salam resolves each module through native `include` paths.
- [HTTP](apps/backend/http) handles requests, guards, responses and routing. [Infrastructure](apps/backend/infrastructure) opens SQLite and applies migrations.
- [Backend features](apps/backend/features) group authentication and business logic. Scheduling covers services, opening hours and slots. Appointments own booking, history and status changes.
- [Pages](apps/frontend/pages) compose [feature views](apps/frontend/features) using [controls and layout](apps/frontend/components). [Styles](apps/frontend/styles) contain the theme and CSS by responsibility.
- [Shared helpers](packages/shared) release decoded JSON items. [Database](database) holds migrations, seeds and SQL assets.
- [Unit tests](tests/unit) import production modules directly. [Integration tests](tests/integration) use temporary databases. [Browser checks](tests/browser.cjs) exercise the UI.

## Architecture

Salam renders HTML on the server and handles same-origin forms and JSON in one executable. The frontend calls the same feature functions and POST routes as API clients. SQLite WAL, per-request connections, bound parameters and ordered user_version migrations keep state local. Sessions store SHA-256 token digests and expire after one day. Passwords use bcrypt cost 10.

## API

Prefix paths with `/api/v1/`. GET health is public. POST auth/register or auth/login with JSON email and password (10–72 bytes). Keep the reserve_sid cookie for GET auth/me and POST auth/logout (send {}). Responses contain data/meta or error.code, message and details. Page numbers start at zero. Browser forms require a matching local Origin. JSON requests are capped at 64 KiB.

GET services, availability, slots?day=YYYY-MM-DD&service=1 and appointments?q=&status=&page=0. POST appointments with service and start from slots. POST appointments/status with id and status (confirmed, cancelled or completed). Admins POST services with name, minutes, cents and optional id, services/archive with id, availability with day, start and end (HH:MM), or availability/close with day.

## Checks and boundaries

Run `make format`, `make lint` (check types and formatting), and `make test` (native Salam unit checks, isolated databases, live HTTP and shutdown). Optional UI test with Playwright for Node and Google Chrome installed: run `node tests/browser.cjs` against a running disposable seeded instance. Set URL for another port. This test changes demo data.

Customer requests start as pending and reserve the time immediately. An administrator can filter by pending and select Confirm or Cancel. Customers can cancel their own pending or confirmed reservations. Administrator bookings start confirmed. Existing appointments keep their status on upgrade.

All times are UTC. One opening window per date, 15-minute increments, one shared resource. Changes to opening hours leave confirmed bookings intact. The same SQL view computes available slots and supplies the atomic INSERT, backed by a validation trigger. Only seeded administrators can manage the calendar. Completion requires the appointment to have ended. Local assessment build. No TLS termination, distributed rate limiting, or hosted deployment configuration. The request size check occurs after the Salam HTTP parser. Use a request-limiting reverse proxy and configure trusted origins before public deployment.
