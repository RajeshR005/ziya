# Ziya – Automated Test Report

**Test Date:** 2026-12-01  
**Test Environment:** Python 3.12.13 (`unittest`), FastAPI `TestClient`, isolated temporary SQLite DB, mocked `ChatGroq` / `requests` adapters (zero writes to production MySQL or live Groq quota).  
**Frontend Verification:** `oxlint` (`npm run lint`) and `vite build` (`npm run build`).

---

## Summary

- **Python Test Suite (`.\.venv\Scripts\python.exe -m unittest discover -s tests -v`):** **23 / 23 test methods PASSED** in `7.175s` (covering all 35 functional, security, and reliability scenarios below).
- **Frontend Lint (`npm run lint`):** **0 errors**, 1 pre-existing warning (`react/only-export-components` in `frontend/src/hooks/useAuth.jsx`).
- **Frontend Build (`npm run build`):** **PASSED** (`189 modules transformed`, built in `538ms`).
- **Not Executed Automatically:** Live end-to-end tests against remote Groq LLM inference or a live MySQL instance (deferred to manual interview demo check in `DEMO_GUIDE.md`).

---

## Scenario-by-Scenario Matrix (Scenarios 1–35)

| Test ID | Scenario | Verification Method | Actual Result | Status | Relevant File(s) |
|---|---|---|---|---|---|
| **01** | Show me Samsung smartphones | Tool + FastAPI + SQLite (`filter_products`) | Returned Samsung Smartphone records with `product_id` | **PASS** | `app/api/filter_products.py`, `ziya/tools/filter_products_tool.py` |
| **02** | Show me gaming laptops | Tool + FastAPI + SQLite (`category="Laptop", search="gaming"`) | Returned gaming laptop(s) matching keyword & category | **PASS** | `app/api/filter_products.py`, `ziya/prompts.py` |
| **03** | Show me products under ₹30,000 | Tool + FastAPI + SQLite (`max_price=30000`) | Returned only products with `price <= 30000` | **PASS** | `app/api/filter_products.py` |
| **04** | Show me products above 4.5 rating | Tool + FastAPI + SQLite (`min_rating=4.5`) | Returned only products with `rating >= 4.5` | **PASS** | `app/api/filter_products.py` |
| **05** | Samsung phones under ₹30,000, rating > 4 | Tool + FastAPI + SQLite (combined filters + `0` bounds) | Returned matching Samsung Smartphone; `min_price=0`/`max_price=0` verified | **PASS** | `app/api/filter_products.py` |
| **06** | Products from particular category & brand | Tool + FastAPI + SQLite (`get_all_categories`, `get_all_brands`, `filter_products`) | Active categories & brands listed; inactive excluded | **PASS** | `app/api/category_api.py`, `app/api/brands_api.py` |
| **07** | Show me a product's details | Tool + FastAPI + SQLite (`one_product_details`) | Returned product details, numeric stock, rating, reviews | **PASS** | `app/api/one_product.py`, `ziya/tools/one_product_tool.py` |
| **08** | Show me the second product's details | Tool + SQLite using 2nd `product_id` from search list | Returned exact 2nd product (`Samsung Galaxy S24`) | **PASS** | `ziya/prompts.py`, `ziya/tools/one_product_tool.py` |
| **09** | Compare two products | Tool + SQLite (`one_product_details` + `get_product_reviews`) | Retrieved specs & reviews for both products cleanly | **PASS** | `ziya/tools/reviews_tool.py`, `app/api/get_reviews.py` |
| **10** | Show product reviews | Tool + FastAPI + SQLite (`get_one_product` & `/get_reviews`) | Returned active product reviews; skipped inactive | **PASS** | `app/api/get_reviews.py`, `ziya/tools/reviews_tool.py` |
| **11** | Follow-up question about selected product | `/chat` multi-turn with shared `thread_id` (mocked agent) | Preserved thread continuity & passed history config | **PASS** | `app/api/chat.py`, `ziya/prompts.py` |
| **12** | Add a product to cart | Tool + FastAPI + SQLite (`POST /ziya/cart`) | Created cart row, returned `201` + `cart_item_id` | **PASS** | `app/api/add_cart.py`, `ziya/tools/manage_cart.py` |
| **13** | Add multiple quantities | Tool + FastAPI + SQLite (`quantity=2`) | Stored `quantity=2`, returned `total_items=2` | **PASS** | `app/api/add_cart.py`, `app/api/show_orders.py` |
| **14** | Increase quantity | Tool + FastAPI + SQLite (`POST /ziya/cart_update`) | Updated `quantity` to `3`/`4` and recalculated total | **PASS** | `app/api/cart_update.py`, `ziya/tools/manage_cart.py` |
| **15** | Decrease quantity | Tool + FastAPI + SQLite (`POST /ziya/cart_update`) | Updated `quantity` down and recalculated total | **PASS** | `app/api/cart_update.py` |
| **16** | Remove an item | Tool (`action="remove"`) + FastAPI (`quantity=0`) | Deleted item cleanly; cart empty afterward | **PASS** | `ziya/tools/manage_cart.py`, `app/api/cart_update.py` |
| **17** | Display cart | Tool (`show_cart`) + FastAPI (`GET /ziya/get_cart`) | Returned `cart_item_id`, `product_id`, `quantity`, `line_total`, `total_cart_value` | **PASS** | `app/api/show_orders.py`, `ziya/tools/view_cart_tool.py` |
| **18** | Calculate correct total | FastAPI + SQLite (`2 * 18999 + 89999 = 127997`) | Exact `price * quantity` sum returned | **PASS** | `app/api/show_orders.py` |
| **19** | Attempt to add unavailable / OOS product | Tool + FastAPI (`stock_quantity=0` & inactive product) | Rejected with `400` / `404` error payload | **PASS** | `app/api/add_cart.py` |
| **20** | Attempt invalid quantities | Tool + FastAPI (`0`, `-2`, `> stock`) | Rejected with `400` error payload | **PASS** | `app/api/add_cart.py`, `app/api/cart_update.py` |
| **21** | Unauthenticated cart access | FastAPI `GET /ziya/get_cart` without Bearer token | Rejected with `401 Unauthorized`; tool short-circuits | **PASS** | `app/deps.py`, `ziya/tools/http_client.py` |
| **22** | Authenticated cart access | FastAPI `GET /ziya/get_cart` with valid JWT | Returned `200 OK` with user's cart | **PASS** | `app/deps.py`, `app/api/login.py` |
| **23** | Invalid JWT | FastAPI `GET /ziya/get_cart` with malformed JWT | Rejected with `401 Unauthorized` | **PASS** | `app/deps.py` |
| **24** | Expired JWT | FastAPI `GET /ziya/get_cart` and `/chat` with expired JWT | Rejected with `401 Unauthorized` | **PASS** | `app/deps.py`, `app/api/chat.py` |
| **25** | User A must not access User B's cart | Multi-user API + concurrent `/chat` `ContextVar` test | User B saw empty cart; concurrent tokens stayed isolated | **PASS** | `app/api/show_orders.py`, `ziya/tools/auth_tool.py` |
| **26** | User A must not access User B's thread | `/chat` thread ownership enforcement test | User B and anonymous rejected with `403 Forbidden` | **PASS** | `app/api/chat.py` |
| **27** | Ambiguous product reference | Prompt rule verification + mocked `/chat` turn | Prompt enforces clarifying question on ambiguity | **PASS** *(prompt-verified)* | `ziya/prompts.py` |
| **28** | Follow-up message | Multi-turn `/chat` on same `thread_id` | Thread ownership preserved from anon -> auth user | **PASS** | `app/api/chat.py` |
| **29** | Missing tool parameter | `manage_cart_items.invoke({"action": "add"})` | Returned structured error dictionary without crashing | **PASS** | `ziya/tools/manage_cart.py` |
| **30** | Empty tool results | `filter_products` with `[]` backend response | Returned structured empty message (`{"products": [], ...}`) | **PASS** | `ziya/tools/filter_products_tool.py` |
| **31** | Backend API returns 404 | `one_product_details` mocked 404 response | Returned `{"error": True, "status_code": 404, ...}` | **PASS** | `ziya/tools/http_client.py` |
| **32** | Backend API returns 500 | `get_all_categories` mocked 500 response | Returned `{"error": True, "status_code": 500, ...}` | **PASS** | `ziya/tools/http_client.py` |
| **33** | LLM provider timeout | `/chat` mocked `TimeoutError` | Returned sanitized `503` without leaking traceback | **PASS** | `app/api/chat.py` |
| **34** | Repeated user request | Repeated `/chat` request & rate limit check | Handled cleanly up to rate limit (`429` above threshold) | **PASS** | `app/api/chat.py` |
| **35** | Unsupported question | Prompt refusal check + mocked `/chat` refusal | System prompt refuses non-shopping topics without answering | **PASS** *(mocked LLM)* | `ziya/prompts.py`, `app/api/chat.py` |

---

## Additional Security & Edge-Case Tests Passing
- Inactive (`status=0`) and deleted users rejected with `401` on login and protected endpoints (`test_inactive_and_deleted_users_rejected`).
- Duplicate email registration returns `409 Conflict`; non-digit phone returns `400` (`test_registration_validation_and_duplicate_conflict`).
- Cart containing deleted/inactive products returns `un_available_products` cleanly with `200 OK` instead of crashing with `500` (`test_12_to_20_cart_crud_totals_and_validation`).
- Non-idempotent `POST` cart mutations are never retried on timeout (`test_30_31_32_33_tool_error_handling_and_retries`).
- `login` CLI tool never leaks raw JWT string in tool output (`test_reviews_all_products_and_login_tool_safety`).
