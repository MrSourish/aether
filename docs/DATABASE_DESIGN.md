# AETHER — Database Design

## 1. Engine & Extensions

- **Engine**: PostgreSQL 16+
- **Extensions**:
  - `pgvector` — Semantic similarity search over memories, documents, and knowledge chunks.
  - `pgcrypto` / `uuid-ossp` — UUID primary keys.
  - `JSONB` — Flexible, indexed storage for evolving personal attributes without constant DDL churn.

## 2. Core Domain Tables (Planned Schema)

All tables use `UUID` primary keys, `created_at` / `updated_at` timestamps (UTC), and soft-delete (`deleted_at`) where appropriate.

1. **`users`**: Owner and administrative accounts, password hashes, roles, status.
2. **`audit_logs`**: Immutable security and data-access trail (`actor_id`, `action`, `resource_type`, `resource_id`, `ip_address`, `metadata JSONB`, `created_at`).
3. **`identity_profiles`**: Structured core identity, communication style, values, and preferences (`attributes JSONB`).
4. **`knowledge_nodes`**: Skills, goals, beliefs, relationships, and life experiences (`node_type`, `title`, `content`, `metadata JSONB`, `embedding vector`).
5. **`knowledge_edges`**: Typed relationships between `knowledge_nodes` (`source_id`, `target_id`, `relation_type`, `weight`).
6. **`memories`**: Historical conversations, reflections, and episodic events (`source`, `occurred_at`, `content`, `summary`, `embedding vector`, `metadata JSONB`).
7. **`documents`**: Uploaded files metadata (`filename`, `mime_type`, `storage_path`, `sha256`, `status`, `metadata JSONB`).
8. **`export_jobs`**: Tracking for portable intelligence exports (`format`, `status`, `artifact_path`, `created_at`).

## 3. Migration Strategy

- Managed exclusively via **Alembic** (`backend/alembic/`).
- Every schema change is version-controlled.
- Production upgrades run `alembic upgrade head` only after an automated `pg_dump` backup.
