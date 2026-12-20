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
