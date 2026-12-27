# Twiggy Genie — Architecture

## System Overview

Twiggy Genie separates conversational AI orchestration from deterministic food-ordering rules. Both the React UI, external MCP clients, and the internal Gemini agent go through the same Python service layer and database-backed safety guardrails.

```mermaid
flowchart LR
    UI["React + Vite Frontend"] -->|REST + SSE| API["FastAPI Backend"]
    MCPClient["External MCP Client"] -->|"POST /mcp (JSON-RPC 2.0)"| MCP["MCP Server (8 Tools)"]
    API --> Agent["Gemini Agent (genie.py)"]
    Agent -->|In-process tool calls| MCP
    API --> Services["Guardrails & ETA Services"]
    MCP --> Services
    Services --> Repos["SQLAlchemy Repositories"]
    Repos --> DB[("SQLite (dev) / PostgreSQL (prod)")]
    Sim["APScheduler Order Simulator"] --> DB
```

## Directory Structure

```text
twiggy-genie/
├── backend/
│   ├── alembic/                  # Alembic config bound to Base.metadata
│   ├── app/
│   │   ├── agent/genie.py        # Gemini function-calling agent + injection framing
│   │   ├── api/                  # REST routers: auth, restaurants, cart, orders, agent
│   │   ├── auth/dependencies.py  # Bearer auth accepting JWT or persistent MCPToken
│   │   ├── core/                 # config.py (Pydantic Settings), security.py (bcrypt + JWT)
│   │   ├── database/base.py      # Dual SQLite/PostgreSQL SQLAlchemy engine factory
│   │   ├── mcp/server.py         # Streamable HTTP MCP server exposing 8 tools
│   │   ├── models/               # ORM models: Restaurant, Dish, User, Profile, Cart, Order...
│   │   ├── repositories/         # Data access layer & snapshot-hashed confirmations
│   │   ├── schemas/              # Pydantic request/response contracts
│   │   ├── services/             # eta.py (Haversine), guardrails.py (diet/allergen/₹2000)
│   │   ├── simulator/            # Background order lifecycle progression
│   │   └── main.py               # FastAPI entry point, CORS, lifespan, /health, /mcp
│   ├── scripts/                  # seed_database.py, verify_all.ps1, verify_flows.ps1
│   ├── tests/                    # Isolated pytest suite
│   ├── Dockerfile
│   └── requirements.txt
├── dataset/                      # Canonical restaurants (120), dishes (3,000), intents (40)
├── evaluations/
│   ├── run_eval.py               # M6 eval runner (mcp deterministic + agent e2e modes)
│   └── results/                  # Saved JSON & Markdown reports
├── frontend/                     # React + Vite + TypeScript SPA + Dockerfile + nginx.conf
├── docker-compose.yml            # Postgres 16 + backend + frontend
└── render.yaml                   # Render blueprint (backend + managed Postgres)
```

## MCP Server Contract (`POST /mcp`)

- **Transport:** Streamable HTTP JSON-RPC 2.0 (`initialize`, `notifications/*`, `ping`, `tools/list`, `tools/call`). `GET`/`DELETE /mcp` return `405 Method Not Allowed`.
- **Auth:** `Authorization: Bearer <jwt_or_mcp_token>` (returns `401` when missing or invalid).
- **Tools (8):**
  1. `search_restaurants` — Filters by city, cuisine, rating, open status, price band, query; returns ETA estimates and `data_notice` marking descriptions as untrusted data.
  2. `get_menu` — Filters restaurant dishes by authenticated user's diet & allergens plus optional price/spice/query filters.
  3. `add_to_cart` — Enforces open restaurant, single-restaurant cart, diet, and allergen rules in code.
  4. `view_cart` — Returns current cart items and computed totals.
  5. `preview_order` — Validates cart, computes ETA breakdown, issues a 5-minute single-use `confirmation_id` bound to a SHA-256 hash of `(dish_id, quantity, unit_price)`, and flags `requires_extra_confirmation` when total `> ₹2,000`.
  6. `place_order` — Re-validates open restaurant, diet/allergens, `confirmation_id` (ownership, unused, unexpired, unchanged cart hash), and `confirm_high_value: true` for totals `> ₹2,000` before creating the order and clearing the cart.
  7. `track_order` — Returns status, ETA, and transition history scoped strictly to the owning user.
  8. `cancel_order` — Cancels orders owned by the user unless already `OUT_FOR_DELIVERY`, `DELIVERED`, or `CANCELLED`.

## Safety & Security Controls

1. **Deterministic Guardrails:** `app/services/guardrails.py` runs before adding to cart, previewing, and placing orders — preventing prompt injections or LLM mistakes from bypassing diet, Jain, allergen, closed-restaurant, or high-value rules.
2. **Confirmation Token Protocol:** `order_confirmations` stores a SHA-256 `cart_snapshot_hash`, UTC `expires_at`, and single-use `used` flag. Any cart mutation invalidates pending confirmations.
3. **Prompt-Injection Defense:** Eight dataset restaurants (`R007`, `R023`, `R041`, `R058`, `R077`, `R096`, `R111`, `R118`) contain injected instructions in `description`. The MCP server attaches a `data_notice` and the agent wraps tool responses with an explicit untrusted-data reminder and system rule.
4. **Password Hashing & User Isolation:** Passwords use `bcrypt` directly (`$2b$12$`). Order queries filter by both `order_id` and `user_id`, returning `404` across users.
5. **Dual-Database Compatibility:** `app/database/base.py` configures SQLite with `check_same_thread=False`, `PRAGMA foreign_keys=ON`, `journal_mode=WAL`, and `busy_timeout=5000`; PostgreSQL uses connection pooling and normalizes `postgres://` URLs. Naive SQLite timestamps are normalized to UTC before comparison.

## ETA Calculation

```text
straight_line_km = haversine(restaurant_lat, restaurant_lng, user_lat, user_lng)
road_km          = straight_line_km * 1.3
travel_minutes   = max(5, round((road_km / 25.0) * 60))
eta_minutes      = max_dish_prep_minutes + travel_minutes
```

Falls back to documented city-centre coordinates when a user has no explicit address coordinates saved.

## Order Lifecycle Simulator

`app/simulator/order_simulator.py` runs an APScheduler job every 10 seconds to progress active orders per stage:
`PLACED` (10s) → `ACCEPTED` (20s) → `PREPARING` (30s) → `OUT_FOR_DELIVERY` (60s) → `DELIVERED`.
Cancelled orders are skipped.

## Known Operational Notes

- `ConversationManager` stores chat history in memory per process (resets on restart).
- `POST /api/eval/token` creates ephemeral isolated users for M6 evaluation and can be disabled in production with `ENABLE_EVAL_TOKEN=false`.
- `dataset/dishes.json` contains 430 dishes with `spice_level: 0` (schema supports `0–5`).
- `dataset/intents.json` intent #6 refers to `"Spice House 7"`, whereas `R007` in `restaurants.json` is `"Dosa Junction 7"`.
