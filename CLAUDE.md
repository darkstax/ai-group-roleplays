# Technical Constraints

- Canonical rules live in `AGENTS.md`; keep this file synchronized with it.
- Use `code-review-graph` before broad manual code exploration.
- Backend changes must preserve async FastAPI/SQLite WAL behavior, auth hardening, refresh-token rotation, and SSRF protections.
- Encrypted user data stays encrypted; cleartext library content remains controlled by content hash and `allow_relay`.
- Frontend changes must preserve Vue/Pinia crypto persistence rules and mobile responsive modes.
- Run focused backend tests for API/security/data changes and `npm run build` for frontend changes.
- Use frontend hot deploy for frontend-only changes; rebuild Docker only for backend/container/nginx changes.
