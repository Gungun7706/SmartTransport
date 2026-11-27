# SmartTransport — Deployment Guide (Render + Vercel)

This project is configured for split deployment:
- **Backend (FastAPI + PostgreSQL):** Render (`render.yaml` at repo root, `backend/` as root directory)
- **Frontend (Static HTML/CSS/JS):** Vercel (`vercel.json` at repo root)

---

## 1. Deploy Backend to Render

### Option A: Blueprint (Recommended)
1. Push this repository to GitHub/GitLab.
2. In the [Render Dashboard](https://dashboard.render.com/), click **New → Blueprint** and select your repository.
3. Render will automatically detect `render.yaml` at the root and provision:
   - `smarttransport-db` (Managed PostgreSQL)
   - `smarttransport-backend` (Python 3.12 Web Service running `backend/render_build.sh` and `backend/render_start.sh`)
4. Once deployed, copy your backend URL (e.g. `https://smarttransport-backend.onrender.com`) and verify `https://smarttransport-backend.onrender.com/api/health` returns `{"status": "ok"}`.

### Option B: Manual Web Service
1. Create a **PostgreSQL** database on Render and copy its **Internal Database URL** (or External URL).
2. Create a **Web Service** on Render:
   - **Root Directory:** `backend`
   - **Runtime:** Python 3
   - **Build Command:** `chmod +x render_build.sh && ./render_build.sh`
   - **Start Command:** `chmod +x render_start.sh && ./render_start.sh`
   - **Health Check Path:** `/api/health`
3. Add the following **Environment Variables**:
   - `DATABASE_URL` = *(your Render PostgreSQL connection string — `postgres://` and `postgresql://` are automatically converted to `postgresql+asyncpg://`)*
   - `SECRET_KEY` = *(a strong random 32+ char string, e.g. generated via `python -c "import secrets; print(secrets.token_urlsafe(48))"`)*
   - `JWT_ALGORITHM` = `HS256`
   - `ACCESS_TOKEN_EXPIRE_MINUTES` = `120`
   - `CORS_ORIGINS` = `https://your-app.vercel.app` *(update after Vercel deploy)*
   - `DEBUG` = `false`

> **Note:** `backend/render_start.sh` runs `python seed.py` idempotently on startup, so the database tables and demo accounts (`demo@smarttransport.com` / `Demo@12345` and `admin@smarttransport.com` / `Admin@12345`) are created automatically.

---

## 2. Deploy Frontend to Vercel

1. Open `config.js` in the repository root and set `API_URL` to your Render backend URL:
   ```js
   window.SMARTTRANSPORT_CONFIG = {
     API_URL: "https://smarttransport-backend.onrender.com"
   };
   ```
   *(Commit and push this change, or deploy via Vercel CLI.)*
2. In the [Vercel Dashboard](https://vercel.com/new), click **Add New → Project** and import your repository:
   - **Framework Preset:** Other
   - **Root Directory:** `./` (repo root)
   - **Build Command:** *(leave blank — `vercel.json` handles static output)*
   - **Output Directory:** `.`
3. Deploy! Vercel will give you a production URL such as `https://smarttransport.vercel.app`.

---

## 3. Connect CORS on Render

1. Go back to your Render Web Service → **Environment**.
2. Update `CORS_ORIGINS` to include your exact Vercel URL (comma-separated if you have multiple domains, no trailing slash):
   ```
   https://smarttransport.vercel.app
   ```
3. Save changes (Render will automatically redeploy/restart with the new CORS origin).

---

## 4. Verify Production Deployment

- Visit your Vercel URL and check the footer badge — it should show **FastAPI Backend Connected**.
- Test login (`Quick Demo Login` or `Register`), route search, booking creation, and live tracking WebSocket (`wss://`).
