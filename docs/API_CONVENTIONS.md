# AETHER — API Conventions

## 1. Base URL & Versioning

- All endpoints are prefixed with `/api/v1`.
- Breaking changes require a new version prefix (`/api/v2`).

## 2. Standard Response Envelope

### Success
```json
{
  "status": "ok",
  "data": { ... },
  "meta": {
    "request_id": "uuid"
  }
}
```

### Error (RFC 7807-inspired)
```json
{
  "status": "error",
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Human-readable explanation",
    "details": []
  },
  "meta": {
    "request_id": "uuid"
  }
}
```

## 3. Naming & HTTP Methods

- Plural nouns for resources: `/api/v1/memories`, `/api/v1/knowledge-nodes`.
- `GET` (list/retrieve), `POST` (create/action), `PATCH` (partial update), `DELETE` (soft or hard delete).
- Pagination: `?limit=20&offset=0` (or cursor-based for large memory streams).
- OpenAPI / Swagger UI available at `/docs` in development and disabled or auth-protected in production.
