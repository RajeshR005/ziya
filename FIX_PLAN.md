# Ziya – Phased Fix Plan

**Baseline:** `origin/main` (`aa9fecb`)  
**Checkpoints:** `backup/pre-sync-db04a1a` (pre-sync local `main`), `checkpoint/origin-main-aa9fecb` (clean `origin/main` baseline)

---

## Priority Classification

### P0 – Critical
- **DEF-01 / DEF-02:** Eliminate global `ACCESS_TOKEN` race in `ziya/tools/auth_tool.py` and `app/api/chat.py`; pass per-request auth context safely via `contextvars` / request-scoped context; validate JWT and bind `thread_id` ownership per user.
- **DEF-03:** Add `exp`/`iat` expiration to JWTs in `app/deps.py` and fail safely when `SECRET_KEY` / `ALGORITHM` are missing.
- **DEF-04:** Remove hardcoded DB credentials from `alembic.ini` (`alembic/env.py` already reads `DATABASE_URL`).
- **DEF-05 / DEF-06 / DEF-07:** Fix `/get_cart` (`app/api/show_orders.py`) to include `quantity`, `product_id`, `line_total`, `stock_quantity`; multiply `price * quantity`; safely handle missing/inactive products without `AttributeError`.
- **DEF-08:** Add case-insensitive `search` keyword filtering to `app/api/filter_products.py` and `ziya/tools/filter_products_tool.py`; remove hallucinated `"Gaming Laptop"` category from `ziya/prompts.py`.
- **DEF-09:** Include `product_id` in `/get_all_products` and `/top_rated`.
- **DEF-10 / DEF-11:** Fix `manage_cart_items` (`remove` action, validation, error handling) and fix/deprecate `all_products_tool.py`.

### P1 – High
- **DEF-12:** Validate `user_data` existence and `status == 1` in `app/deps.py` (`get_current_user`) and `app/api/login.py`.
- **DEF-13:** Validate `quantity >= 1`, `stock_quantity > 0`, and `quantity <= stock_quantity` in `add_cart.py` and `cart_update.py` (reject negative quantities with `400`, allow `0` in `cart_update` to remove).
- **DEF-14:** Rename/clarify `show_cart` (while keeping safe routing/documentation) and remove false "orders" claims from prompt & tool docstrings.
- **DEF-15:** Fix `is not None` bounds in `app/api/filter_products.py` and remove dead `if not get_data:` check.
- **DEF-16:** Standardize HTTP status codes (`400`, `401`, `404`, `409`) across endpoints and sanitize `/chat` 500 error responses (no raw exception leaks).
- **DEF-17:** Enforce unique `email` check/constraint, digit-only 10-digit phone validation (or normalized digits), and password minimum length in `register_user.py` / `register_user_schema.py`.
- **DEF-18:** Add `pool_pre_ping=True`, `pool_recycle=1800`, and `DATABASE_URL` validation in `app/db/session.py`.
- **DEF-19:** Centralize tool HTTP calls with strict timeouts, status handling, clean error payloads, and optional in-process/configurable base URL fallback; expose `get_product_reviews` tool; align CLI `ziya/agent.py` tools.
- **DEF-20 / DEF-21 / DEF-22 / DEF-23 / DEF-24:** Sync frontend `cartCount` on auth and chat responses, rotate `thread_id` & clear chat on auth change, use `VITE_API_BASE_URL`, fix auth keyword interception false positives, and harden prompt injection boundaries.

### P2 – Medium
- **DEF-25:** Filter `Product.status == 1` in `category_api.py`, `brands_api.py`, and `top_rated.py`.
- **DEF-26:** Keep `stock_quantity` consistently numeric (`int`) in `one_product.py` (add `in_stock: bool` / `availability` string separately).
- **DEF-27:** Guard `products_dump.py` and `review_dump.py` behind `if __name__ == "__main__":` and handle `avg_rating is None`.
- **DEF-28:** Add `ChatGroq` timeout/retries, `recursion_limit`, message trimming/windowing, and per-user/IP chat rate limiting.
- **DEF-29:** Fix frontend `loginUser` error handling, `AuthModal` timer cleanup & mobile overflow, `useChat` `AbortController` timeout, and `CartDrawer` loading lock.

### P3 – Low
- Remove unused imports, add DB indexes/unique constraints in models (with non-destructive migration notes).

---

## Phased Implementation Schedule & Files Affected

| Phase | Scope | Files Affected | Verification |
|---|---|---|---|
| **Phase A** | Security, JWT, Credentials, Thread & Token Isolation | `alembic.ini`, `app/deps.py`, `app/db/session.py`, `app/api/login.py`, `app/api/register_user.py`, `app/schemas/register_user_schema.py`, `app/models/user.py`, `app/api/chat.py`, `ziya/tools/auth_tool.py`, `.env.example` | Unit tests for JWT expiry, invalid/expired token, inactive/deleted user, cross-user cart & thread isolation |
| **Phase B** | Backend APIs & Cart Correctness | `app/api/show_orders.py`, `app/api/add_cart.py`, `app/api/cart_update.py`, `app/api/filter_products.py`, `app/api/one_product.py`, `app/api/all_products.py`, `app/api/top_rated.py`, `app/api/category_api.py`, `app/api/brands_api.py`, `app/api/get_reviews.py`, `app/seed_data/*.py` | Unit tests for cart totals, quantities, stock limits, missing products, filter `0` boundaries, keyword search, inactive product filtering |
| **Phase C** | Tools, Agent & System Prompt Optimization | `ziya/prompts.py`, `ziya/agent.py`, `ziya/tools/__init__.py`, `ziya/tools/http_client.py` (new helper), `ziya/tools/filter_products_tool.py`, `ziya/tools/one_product_tool.py`, `ziya/tools/manage_cart.py`, `ziya/tools/view_cart_tool.py`, `ziya/tools/category_tool.py`, `ziya/tools/brands_tool.py`, `ziya/tools/reviews_tool.py` (new), `ziya/tools/all_products_tool.py`, `app/api/chat.py` | Mocked LLM & API tests for tool selection, error recovery, timeouts, recursion limit, prompt injection safety, CLI tool parity |
| **Phase D** | React Frontend Sync & UX | `frontend/src/services/api.js`, `frontend/src/hooks/useAuth.jsx`, `frontend/src/hooks/useChat.js`, `frontend/src/App.jsx`, `frontend/src/components/CartDrawer/CartDrawer.jsx`, `frontend/src/components/AuthModal/AuthModal.jsx`, `frontend/src/components/AuthModal/AuthModal.module.css`, `frontend/src/components/Header/Header.jsx`, `frontend/src/components/Chat/Chat.jsx`, `frontend/.env.example` | `npm ci`, `npm run lint`, `npm run build` |
| **Phase E** | Full Automated Test Suite & Interview Demo Readiness | `tests/` (35+ test cases), `TEST_REPORT.md`, `DEMO_GUIDE.md`, `AUDIT_REPORT.md` / `FIX_PLAN.md` updates | Full `unittest` regression suite + frontend lint & build |

---

## Testing Strategy
- **Isolated Test Database:** SQLite in-memory (`sqlite:///:memory:` with `StaticPool`) injected via FastAPI `dependency_overrides[get_db]` — **zero writes** to local or production MySQL.
- **Mocked LLM & HTTP:** Deterministic mocked `ChatGroq` / agent responses and mocked `requests` HTTP failures (`404`, `500`, `Timeout`) to test all 35 required scenarios reliably without burning live Groq quota or hitting Render.
