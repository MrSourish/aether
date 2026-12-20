# AETHER — System Architecture

## 1. Architectural Style: Modular Monolith

AETHER is designed as a **modular monolith** with strict internal module boundaries. This avoids premature distributed-systems complexity (network hops, distributed transactions, service discovery) while keeping every domain cleanly isolated so it can evolve independently.

```mermaid
flowchart TB
    User["Owner / Client Browser"] --> Frontend["Frontend (React + TS + Vite + Tailwind + R3F)"]
    Frontend -->|HTTPS / REST JSON| Gateway["FastAPI API Gateway (/api/v1)"]

    subgraph Backend["AETHER Modular Monolith (FastAPI)"]
        Gateway --> Auth["auth (JWT, RBAC, Audit)"]
        Gateway --> Identity["identity (Profile, Values, Style)"]
        Gateway --> Memory["memory (Events, Conversations, RAG)"]
        Gateway --> Knowledge["knowledge (Skills, Goals, Relationships)"]
        Gateway --> Ingestion["ingestion (Docs, Media, Parsers)"]
        Gateway --> Export["export (Portable Intelligence Bundles)"]

        Identity & Memory & Knowledge & Ingestion --> AIGateway["ai_gateway (Provider-Independent Interface)"]
    end

    AIGateway --> Gemini["Gemini Provider"]
    AIGateway --> Ollama["Ollama Provider (Future)"]

    Backend --> Postgres[("PostgreSQL + pgvector + JSONB")]
    Backend --> Storage[("Persistent File Storage")]
```

## 2. Core Principles

1. **PostgreSQL as Authoritative Source of Truth**: All structured profiles, memories, embeddings, relationships, and audit logs live in PostgreSQL. Browser `localStorage`, container filesystems, and AI provider conversation histories are never authoritative.
2. **Provider-Independent AI Gateway**: All AI calls pass through an abstract `AIProvider` interface (`ai_gateway`). Swapping Gemini for Ollama or another future model requires zero changes to domain modules.
3. **Independent Deployability**: `frontend/` and `backend/` have separate `Dockerfile`s, separate build pipelines, and communicate strictly over versioned REST APIs (`/api/v1`).
4. **Background Task Readiness**: Long-running tasks (document parsing, embedding generation, export packaging) are designed to run asynchronously via FastAPI `BackgroundTasks` initially, with a clean seam to adopt a worker queue (e.g. ARQ/Celery/Dramatiq) later without redesigning domain logic.

## 3. Key Architectural Decisions (ADRs)

- **ADR-001: Modular Monolith over Microservices** — Reduces operational overhead for a single-owner/small-team platform while preserving module boundaries.
- **ADR-002: PostgreSQL + pgvector + JSONB** — Unifies relational integrity, semi-structured personal attributes (`JSONB`), and semantic vector search (`pgvector`) in one ACID-compliant database.
- **ADR-003: Provider-Independent AI Gateway** — Prevents vendor lock-in and enables future model portability.
- **ADR-004: Portable Export Format** — Personal intelligence is structured for machine-readable export (JSON/Markdown/Vector bundles) so future AI systems can ingest it.

## 4. Architectural Risks & Mitigations

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| AI provider API changes or deprecation | High | Isolate all provider SDKs behind `app/ai_gateway/base.py`. |
| Embedding dimension mismatch across models | Medium | Store `embedding_model` and `embedding_dim` metadata alongside vectors; support re-indexing. |
| Schema evolution breaking existing personal data | High | Strict Alembic migrations; additive-first schema changes; automated pre-migration backups. |
| Sensitive personal data exposure | Critical | Backend-only AI keys, RBAC, audit logging, encrypted-at-rest volumes, rate limiting. |
