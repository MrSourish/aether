# AETHER — Development Roadmap

## Part 0: Project Foundation & System Architecture (Current)
- Monorepo structure, documentation, Dockerfiles, `.env.example`
- FastAPI modular monolith skeleton, healthcheck, config, AI gateway interface
- React + TypeScript + Vite + Tailwind + Framer Motion + R3F skeleton

## Part 1: Database, Migrations & Auth Foundation
- SQLAlchemy async engine + Alembic initial migration (`users`, `audit_logs`)
- JWT authentication, RBAC, rate limiting, audit logging middleware

## Part 2: AI Gateway & Gemini Integration
- Concrete `GeminiProvider` implementation
- Prompt management, structured outputs, token/cost tracking

## Part 3: Personal Intelligence Core (Identity, Memory, Knowledge)
- `identity`, `memory`, `knowledge` modules
- `pgvector` semantic search and RAG pipeline

## Part 4: Ingestion & Visualization
- Document upload, parsing, chunking, embedding
- Interactive 3D knowledge graph visualization (React Three Fiber)

## Part 5: Portable Intelligence Export & Multi-Provider Support
- Standardized export bundles (JSON/Markdown/Vectors)
- Ollama local provider integration
