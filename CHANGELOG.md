# Changelog

## 1.14.0 — work-in-progress checkpoint

Partial code published for continued development. Known issues: STATUS.md.

## 1.13.0 — work-in-progress checkpoint

Partial code published for continued development. Known issues: STATUS.md.

## 1.12.0 — work-in-progress checkpoint

Partial code published for continued development. Known issues: STATUS.md.

## 1.11.0 — work-in-progress checkpoint

Partial code published for continued development. Known issues: STATUS.md.

## 1.10.0 — work-in-progress checkpoint

Partial code published for continued development. Known issues: STATUS.md.

## 1.9.0 — work-in-progress checkpoint

Partial code published for continued development. Known issues: STATUS.md.

## 1.5.0 — work-in-progress checkpoint

Partial code published for continued development. Known issues: STATUS.md.

## 1.4.0 — work-in-progress checkpoint

Partial code published for continued development. Known issues: STATUS.md.

## 1.3.0 — work-in-progress checkpoint

Partial code published for continued development. Known issues: STATUS.md.

## 1.3.1 — 2026-11-10

### Fixed
- Wiki generation title now combines multiple document titles instead of using only the first document's title
- Improved slug collision handling in wiki generation
- Wiki summary now combines summaries from all source documents

### Added
- Multi-document wiki generation tests (TestWikiServiceMultiDoc)
- Test coverage for combined title, slug collision, and combined summary behavior
## 1.3.0 — 2026-11-07

### Added
- Wiki generation feature with map/reduce pipeline
- WikiPage and WikiSection SQLAlchemy models with pgvector-ready schema
- MapCache model for content-addressable caching of map phase results
- WikiService with map phase (slug extraction, summarization, classification) and reduce phase (section merging)
- Content-addressable caching using SHA256 content hashes for map phase reprocessing avoidance
- REST API endpoints: POST /api/v1/wiki/generate, GET /api/v1/wiki, GET /api/v1/wiki/search, GET /api/v1/wiki/{id}, GET /api/v1/wiki/slug/{slug}, DELETE /api/v1/wiki/{id}
- Unit tests for wiki service (normalization, hashing, slug extraction, classification, cache behavior)
- API tests for wiki endpoints (validation, listing, search)

### Changed
- Updated PLAN.md and feature-plan.json to mark wiki-generation as complete
- Extended backend models with wiki-related tables

### Infrastructure
- Database schema migration for wiki_pages, wiki_sections, map_cache tables

## 1.2.0 — work-in-progress checkpoint
## 1.1.0 — work-in-progress checkpoint

Partial code published for continued development. Known issues: STATUS.md.

## 1.0.0 — work-in-progress checkpoint

Partial code published for continued development. Known issues: STATUS.md.

# Beacon Lens - Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2026-10-23

### Added
- FastAPI backend skeleton with `/health` and `/api/v1/health` endpoints
- React + TypeScript + Vite frontend with health status display
- Docker Compose configuration with PostgreSQL (pgvector), Keycloak, backend, frontend
- Backend tests (pytest + httpx) for health endpoints
- Frontend tests (vitest + React Testing Library) for App component
- Multi-stage Dockerfiles for backend and frontend with non-root users
- Environment template (.env.example)
- Comprehensive README with architecture diagram, install steps, API reference
- MIT License with author metadata
- pyproject.toml with author metadata
- package.json with author email
- Architecture: Clean separation of backend (FastAPI) and frontend (React)

### Infrastructure
- PostgreSQL 16 with pgvector extension for vector search
- Keycloak 26 for OIDC authentication
- Nginx reverse proxy for frontend with API proxy to backend
- Health checks on all services
- Non-root containers with minimal attack surface

### Planned (Next Iterations)
- RAG core: document upload, chunking, embedding, vector search
- Wiki generation: extract, summarize, classify, reduce pipeline
- Reasoning agent with tool use
- OIDC authentication with Keycloak integration
- Content-addressable caching for incremental reprocessing (Issue #1679)
## 1.11.1 — work-in-progress checkpoint

### Added
- OIDC authentication with Keycloak: `/auth/me` endpoint returning current user from cookie
- `get_current_user` dependency for protecting API routes
- `/auth/login`, `/auth/callback`, `/auth/logout` routes (pre-existing, now fully registered)
- HttpOnly cookies with CSRF protection (samesite=lax) for access_token, refresh_token, user_id

### Changed
- `backend/app/api/v1/__init__.py`: added `auth` to imports and `__all__`
## 1.13.1 — 2026-12-31

### Fixed
- `/auth/me` endpoint now correctly returns `authenticated: False` when Keycloak access_token verification fails, instead of silently returning `authenticated: True` with empty roles

### Changed
- `backend/app/api/v1/auth.py`: Token verification failure in `get_me` handler now properly reflects authentication status
