# FormGuard — Render Starter Deployment Guide

**Status:** Configuration prepared for review. **Do not deploy or create paid resources without owner approval.**

## 1. Verified Recurring Cost Breakdown (Checked 28 December 2026)

| Component | Tier | Monthly Cost |
| --- | --- | --- |
| Render Workspace | Hobby | **\$0.00 / mo** |
| Render Web Service (`formguard-api`) | Starter (`0.5 CPU / 512 MB RAM`, Docker) | **\$7.00 / mo** |
| Persistent Disk (`formguard-data`) | `1 GB` mounted at `/data/formguard` | **\$0.25 / mo** *(prorated/sec)* |
| Frontend static hosting | Cloudflare Pages / Vercel Hobby (platform subdomain) | **\$0.00 / mo** |
| Custom domain | None (platform subdomain initially) | **\$0.00 / mo** |
| **Total recurring base cost** | | **\$7.25 / mo** *(excl. bandwidth overages)* |

*Note:* Persistent disks on Render require a paid web service tier (Starter or above). Always confirm current rates in Render billing before confirming deployment.

## 2. Architecture & Retention Policy

- **Frontend:** Static React + Vite build (`frontend/dist/`) served over HTTPS on a platform subdomain.
- **Backend:** Single-worker Dockerized FastAPI container (`--workers 1 --no-access-log`) with `tesseract-ocr`, `tesseract-ocr-eng`, and `tesseract-ocr-osd` installed.
- **Storage:** Private persistent disk mounted at `/data/formguard` (SQLite at `/data/formguard/formguard.sqlite3`, uploads at `/data/formguard/uploads`), owned by non-root user `formguard`, outside any static web root.
- **Session expiry & deletion:**
  - Server-side TTL: `FORMGUARD_SESSION_TTL_SECONDS=86400` (**24 hours**).
  - Background cleanup: `FORMGUARD_CLEANUP_INTERVAL_SECONDS=60` (**every 60 seconds** + startup purge).
  - Browser inactivity timer: **15 minutes** while the tab is open (`DELETE /sessions/{id}`).
  - Explicit **Delete session** button removes DB rows and files (`204`); later access returns `404`.
  - Reports and downloadable PDFs are generated on demand and **never stored** in SQLite.

## 3. Security Checklist (Before Enabling Public Traffic)

- [x] **HTTPS:** Automatic TLS at Render edge (and Cloudflare/Vercel frontend). `Caddyfile.example` included for optional self-hosted VPS use.
- [x] **Exact CORS:** `FORMGUARD_CORS_ORIGINS` is set explicitly in Render (`sync: false`) as a JSON array containing only the exact HTTPS frontend origin (no localhost origins).
- [x] **Rate limiting:** Built-in per-IP sliding-window middleware (`backend/app/rate_limit.py`):
  - `POST /sessions`: 10 req / 60 s per IP
  - `POST /sessions/*/documents`: 20 req / 60 s per IP
  - `POST /sessions/*/check`: 30 req / 60 s per IP
  - `POST /sessions/*/report.pdf`: 20 req / 60 s per IP
  - Returns `429` with `Retry-After`; `/health` is exempt.
- [x] **Upload restrictions:** Streaming multipart cap, 10 MB/file, max 5 files, max 30 pages, pixel/OCR edge caps, OCR timeouts.
- [x] **Session isolation:** SHA-256 hashed Bearer tokens (`secrets.compare_digest`), cross-session returns `404`, `Cache-Control: no-store`.
- [x] **Private persistent storage:** Mounted at `/data/formguard`, non-root user, never served statically.
- [x] **No secrets in repo:** `.env.production.example` and `frontend/.env.production.example` contain placeholders only; no external AI API keys required.
- [x] **No PII access logs:** `--no-access-log` enabled in `backend/Dockerfile`.
- [ ] **Backups policy:** Decide before real-user rollout — for a stateless pre-submission tool holding temporary applicant files, disabling long-term disk snapshots avoids retaining deleted documents in backups. If backups are enabled for availability, document snapshot retention so it matches the deletion promise.
- [ ] **Pre-deployment billing confirmation:** Confirm exact Render total in dashboard before provisioning.

## 4. Deployment Steps (Run Only After Approval)

1. Confirm Render workspace is Hobby (\$0/mo) and approve \$7.25/mo Starter + 1 GB disk billing.
2. Create the service from `render.yaml` (`autoDeploy: false` so every release requires explicit trigger).
3. Set `FORMGUARD_CORS_ORIGINS` to `["https://<your-frontend-subdomain>"]`.
4. Deploy backend and verify `GET https://<api>/health` returns `200 {"status":"ok"}`.
5. Deploy `frontend/` with `VITE_API_URL=https://<api>` and SPA fallback `/* → /index.html`.
6. Run the production acceptance checklist using **only fictional SPECIMEN documents**.
