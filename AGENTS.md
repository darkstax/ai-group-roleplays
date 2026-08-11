# Technical Constraints

## Exploration

- Use `code-review-graph` first for architecture, impact, review, callers/callees, flows, and test coverage.
- Use project docs for exact inventories: `docs/directory-structure.json`, `docs/api-routes.json`, `docs/database-tables.json`, `docs/frontend-routes.json`, and `docs/dev-commands.json`.
- Check `git status --short --branch` before edits; this repository often contains broad active changes.

## Backend

- Runtime: Python 3.12.
- Framework: FastAPI with `aiosqlite`, SQLite WAL, `httpx`, JWT, WebAuthn/Passkey, TOTP, and `cryptography`.
- Keep async database access non-blocking and scoped; avoid long-lived global connections unless the existing app lifecycle owns them.
- Protect admin routes with elevated auth checks; do not weaken refresh-token rotation, TOTP, Passkey, or SSH challenge-response paths.
- Treat API keys as request-scoped secrets; never persist or log plaintext provider keys.
- Preserve SSRF protections and outbound-provider allow/deny behavior.

## Data Model

- Encrypted user blobs, room config, and chat content remain encrypted user data.
- Character cards and worldbooks are cleartext deduplicated library content keyed by content hash.
- `allow_relay` controls whether library content may enter model context; do not bypass it in relay generation.
- Schema changes require updating `backend/app/schema.sql`, affected routers/services, tests, and `docs/database-tables.json`.

## Relay Engine

- Each character gets an independent message view: own messages as assistant, other speakers as user content with speaker attribution.
- Character-level model and temperature overrides must remain supported.
- `@角色名` targeting may override relay order; worldbook injection must stay keyword-based and permission-aware.
- Streaming responses must preserve SSE event contracts documented under `docs/notes/sse-events.json`.

## Frontend

- Stack: Vue 3, TypeScript, Vite, Element Plus, Tailwind CSS 4, Pinia.
- Keep auth and crypto store persistence rules aligned with `docs/notes/frontend-state.json`.
- Mobile layout must use responsive state (`isMobile`, `hasTouch`, `navMode`) and switch table/dialog patterns below mobile breakpoints.
- Do not move secret material from session-scoped storage into persistent local storage.

## Test And Deploy

```bash
cd backend && pytest
cd frontend && npm run build
```

- Frontend-only changes should use the frontend deploy path instead of rebuilding Docker.
- Backend, Dockerfile, nginx, or `docker-compose.yml` changes require container rebuild/redeploy review.
- Keep deployment notes private; do not print server credentials or production secrets.
