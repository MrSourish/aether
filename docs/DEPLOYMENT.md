# AETHER — Deployment Guide

## 1. Deployment Targets

AETHER supports:
- **Local Development** uses [Docker Compose](../README.md#install-with-docker-compose) or native `uvicorn` and `vite`.
- **Production (Easypanel / Docker)**: Independent `frontend` and `backend` services connected to a managed or containerized PostgreSQL (`pgvector/pgvector:pg16`) instance.

## 2. Persistent Volumes

The Compose install uses three persistent volumes.

1. `aether_pgdata` -> `/var/lib/postgresql/data` (PostgreSQL data)
2. `aether_storage` -> `/data/uploads` (Uploaded documents and export bundles)
3. `aether_voice_models` -> `/data/voice-models` (Downloaded local speech models)

## 3. Independent Service Configuration

- **Backend**: Built from `backend/Dockerfile`, exposes port `8000`, healthcheck at `GET /api/v1/health`.
- **Frontend**: Built from `frontend/Dockerfile` (multi-stage Node build -> Nginx), exposes port `80`, receives `VITE_API_BASE_URL` at build time.

Both services send `X-Robots-Tag: noindex, nofollow`. The frontend also includes a `robots` meta tag. Keep the frontend crawlable so search engines can read the directive and remove any previously indexed URLs. Restrict access at the network or proxy layer if Aether must be private. [Google Search indexing guidance](https://developers.google.com/search/docs/crawling-indexing/block-indexing)

## First administrator

Set `AETHER_ADMIN_USERNAME` and `AETHER_ADMIN_PASSWORD` in the backend environment before deploying a fresh database. In Easypanel, use **aether-api → Environment**. Choose an unused username of 3 to 48 letters, numbers, periods, underscores, or hyphens that starts with a letter or number. Use a unique password of at least 15 characters and at most 72 UTF-8 bytes. In production, set a unique random `AETHER_SECRET_KEY` of at least 32 bytes and `AETHER_DEBUG=false`.

The backend image runs `alembic upgrade head` before starting the API. Leave Easypanel's command override empty to use that startup sequence. When running the backend outside a container, apply the migration before starting Uvicorn. Startup creates the admin only when the database has no active administrator and stores the password as a hash. Once you verify sign-in, remove the two bootstrap values from the environment and redeploy. Changing them later does not reset an existing admin password.

Sign in with your username and password. Open **Control → Settings and passkeys → User accounts** to create or disable regular accounts. Public signup has been removed. Accounts with the former `owner` role become regular users and keep their data.

When upgrading from email sign-in, migration assigns each existing account a username using the part of its email before `@` when available. Colliding or unusable values get a unique `legacy-` username. Existing passwords and passkeys stay valid. Retrieve assigned usernames from **User accounts** as an admin, or run `SELECT username, email, role FROM users;` privately in the PostgreSQL console if you need to look up an existing admin. Remove `AETHER_ADMIN_EMAIL` before deploying. If an admin already exists, remove both old bootstrap variables and use the assigned username. If the database has no admin, set the new bootstrap pair with an unused username.
