# Twiggy Genie

AI-powered food-ordering platform built with **FastAPI**, **React + TypeScript (Vite)**, **SQLAlchemy** (SQLite for local dev, PostgreSQL for deployment), **Model Context Protocol (MCP)** over Streamable HTTP, and **Gemini** function calling.

## Key Features

- **8 MCP Tools (`POST /mcp`, JSON-RPC 2.0 Streamable HTTP):**
  `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`.
- **Server-Side Safety Guardrails (enforced in code, never only via LLM prompt):**
  - Diet filtering & enforcement (`veg`, `jain`, `eggetarian`, `nonveg`)
  - Allergen blocking (`dairy`, `egg`, `gluten`, `peanut`, `shellfish`, `soy`, `tree_nut`)
  - Closed-restaurant rejection (`is_open: false`) across REST & MCP
  - Single-restaurant cart enforcement
  - Short-lived, single-use, cart-snapshot-hashed `confirmation_id` required for `place_order`
  - High-value order safeguard: orders above **₹2,000** require explicit second confirmation (`confirm_high_value: true`)
  - Prompt-injection defense: restaurant descriptions are tagged & handled strictly as untrusted data
- **Full Ordering Workflow & Simulator:** Cart → Preview (ETA via Haversine × road multiplier + prep time) → Place → Track → Cancel, plus background APScheduler progression (`PLACED` → `ACCEPTED` → `PREPARING` → `OUT_FOR_DELIVERY` → `DELIVERED`).
- **Gemini AI Agent (`POST /api/agent/chat`):** SSE streaming chat calling the exact same 8 MCP tools in-process.
- **Auth & Eval Support:** JWT (`HS256`) + bcrypt passwords, persistent per-user MCP bearer tokens (rotatable), and `/api/eval/token` for isolated M6 evaluation users.
- **Dataset Preserved:** Uses `dataset/` IDs verbatim (`R001`–`R120`, `D0001`–`D3000`).

---

## Quick Start (Local Development)

### 1. Backend (FastAPI + existing SQLite DB)

```powershell
cd backend
python -m pip install -r requirements.txt
# backend/.env defaults to backend/twiggy_genie_dev.db (SQLite).
# Add GEMINI_API_KEY in backend/.env to enable live Gemini chat.
python scripts/seed_database.py   # idempotent; confirms 120 restaurants, 3,000 dishes
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

- Health check: `http://localhost:8000/health`
- Swagger docs: `http://localhost:8000/docs`
- MCP endpoint: `POST http://localhost:8000/mcp` (requires `Authorization: Bearer <jwt_or_mcp_token>`)

### 2. Frontend (React + Vite + TypeScript)

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/api`, `/health`, and `/mcp` to `http://localhost:8000`.

### 3. Using PostgreSQL

Set `DATABASE_URL` in `backend/.env` (or deployment environment):

```env
DATABASE_URL=postgresql://user:password@localhost:5432/twiggy_genie
```

Both `postgres://` and `postgresql://` URIs are handled automatically by `backend/app/database/base.py`. Run `python scripts/seed_database.py` once to create tables and seed the dataset.

---

## Testing & Evaluation

### Automated Tests (`pytest`)
Tests run against an isolated temporary copy of `twiggy_genie_dev.db`:

```powershell
python -m pytest backend/tests -v
```

### Live Backend Verification Script

```powershell
.\backend\scripts\verify_all.ps1 -Base http://127.0.0.1:8000
```

### M6 Evaluation Harness (`dataset/intents.json`)

```powershell
# Deterministic MCP + guardrails eval across all 40 intents (no Gemini key required):
python evaluations/run_eval.py --base http://127.0.0.1:8000 --mode mcp --limit 40

# End-to-end Gemini agent eval (requires GEMINI_API_KEY in backend/.env):
python evaluations/run_eval.py --base http://127.0.0.1:8000 --mode agent --limit 25
```

Reports are saved to `evaluations/results/`.

---

## Latest Verification Results

- `pytest backend/tests -v`: **11 / 11 passed**
- `backend/scripts/verify_all.ps1`: **61 / 61 passed**
- `evaluations/run_eval.py --mode mcp --limit 40`: **40 / 40 passed (100.0%)** in 12.29s ([eval_mcp_20261227_151946.md](evaluations/results/eval_mcp_20261227_151946.md))
- Fresh SQLite DB initialization (`seed_database.py` on empty DB): **PASS** (120 restaurants, 3,000 dishes)
- Browser E2E test (`http://127.0.0.1:5173`): **PASS** — signup, restaurant search & open-only filter, menu diet/allergen filter & dish search, add to cart, quantity update, order preview/ETA/confirmation ID, place order, live order timeline, cancel order, Genie AI missing-key warning, profile/MCP token display, logout & login persistence
- `frontend`: built cleanly with `tsc -b && vite build`
- `render.yaml` & `docker-compose.yml`: valid YAML schema
- **Pending:**
  - Live Gemini agent evaluation (`--mode agent`) — pending `GEMINI_API_KEY` in `backend/.env`
  - Local PostgreSQL runtime test — pending Docker/PostgreSQL availability on this machine
  - Git initialization & push — pending Git installation and user review

---

## Deployment

### Backend + PostgreSQL on Render (`render.yaml`)
1. Push the reviewed repo to GitHub.
2. In Render Dashboard → **New → Blueprint**, select the repository. Render reads `render.yaml` to provision:
   - Managed PostgreSQL database `twiggy-genie-db` (note: Render's `free` Postgres plan expires after 30 days).
   - Docker web service `twiggy-genie-backend` built from `backend/Dockerfile` (`seed_database.py` runs idempotently on startup, creating all 12 tables and seeding 120 restaurants + 3,000 dishes).
3. Set environment variables in Render:
   - `GEMINI_API_KEY`: your Gemini API key (optional until enabling AI chat)
   - `FRONTEND_URL`: your deployed frontend origin (e.g., `https://your-app.vercel.app`, no trailing slash required)
   - `ENABLE_EVAL_TOKEN`: `true` for AccioJob M6 evaluation (set `false` afterward if desired)
4. Verify `https://<backend-url>/health` returns `{"status":"ok",...}` and `POST https://<backend-url>/mcp` returns `401` without a bearer token.

### Frontend on Vercel / Netlify
1. Set **Root Directory** to `frontend`.
2. Build command: `npm run build` | Output directory: `dist`.
3. Set environment variable `VITE_API_BASE_URL=https://<backend-url>` (no trailing slash).
4. Deploy, then copy the frontend URL back into `FRONTEND_URL` on Render and redeploy/restart backend.

### Docker Compose (Local / VM Full Stack)

```bash
GEMINI_API_KEY=your-key SECRET_KEY=long-random-secret docker compose up --build
```

### Preparing GitHub Repository (after installing Git)

```powershell
git init
git status   # verify .env, *.db, *.txt logs, duplicates, node_modules, and dist are ignored
git add .
git commit -m "Twiggy Genie: FastAPI + MCP (8 tools) + React + eval harness"
```

Review `git status` and staged files before creating a remote or pushing.

## Environment Variables (`backend/.env`)

| Variable | Default | Purpose |
|---|---|---|
| `DATABASE_URL` | `sqlite:///.../backend/twiggy_genie_dev.db` | SQLite locally; PostgreSQL URI in prod |
| `SECRET_KEY` | dev placeholder | JWT signing key (must change in prod) |
| `GEMINI_API_KEY` | empty | Enables live Gemini agent responses |
| `GEMINI_MODEL` | `gemini-2.0-flash` | Gemini model name |
| `FRONTEND_URL` | `http://localhost:5173` | Allowed CORS origin |
| `ENABLE_EVAL_TOKEN` | `true` | Enables `POST /api/eval/token` |
| `ENABLE_SIMULATOR` | `true` | Runs background order status simulator |
