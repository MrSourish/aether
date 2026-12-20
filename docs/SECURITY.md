# AETHER — Security Architecture

## 1. Core Security Principles

1. **Zero Frontend Secrets**: AI provider keys (`GEMINI_API_KEY`), database credentials, and `AETHER_SECRET_KEY` live strictly in backend environment variables.
2. **Authentication & RBAC**: JWT-based authentication with short-lived access tokens and role-based access control (`owner`, `admin`, `reader`).
3. **Input Validation**: Strict Pydantic v2 schemas at all API boundaries; reject unknown fields where appropriate.
4. **Rate Limiting**: Request rate limiting per IP/user (`AETHER_RATE_LIMIT_PER_MINUTE`) to protect AI endpoints and prevent brute-force attacks.
5. **Audit Logging**: All authentication events, exports, and sensitive mutations are recorded in `audit_logs`.
6. **Secure File Handling**: Uploaded files are validated by MIME type and size, hashed (SHA-256), stored outside the web root in persistent volumes, and never executed.
7. **Database Backups**: Automated `pg_dump` scripts (`scripts/backup_db.sh`) with off-container persistent storage.
