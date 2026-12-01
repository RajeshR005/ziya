# Ziya – End-to-End Audit Report

**Repository:** `https://github.com/RajeshR005/ziya`  
**Audited Baseline:** `origin/main` (`aa9fecb`)  
**Audit Date:** 2026-12-01  
**Audit Scope:** Backend FastAPI APIs, SQLAlchemy/MySQL models & Alembic migrations, JWT authentication, LangChain/LangGraph agent, system prompts, agent tools, and React + Vite frontend.

---

## 1. System Architecture & Execution Flow

### Web Application Flow
1. **React Frontend (`frontend/src/`)**: Manages chat UI (`Chat.jsx`, `useChat.js`), JWT auth modal (`AuthModal.jsx`, `useAuth.jsx`), and shopping cart drawer (`CartDrawer.jsx`, `Header.jsx`) via `services/api.js`.
2. **FastAPI Entrypoint (`main.py`, `app/api/routers.py`)**: Exposes `/ziya/*` REST endpoints and `/ziya/chat`, plus CORS middleware.
3. **Authentication (`app/deps.py`, `app/api/login.py`, `app/api/register_user.py`)**: Password hashing via `pwdlib` (`PasswordHash.recommended()`), JWT encode/decode via `python-jose`, and `OAuth2PasswordBearer(tokenUrl="ziya/login")`.
4. **Agent / LangGraph (`app/api/chat.py`, `ziya/prompts.py`, `ziya/tools/`)**: `create_agent` with `ChatGroq(model="openai/gpt-oss-120b")` and `InMemorySaver` checkpointer.
5. **Tool Execution**: Synchronous `requests` HTTP calls back to `BASE_API_URL` endpoints.
6. **Database (`app/db/session.py`, `app/models/`)**: MySQL via SQLAlchemy ORM (`users`, `products`, `cart`, `reviews`) and Alembic (`alembic/`).

### CLI Agent vs. Web Application Agent

| Dimension | Web Agent (`app/api/chat.py`) | CLI Agent (`ziya/agent.py`) |
|---|---|---|
| **Tools** | `get_all_categories`, `get_all_brands`, `filter_products`, `one_product_details`, `manage_cart_items`, `show_orders` (`login` imported, unused) | `login`, `filter_products`, `one_product_details`, `manage_cart_items`, `show_orders` (missing `get_all_categories` & `get_all_brands`) |
| **System Prompt** | `ziya/prompts.py` | Same `ziya/prompts.py` — contradicts CLI by instructing never to ask for email/password |
| **Model** | `ChatGroq(model="openai/gpt-oss-120b")` | `ChatGroq(model="openai/gpt-oss-120b")` |
| **Memory / Thread** | Shared `InMemorySaver()`, client-supplied `thread_id` | `InMemorySaver()`, hardcoded `thread_id="Rajesh"` |
| **Auth Handling** | Mutates global `auth_tool.ACCESS_TOKEN` per request | Mutates global `auth_tool.ACCESS_TOKEN` via `login` tool |

---

## 2. Inspected Files

- **Backend Core:** `main.py`, `app/deps.py`, `app/utils.py`, `app/db/base.py`, `app/db/session.py`, `app/db/create_db.py`, `app/schemas/register_user_schema.py`, `app/models/__init__.py`, `app/models/user.py`, `app/models/product.py`, `app/models/cart.py`, `app/models/review.py`
- **API Endpoints:** `app/api/routers.py`, `app/api/chat.py`, `app/api/login.py`, `app/api/register_user.py`, `app/api/all_products.py`, `app/api/one_product.py`, `app/api/filter_products.py`, `app/api/category_api.py`, `app/api/brands_api.py`, `app/api/top_rated.py`, `app/api/get_reviews.py`, `app/api/add_cart.py`, `app/api/cart_update.py`, `app/api/show_orders.py`
- **Agent & Tools:** `ziya/agent.py`, `ziya/prompts.py`, `ziya/tools/__init__.py`, `ziya/tools/auth_tool.py`, `ziya/tools/all_products_tool.py`, `ziya/tools/brands_tool.py`, `ziya/tools/category_tool.py`, `ziya/tools/filter_products_tool.py`, `ziya/tools/one_product_tool.py`, `ziya/tools/manage_cart.py`, `ziya/tools/view_cart_tool.py`
- **Frontend:** `frontend/package.json`, `frontend/vite.config.js`, `frontend/index.html`, `frontend/src/main.jsx`, `frontend/src/App.jsx`, `frontend/src/services/api.js`, `frontend/src/hooks/useAuth.jsx`, `frontend/src/hooks/useChat.js`, `frontend/src/components/Header/Header.jsx`, `frontend/src/components/Chat/Chat.jsx`, `frontend/src/components/CartDrawer/CartDrawer.jsx`, `frontend/src/components/AuthModal/AuthModal.jsx`, plus CSS modules
- **Config & Migrations:** `alembic.ini`, `alembic/env.py`, `alembic/versions/18a4867dac77_initial_tables.py`, `pyproject.toml`, `requirements.txt`, `render.yaml`, `.gitignore`, `app/seed_data/products_dump.py`, `app/seed_data/review_dump.py`

---

## 3. Verified Defects & Root Causes

### P0 – Critical (Security, Cross-User Leakage, Crashes, Core Failures)

| ID | Defect | File(s) | Root Cause & Impact |
|---|---|---|---|
| **DEF-01** | **Global `ACCESS_TOKEN` race condition / cross-user cart leak** | `ziya/tools/auth_tool.py`, `app/api/chat.py` | Module-level `ACCESS_TOKEN` is overwritten on every `/chat` request. Concurrent users overwrite each other's tokens, causing unauthorized access or modifying another user's cart. `login()` also returns raw JWT to LLM history. |
| **DEF-02** | **Unbound `thread_id` allows conversation hijacking** | `app/api/chat.py` | `/chat` passes arbitrary client-supplied `request.thread_id` directly to LangGraph `InMemorySaver` with no user verification or namespacing. Any user knowing/guessing a `thread_id` accesses another user's conversation history. |
| **DEF-03** | **JWT tokens never expire & missing env validation** | `app/deps.py`, `app/api/login.py` | `create_jwt_token` omits `exp`/`iat` claims; `SECRET_KEY` and `ALGORITHM` default to `None` if env vars are absent, crashing at runtime or creating permanent tokens. |
| **DEF-04** | **Hardcoded DB credentials committed in Git** | `alembic.ini` | Line 89 contains plaintext MySQL credentials in version control (and `origin/main` exposed production Clever Cloud credentials). *Credential rotation is strongly advised.* |
| **DEF-05** | **Cart total ignores `quantity`** | `app/api/show_orders.py` | `total_cart_value += get_product.price` ignores `i.quantity`, undercharging/misreporting multi-unit carts. |
| **DEF-06** | **Cart API response omits `quantity` (and `product_id`)** | `app/api/show_orders.py` | `/get_cart` omits `quantity`, forcing `CartDrawer.jsx` (`item.quantity \|\| 1`) to always display `1` and compute wrong `+`/`-` updates, and blinding the AI agent to actual quantities. |
| **DEF-07** | **Missing/inactive cart product causes HTTP 500** | `app/api/show_orders.py` | When `get_product` is `None`, the `if not get_product:` branch immediately accesses `get_product.product_name`, raising `AttributeError`. |
| **DEF-08** | **No keyword search in `filter_products` + prompt category hallucination** | `app/api/filter_products.py`, `ziya/prompts.py`, `ziya/tools/filter_products_tool.py` | `products_dump.py` stores all gaming laptops under `category="Laptop"`, yet `prompts.py` uses `"Gaming Laptop"` as an example category, and `/filter_products/` has no keyword search across name/description. |
| **DEF-09** | **Missing `product_id` in `/get_all_products` and `/top_rated`** | `app/api/all_products.py`, `app/api/top_rated.py` | Responses omit `product_id`, breaking follow-up detail lookups and cart additions. |
| **DEF-10** | **`manage_cart_items` returns `None` on unsupported action** | `ziya/tools/manage_cart.py` | Missing `else` branch (e.g., if LLM calls `action="remove"`) returns `None`; `add` does not return `cart_item_id`, breaking subsequent `update` calls unless cart is fetched first. |
| **DEF-11** | **Broken dead tool `all_products_tool.py`** | `ziya/tools/all_products_tool.py` | Prints `BASE_API_URL` at import and has no docstring, causing `@tool` `ValueError` if imported. |

### P1 – High (Auth Bypass, Data Integrity, Tool & Frontend Sync)

| ID | Defect | File(s) | Root Cause & Impact |
|---|---|---|---|
| **DEF-12** | **Deleted/inactive users not validated** | `app/deps.py`, `app/api/login.py` | `get_current_user` does not check `if not user_data` (returns `None` causing 500s) or `user_data.status == 1`. `login` does not block inactive users. |
| **DEF-13** | **Invalid cart quantity & stock checks missing** | `app/api/add_cart.py`, `app/api/cart_update.py` | Allows `quantity <= 0`, out-of-stock (`stock_quantity == 0`), and `quantity > stock_quantity`. `cart_update` treats negative numbers as delete instead of rejecting invalid input. |
| **DEF-14** | **`show_orders` misleads LLM into treating cart as orders** | `ziya/tools/view_cart_tool.py`, `ziya/prompts.py` | Calls `/get_cart` while claiming to retrieve placed orders; no orders table/endpoint exists. |
| **DEF-15** | **Price & rating filter `0` boundary bug** | `app/api/filter_products.py` | Truthiness checks (`if min_price and max_price:`) ignore `0` values (`min_price=0` or `max_price=0`). `if not get_data:` checks a Query object (dead code). |
| **DEF-16** | **Inconsistent HTTP status codes & error leakage** | `app/api/*.py` | Endpoints return `200 OK` with `{"status": 0, ...}` on auth/not-found/validation errors; `/chat` leaks raw `str(e)` in HTTP 500 responses. |
| **DEF-17** | **Weak user registration validation & missing unique email constraint** | `app/models/user.py`, `app/api/register_user.py`, `app/schemas/register_user_schema.py` | `email` lacks `unique=True` in model/migration; `phone_number` only checks `len == 10` (allows non-digits); no minimum password length. |
| **DEF-18** | **DB connection pool lacks `pool_pre_ping`** | `app/db/session.py` | Remote MySQL idle disconnects cause intermittent `MySQL server has gone away` 500 errors. |
| **DEF-19** | **Tools lack HTTP timeouts, status checks, & error handling** | `ziya/tools/*.py` | Unbounded `requests` calls can hang indefinitely; non-JSON error responses crash the agent; `auth_tool.py` raises `KeyError` on failed login; self-HTTP hairpin adds latency. |
| **DEF-20** | **Frontend `cartCount` never syncs on login or chat cart changes** | `frontend/src/App.jsx`, `frontend/src/components/CartDrawer/CartDrawer.jsx` | `cartCount` only updates when `CartDrawer` opens and is never reset on logout. |
| **DEF-21** | **Frontend `thread_id` persists across logout/user switch** | `frontend/src/hooks/useChat.js`, `frontend/src/App.jsx` | Logging out and signing in as another user reuses the previous chat history and backend `thread_id`. |
| **DEF-22** | **Frontend API URL hardcoded to production Render** | `frontend/src/services/api.js` | Ignores `import.meta.env.VITE_API_BASE_URL`, causing local testing to hit production. |
| **DEF-23** | **Fragile keyword auth interception in chat** | `frontend/src/App.jsx` | Triggers login modal on informational questions containing `"buy"` or `"purchase"`, while missing synonyms like `"basket"`/`"bag"`. |
| **DEF-24** | **Prompt injection risks** | `app/api/chat.py`, `ziya/prompts.py` | User message embeds spoofable `[SYSTEM: ...]` prefix; product descriptions and reviews are not explicitly delimited as untrusted data. |

### P2 – Medium (Reliability, UX, Hygiene)

| ID | Defect | File(s) | Root Cause & Impact |
|---|---|---|---|
| **DEF-25** | **Category, brand, & top-rated endpoints include inactive products** | `app/api/category_api.py`, `app/api/brands_api.py`, `app/api/top_rated.py` | Missing `Product.status == 1` filter. |
| **DEF-26** | **`one_product.py` returns mixed string/int `stock_quantity`** | `app/api/one_product.py` | Returns string `"This product is out of stocks"` when `0`, int otherwise; also omits `product_id`. |
| **DEF-27** | **Seed scripts run on import & crash on unreviewed products** | `app/seed_data/products_dump.py`, `app/seed_data/review_dump.py` | Top-level DB writes execute on import; `round(float(None), 1)` crashes if a product has no reviews. |
| **DEF-28** | **No LLM timeout, retries, `recursion_limit`, or rate limiting** | `app/api/chat.py` | Groq hangs or tool loops can stall requests indefinitely; unbounded `InMemorySaver` grows in RAM. |
| **DEF-29** | **Frontend `loginUser`, `AuthModal`, & `useChat` UX edge cases** | `frontend/src/services/api.js`, `AuthModal.jsx`, `AuthModal.module.css`, `useChat.js` | `loginUser` lacks `!response.ok` check; uncleaned `setTimeout` in `AuthModal`; register modal lacks mobile scroll; `useChat` lacks request timeout; `CartDrawer` allows double-clicks while updating. |

### P3 – Low (Database Indexes & Cleanup)
- Unused imports across backend (`Form`, `shutil`, `sys`, `FastAPI`, `requests`, `tool`) and frontend (`HiOutlineUser`, `pendingAction`).
- Missing indexes on `products.brand`, `products.category`, `products.status`, `cart.user_id`, `reviews.product_id`, and `UniqueConstraint("user_id", "product_id")` on `cart`.

---

## 4. Tool-by-Tool Audit Summary

1. `filter_products` (`ziya/tools/filter_products_tool.py` $\rightarrow$ `GET /filter_products/`): Missing `search` keyword filter; `0` boundary bug; case-sensitive exact filters; no timeout/error handling; docstring omits `product_id`.
2. `one_product_details` (`ziya/tools/one_product_tool.py` $\rightarrow$ `GET /get_one_product/{product_id}`): Requires `product_id` without guiding search-first when user names a product; no timeout/error handling; mixed `stock_quantity` type.
3. `manage_cart_items` (`ziya/tools/manage_cart.py` $\rightarrow$ `POST /cart`, `POST /cart_update`): Returns `None` on actions other than `add`/`update`; relies on broken global `ACCESS_TOKEN`; no timeout/error handling; lacks `cart_item_id` return on add and doesn't validate stock/quantity.
4. `show_orders` (`ziya/tools/view_cart_tool.py` $\rightarrow$ `GET /get_cart`): Misnamed (no orders exist); backend misses `quantity`, miscalculates total, and crashes on missing products; relies on broken global `ACCESS_TOKEN`.
5. `get_all_categories` (`ziya/tools/category_tool.py` $\rightarrow$ `GET /categories`): Missing from CLI agent; no timeout/error handling; includes inactive products.
6. `get_all_brands` (`ziya/tools/brands_tool.py` $\rightarrow$ `GET /brands`): Missing from CLI agent; no timeout/error handling; includes inactive products.
7. `login` (`ziya/tools/auth_tool.py` $\rightarrow$ `POST /login`): CLI-only; mutates global `ACCESS_TOKEN`; returns raw token to LLM; `KeyError` on bad credentials; contradicts web-only prompt.
8. `all_products_details` (`ziya/tools/all_products_tool.py`): Dead/broken (`print` side effect, missing docstring).
9. *(Missing)* `get_product_reviews` (`POST /get_reviews`): Backend endpoint exists without an agent tool.

---

## 5. Remaining Risks (External / Operational)

- **Production DB Credential Rotation:** Because `origin/main` previously committed Clever Cloud MySQL credentials in `alembic.ini`, rotating that database password in Clever Cloud and Render environment variables is required outside the codebase.
- **Render Ephemeral Memory:** `InMemorySaver` stores checkpoints in process RAM; Render free/single-instance restarts or multi-worker deployments will reset/split conversations unless backed by persistent storage (e.g., database/Redis checkpointer).
- **Automated Tests Prior to Fixes:** Currently `0` automated tests exist in the repository; Phase E adds a full isolated `unittest` suite using SQLite + mocked LLM/HTTP without touching production data.
