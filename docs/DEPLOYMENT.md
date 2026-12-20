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

## First administrator

Set `AETHER_ADMIN_EMAIL` and `AETHER_ADMIN_PASSWORD` in the backend environment before deploying a fresh database. In Easypanel, use **aether-api → Environment**. Use an email that has never been registered on that database and a unique password of at least 15 characters and at most 72 UTF-8 bytes. In production, set a unique random `AETHER_SECRET_KEY` of at least 32 bytes and `AETHER_DEBUG=false`.

Run `alembic upgrade head` before starting the backend. Startup creates the admin only when the database has no active administrator and stores the password as a hash. Once you verify sign-in, remove the two bootstrap values from the environment and redeploy. Changing them later does not reset an existing admin password.

Sign in and open **Control → Settings and passkeys → User accounts** to create or disable regular accounts. Public signup has been removed. On upgrade, accounts with the former `owner` role become regular users and keep their data. Review the account list and disable any accounts you do not recognize. An existing account is never promoted based on its email matching the bootstrap settings.
