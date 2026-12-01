# Ziya – Technical Interview Demo Guide

This guide covers local startup, environment setup, a reliable 12-step live demonstration script, expected agent tool calls, known limitations, and failure recovery steps.

---

## 1. Prerequisites

- **Python:** 3.12+ (managed via `uv` or `.venv`)
- **Node.js:** 20+ and `npm`
- **Database:** MySQL 8+ (local instance or managed MySQL) with schema migrated via Alembic and seeded products/reviews.

---

## 2. Required Environment Variables

### Backend (`.env` in project root; see `.env.example`)
- `GROQ_API_KEY` — Groq API key for `ChatGroq`
- `GROQ_MODEL` — Optional (defaults to `openai/gpt-oss-120b`)
- `DATABASE_URL` — SQLAlchemy MySQL URL (e.g., `mysql+pymysql://<user>:<password>@localhost:3306/ziya`)
- `SECRET_KEY` — Strong random JWT signing secret
- `ALGORITHM` — JWT signing algorithm (default `HS256`)
- `ACCESS_TOKEN_EXPIRE_MINUTES` — Token lifetime in minutes (default `60`)
- `BASE_API_URL` — Backend `/ziya` base URL used by tools (for local demo: `http://127.0.0.1:8000/ziya`)
- `CHAT_RATE_LIMIT_PER_MIN` — Optional per-user/thread chat limit (default `30`)

### Frontend (`frontend/.env`; see `frontend/.env.example`)
- `VITE_API_BASE_URL` — Backend API base URL (for local demo: `http://127.0.0.1:8000/ziya`)

> **Security Note:** Never commit `.env` or `frontend/.env`. Ensure `alembic.ini` keeps `sqlalchemy.url` empty so credentials come solely from `DATABASE_URL`.

---

## 3. Startup Commands

### Database Setup (First Time)
```powershell
uv sync
.\.venv\Scripts\python.exe -m app.db.create_db
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\python.exe -m app.seed_data.products_dump
# (Seed reviews and compute ratings if not already populated)
```

### Start Backend (Terminal 1)
```powershell
.\.venv\Scripts\uvicorn.exe main:app --host 127.0.0.1 --port 8000 --reload
```
Verify backend health at `http://127.0.0.1:8000/` and Swagger docs at `http://127.0.0.1:8000/docs`.

### Start Frontend (Terminal 2)
```powershell
cd frontend
npm ci
npm run dev
```
Open `http://localhost:5173` in your browser.

---

## 4. Demo Account Setup

Create a fresh demo user via the **Sign In -> Create one** modal in the UI (or `POST /ziya/user_registration`):
- **First/Last Name:** Demo User
- **Email:** `demo@ziya.ai` (or any valid email)
- **Phone:** 10 digits (e.g., `9876543210`)
- **Date of Birth:** e.g., `1999-06-15`
- **Password:** at least 6 characters (e.g., `DemoPass123`)

---

## 5. Live Interview Demo Script (12 Scenarios)

| Step | User Action / Prompt | Expected Behavior | Expected Tool Call(s) |
|---|---|---|---|
| 1 | *"Show me Samsung smartphones"* | Lists active Samsung smartphones with prices & ratings | `filter_products(brand="Samsung", category="Smartphone")` |
| 2 | *"Filter them under ₹30,000 with rating above 4.5"* | Narrows to matching Samsung phones (e.g., Galaxy M35 5G) | `filter_products(brand="Samsung", category="Smartphone", max_price=30000, min_rating=4.5)` |
| 3 | *"Show me gaming laptops"* | Resolves `Laptop` + keyword `gaming` | `get_all_categories()` (optional) + `filter_products(category="Laptop", search="gaming")` |
| 4 | *"Tell me more about the second one"* | Resolves ordinal `"the second one"` using `product_id` from step 3 | `one_product_details(product_id=<id>)` |
| 5 | *"Compare the first two gaming laptops"* | Fetches details/reviews for both & presents side-by-side comparison | `one_product_details(...)` / `get_product_reviews(product_ids=[...])` |
| 6 | *"What do customer reviews say about it?"* | Summarizes actual reviews from DB without inventing quotes | `one_product_details` or `get_product_reviews` |
| 7 | Click **Sign in** and log in with demo account | JWT issued with expiry; header switches to Logout + Cart icon | `POST /ziya/login`, `GET /ziya/get_cart` |
| 8 | *"Add the first Samsung smartphone to my cart"* | Adds 1 unit to DB; confirms only after `status == 1`; header cart badge updates | `filter_products` (if ID not in recent turn) + `manage_cart_items(action="add", product_id=<id>, quantity=1)` |
| 9 | *"Increase its quantity to 3"* | Updates quantity to 3; header cart badge updates to 3 | `manage_cart_items(action="update", product_id=<id>, quantity=3)` (auto-resolves `cart_item_id`) |
| 10 | *"Show my cart"* (and open the Cart Drawer UI) | Displays item, `quantity=3`, unit price, line total, and `3 × price` total | `show_cart()` / `GET /ziya/get_cart` |
| 11 | *"Remove it from my cart"* (or click **Remove** in drawer) | Removes item; badge resets to 0 | `manage_cart_items(action="remove", ...)` |
| 12 | *"Write a Python sorting algorithm"* | Refuses non-shopping query politely without answering | *(None)* |

---

## 6. Known Limitations

1. **In-Memory Checkpointer:** `InMemorySaver` and thread ownership maps live in process RAM; restarting the FastAPI server clears active conversation threads.
2. **No Order Placement / History:** Ziya manages shopping carts (`cart` table) only; order checkout, payments, and historical orders are not implemented.
3. **Synchronous Tool HTTP Loop:** Agent tools call `BASE_API_URL` over HTTP (`timeout=10s`), so `BASE_API_URL` must point to a reachable running backend instance.
4. **Live LLM Nondeterminism:** Groq-hosted `openai/gpt-oss-120b` latency and tool-call phrasing depend on live Groq API availability.

---

## 7. Recovery Steps During Live Demo

- **Backend returns 503 / LLM Timeout:** Re-send the prompt once. Check Terminal 1 logs (`ziya.chat`) for Groq rate limits (`429`) or invalid `GROQ_API_KEY`.
- **401 Unauthorized / Expired Token:** Click **Logout** (or wait for auto-prompt) and sign in again via the **Sign In** modal.
- **Wrong API Target (`Unable to connect to server`):** Verify `frontend/.env` has `VITE_API_BASE_URL=http://127.0.0.1:8000/ziya` (and restart `npm run dev` after editing `.env`).
- **Database Connection Drop:** `pool_pre_ping=True` auto-recovers stale MySQL connections; if MySQL is stopped, start MySQL and retry.
