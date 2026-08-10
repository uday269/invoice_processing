# Deployment Guide

*Wasatch Outdoor Supply Co. — invoice processing workflow*

How to run the system beyond a single laptop: the settings that change for a shared or production environment, the database and server choices, how invoices get in, and how to keep it secure. The Installation Guide covers running it locally; this guide covers everything that is different when other people rely on it.

## Overview

The application runs locally out of the box on SQLite and a development configuration. Deploying it means three things: moving the data to a proper database, hardening the configuration, and running the server in a way suited to more than one user. None of these require code changes — they are all configuration.

## Before you deploy

A few defaults are fine for local use but must change before anyone else touches the system:

| Setting | Local default | Why it must change |
|---|---|---|
| Session secret | A shared development value | It signs the login cookie. A known value lets anyone forge a session. |
| Database | A single SQLite file | SQLite allows one writer at a time — fine for one person, a bottleneck for many. |
| Account passwords | A shared development password | Every seeded account uses the same documented password. |
| Server reload | On (`--reload`) | The reloader is a development convenience and should be off in production. |

## Environment configuration

All settings come from the `.env` file. For a deployment, set these:

| Variable | Value |
|---|---|
| `SESSION_SECRET` | A long random value, kept secret. Generate one with `python -c "import secrets; print(secrets.token_hex(32))"`. |
| `DATABASE_URL` | A PostgreSQL URL for a shared deployment, for example `postgresql+psycopg://user:password@host/invoices`. |
| `LLM_PROVIDER` | `gemini` for live extraction, or leave as `stub` to run without a key. |
| `GEMINI_API_KEY` | Your key, if using Gemini. Supply it through the environment; never commit it. |

The `.env` file is never committed. On a server, set these as real environment variables or through your platform's secrets mechanism.

## The database

For local use the default SQLite file needs nothing. For a shared deployment, point `DATABASE_URL` at PostgreSQL — the code uses SQLAlchemy, so no change is needed beyond the setting. Create the database, then initialise and seed it once:

```
python -m scripts.init_db
python -m scripts.seed
```

The audit tables are append-only, enforced by database triggers, so an ordinary database backup captures a complete, tamper-evident history.

## Running the application

For anything beyond local use, run the server without the reloader and bound to all interfaces:

```
uvicorn app.web.main:app --host 0.0.0.0 --port 8000
```

For real load, run it under a process manager (such as systemd) with several workers, using Gunicorn to supervise Uvicorn workers:

```
gunicorn app.web.main:app -k uvicorn.workers.UvicornWorker -w 4 -b 0.0.0.0:8000
```

Place a reverse proxy (such as nginx) in front to terminate TLS, so all traffic is over HTTPS. The application itself is stateless between requests — session state lives in the signed cookie — so it scales by adding workers, provided they share one database.

## Getting invoices in

The primary way invoices enter the system is the **browser upload** built into the application: a user uploads a PDF and it is read, checked, and filed immediately. This needs no extra setup and is the recommended method for a real deployment — a person handles each invoice as it arrives.

For higher volumes, intake can be automated so that files are processed without anyone pressing a button. Two options, both free:

- **Scheduled job.** A timer runs the batch commands over a watched folder at a fixed interval. On Linux, a cron entry every five minutes:

```
*/5 * * * * cd /path/to/app && .venv/bin/python -m scripts.process_inbox && .venv/bin/python -m scripts.evaluate
```

  Files dropped into `data/inbox` are picked up on the next run.

- **File watcher.** A small long-running process reacts the instant a file appears, rather than waiting for the next scheduled run. This gives near-immediate processing at the cost of one more service to keep running.

A third option, **email intake** — vendors emailing invoices to an address that feeds the system automatically — is a natural future enhancement. It requires the application to be hosted on a public server and an inbound-email service, so it is out of scope for a local or single-server deployment but worth noting as the direction a high-volume operation would take.

## Security

- **Change the session secret** to a long random value, and keep it out of version control.
- **Serve over HTTPS** via a reverse proxy; never send login credentials over plain HTTP.
- **Change or deactivate the seeded accounts** before real use — every one ships with the same documented development password. Set real passwords, or deactivate the accounts you do not need, from the CFO's Users page.
- **Handle the API key through the environment**, never in the codebase or a committed file. If a key is ever exposed, revoke it and issue a new one.
- **Restrict database access** to the application; the append-only audit guarantee depends on nobody editing the tables directly.

## Backups and retention

Back up the database on a schedule. With SQLite that is a copy of the file; with PostgreSQL, a regular dump. Because the status history and rule-evaluation tables are append-only, a backup is a faithful record of every decision — which matters for the seven-year retention requirement the system is built around. Keep backups for at least as long as that requirement demands.

## Verifying the deployment

After deploying, confirm three things: the sign-in page loads over HTTPS, a test account can sign in and reach the dashboard, and an uploaded invoice is read and filed. Running the test suite on the server (`pytest -q`) is a fast way to confirm the code and its dependencies are sound before opening it to users.
