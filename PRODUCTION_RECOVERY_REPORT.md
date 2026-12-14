# AgriDirect — Production Recovery & Audit Report (Phase 3 Final)

**Branch:** `fix/production-server-recovery`  
**Repository:** `https://github.com/killerdaku22/Team-Jack_Sparrow`  
**Production Backend:** `https://agridirect-backend-ogxs.onrender.com`  
**Monitoring Service:** UptimeRobot  
**Hosting:** Render (FastAPI / Uvicorn behind Cloudflare)  
**Audit Date:** 2026-12-15 (IST)

---

## 1. Executive Summary

- **Original Incident (`HEAD /` → `405 Method Not Allowed`):** Confirmed as a **false monitoring alert** caused by FastAPI `@app.get("/")` rejecting `HEAD` and the absence of dedicated `/health` or `/ready` routes. Production was **online** and serving live requests throughout diagnostics.
- **Isolated Branch Verification:** Checked out detached commit `46f2358` into a clean temporary Git worktree (zero uncommitted changes) and ran the entire backend suite: **`97 passed, 0 failed, 0 skipped` (`195 warnings`, `26.97s`)**.
- **Remote Sync:** `origin/main` is at `94905f4` (`Merge pull request #6 from killerdaku22/docs/readme-data-trust`), which only merges `4744b45` (docs only — **zero conflicts** with the 3 recovery commits).
- **Final Recovery Status:** **READY FOR MANUAL DEPLOYMENT** (once PR is merged, Render environment variables are updated, and post-deploy checks confirm live recovery — Render dashboard access is unavailable from this environment).

---

## 2. Live Production Diagnostics (Pre-Deploy)

| Endpoint | Method | Status | Time | Key Observation |
|---|---|---:|---:|---|
| `/` | `GET` | `200 OK` | `0.78s` | `x-render-origin-server: uvicorn`; body reports `"environment": "development"` |
| `/` | `HEAD` | `405 Method Not Allowed` | `1.23s` | `allow: GET`, empty body (**exact cause of UptimeRobot alert**) |
| `/health` | `GET` / `HEAD` | `404 Not Found` | `0.55s` / `0.84s` | Missing liveness route |
| `/docs` | `GET` | `200 OK` | `1.06s` | Swagger UI served |
| `/openapi.json` | `GET` | `404 Not Found` | `0.61s` | Expected; mounted at `/api/v1/openapi.json` |
| `/api/v1/openapi.json` | `GET` | `200 OK` | `2.09s` | OpenAPI JSON schema served |
| `/api/v1/analytics/ministry-summary` | `GET` | `200 OK` | `7.31s` | DB reachable (`total_listings: 3`, `total_orders: 0`) |
| `/api/v1/marketplace/listings` | `GET` | `200 OK` | `1.28s` | Marketplace listings served |
| `/api/v1/marketplace/listings` | `OPTIONS` | `200 OK` | — | `access-control-allow-origin: https://team-catalyst-mu.vercel.app` |

---

## 3. Isolated Committed-Branch & Working-Tree Verification

| Environment | Command | Result |
|---|---|---|
| **Isolated detached worktree (`46f2358`, clean)** | `python -m pytest tests -q` | **`97 passed, 0 failed, 0 skipped, 195 warnings` in `26.97s`** |
| Working tree (with pre-existing auth edits + 5 updated auth tests) | `python -m pytest tests -v` | **`97 passed, 0 failed, 0 skipped, 262 warnings` in `22.73s`** |
| Frontend production build | `npm run build` (`tsc && vite build`) | **Passed** (`14.94s`, 0 errors) |
| Python syntax check | `py_compile` on modified modules | **Passed** (exit code `0`) |
| Docker build | `docker --version` | Docker `28.3.3` installed; daemon/config inaccessible in sandbox (`Access is denied` on `.docker/config.json`) |

### Deprecation Warnings Breakdown (Low Severity — Non-Blocking Tech Debt)
- `datetime.datetime.utcnow()` (app code: `forecasting_engine.py`, `procurement_contract_engine.py`, `data_quality_service.py`, `mandi_ingestion_service.py`, `market_intelligence_engine.py`, `cold_storage_engine.py`; libraries: `jose.jwt`, `sqlalchemy.sql.schema`).
- Pydantic v2 `class Config` deprecated in favor of `ConfigDict`, and `min_items` deprecated in favor of `min_length`.
- SQLAlchemy 2.0 `MovedIn20Warning` for `declarative_base()` import location.
- `pytest-asyncio` `asyncio_default_fixture_loop_scope` unset warning.

None of these warnings affect current Python 3.12 / FastAPI / SQLAlchemy runtime availability.

---

## 4. Recovery Commits on `fix/production-server-recovery`

1. `25b0c01` — `fix: restore production health monitoring and HEAD support` (`backend/app/main.py`, `backend/Dockerfile`)
2. `6464b37` — `fix: improve backend reliability and database handling` (`backend/app/db/database.py`, `backend/app/core/rate_limiter.py`, `backend/app/api/endpoints/analytics.py`)
3. `46f2358` — `test: add production recovery regression coverage` (`backend/tests/test_health_recovery.py`)
4. *(Docs commit adding `PRODUCTION_RECOVERY_REPORT.md`)*

### Preserved Uncommitted Work (Intentionally Not Mixed Into Recovery Commits)
- 25 pre-existing uncommitted files (including RBAC hardening across 6 endpoints, `config.py` / `init_db.py` secret-handling updates, `frontend/*`, `.gitignore`, `SECURITY_REPORT.md`, and `docker-compose.yml` which also contains the `/docs` → `/health` change alongside a pre-existing `SECRET_KEY` hunk).
- 5 updated auth tests (`test_end_to_end_pipeline.py`, `test_intelligence_phase6.py`, `test_opportunity_phase5.py`, `test_policy_phase7.py`, `test_stress_load.py`) kept grouped with the pre-existing RBAC hardening edits.
- Untracked `.env.example` templates, `ProvenanceBanner.tsx`, `.pptx` decks, and `scratch/`.

---

## 5. Render & UptimeRobot Configuration

### Render Web Service (Native Python runtime — `backend/Procfile` & `backend/build.sh`; `backend/Dockerfile` also updated)
- **Branch:** `main` (after merging PR)
- **Root Directory:** `backend`
- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **Health Check Path:** `/health`
- **Workers:** `1` (set `WEB_CONCURRENCY=1` if using Docker)

### Environment Variables (values omitted)
- `ENVIRONMENT=production` *(currently unset / reporting `development` in live `GET /`)*
- `SECRET_KEY=<persistent random secret>` *(required when `ENVIRONMENT=production`)*
- `DATABASE_URL=<Supabase PostgreSQL URI>`
- `SUPABASE_URL`, `SUPABASE_ANON_KEY` *(optional)*
- `DEMO_SEED_PASSWORD` *(only for manual `init_db.py` seeding)*

### UptimeRobot Configuration
- **Monitor Type:** HTTP(s)
- **URL:** `https://agridirect-backend-ogxs.onrender.com/health`
- **Request Method:** `HEAD` or `GET` (both return `HTTP 200`; `HEAD` returns empty body)
- **Expected Status:** `HTTP 200`
- **Interval:** 5 minutes
- **Timeout:** `>= 30s` (accounts for Render free-tier cold starts)
- **Optional secondary monitor (DB readiness):** `https://agridirect-backend-ogxs.onrender.com/ready`

---

## 6. Post-Deploy Verification Checklist

```bash
curl -I --max-time 60 https://agridirect-backend-ogxs.onrender.com/
curl -i --max-time 60 https://agridirect-backend-ogxs.onrender.com/health
curl -I --max-time 60 https://agridirect-backend-ogxs.onrender.com/health
curl -i --max-time 60 https://agridirect-backend-ogxs.onrender.com/healthz
curl -i --max-time 60 https://agridirect-backend-ogxs.onrender.com/ready
curl -i --max-time 60 https://agridirect-backend-ogxs.onrender.com/api/v1/marketplace/listings
```

- Confirm `GET /` reports `"environment": "production"`.
- Confirm UptimeRobot transitions to **UP** and clears the HTTP 405 incident.

---

## 7. Rollback Instructions
1. In Render Dashboard → **Events / Deploys**, select the previous known-good deploy and click **Rollback**.
2. Or revert the merge commit on `main` and redeploy. (No destructive DB migrations were introduced.)

---

## 8. Remaining Risks & Blockers
- **Render Dashboard:** Not accessible from this workspace — setting `ENVIRONMENT=production`, persistent `SECRET_KEY`, Health Check Path `/health`, and triggering/verifying the deploy require manual action.
- **Docker daemon:** Restricted inside local sandbox (`Access is denied`).
- **Pre-existing secret defaults in Git history:** `HEAD` previously contained hardcoded default `SECRET_KEY` / `SUPABASE_ANON_KEY` and `docker-compose.yml` `SECRET_KEY` (removed in your uncommitted working tree); `agmarknet_service.py` line 47 still has a hardcoded `data.gov.in` `api-key`.
- **Analytics latency:** `/api/v1/analytics/ministry-summary` runs ~15–20 sequential SQL queries (`7.31s` live); recommend consolidating in a follow-up PR.
