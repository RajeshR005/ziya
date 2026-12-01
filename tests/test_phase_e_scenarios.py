import unittest
from datetime import date, timedelta
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from tests.db_helper import create_test_session_factory, override_app_db
from app.api import chat as chat_module
from app.deps import create_jwt_token
from app.models import Product, Review, User
from app.utils import hash_password
from main import app
from ziya.tools import (
    filter_products,
    get_all_brands,
    get_all_categories,
    get_product_reviews,
    manage_cart_items,
    one_product_details,
    show_cart,
)
from ziya.tools.auth_tool import reset_request_token, set_request_token


class _TestClientResponseAdapter:
    """Adapt FastAPI TestClient response to requests.Response interface for tool tests."""

    def __init__(self, httpx_resp):
        self.status_code = httpx_resp.status_code
        self._resp = httpx_resp

    def json(self):
        return self._resp.json()


class TestPhaseEEndToEndScenarios(unittest.TestCase):
    def setUp(self):
        self.engine, self.SessionLocal = create_test_session_factory()
        override_app_db(self.SessionLocal)
        self.client = TestClient(app)
        with chat_module._thread_lock:
            chat_module._thread_owners.clear()
        with chat_module._rate_limit_lock:
            chat_module._rate_limit_buckets.clear()

        db = self.SessionLocal()
        try:
            self.user = User(
                first_name="Demo",
                last_name="Shopper",
                date_of_birth=date(1999, 6, 15),
                email="demo@ziya.ai",
                password=hash_password("DemoPass123"),
                phone_number="9876543210",
                status=1,
            )
            db.add(self.user)
            db.flush()

            self.p1 = Product(
                product_name="Samsung Galaxy M35 5G",
                brand="Samsung",
                category="Smartphone",
                description="6.6-inch AMOLED display, 6000mAh battery",
                price=18999.0,
                stock_quantity=10,
                average_rating=4.6,
                status=1,
            )
            self.p2 = Product(
                product_name="Samsung Galaxy S24",
                brand="Samsung",
                category="Smartphone",
                description="Flagship smartphone with Galaxy AI",
                price=74999.0,
                stock_quantity=5,
                average_rating=4.8,
                status=1,
            )
            self.p3 = Product(
                product_name="HP Victus Gaming",
                brand="HP",
                category="Laptop",
                description="RTX-powered gaming laptop",
                price=79999.0,
                stock_quantity=4,
                average_rating=4.4,
                status=1,
            )
            self.p4 = Product(
                product_name="OnePlus Nord CE 4",
                brand="OnePlus",
                category="Smartphone",
                description="120Hz AMOLED display with 100W fast charging",
                price=24999.0,
                stock_quantity=0,
                average_rating=4.3,
                status=1,
            )
            db.add_all([self.p1, self.p2, self.p3, self.p4])
            db.flush()

            db.add_all([
                Review(product_id=self.p1.id, user_id=self.user.id, rating=4.6, review_text="Long battery life."),
                Review(product_id=self.p2.id, user_id=self.user.id, rating=4.8, review_text="Superb flagship camera."),
            ])
            db.commit()
            for item in (self.user, self.p1, self.p2, self.p3, self.p4):
                db.refresh(item)
        finally:
            db.close()

        login_resp = self.client.post(
            "/ziya/login",
            data={"username": "demo@ziya.ai", "password": "DemoPass123"},
        )
        self.token = login_resp.json()["access_token"]

    def tearDown(self):
        app.dependency_overrides.clear()
        self.engine.dispose()

    def _bridge_requests(self):
        def fake_get(url, params=None, headers=None, timeout=None):
            path = "/ziya" + url.split("/ziya", 1)[1]
            return _TestClientResponseAdapter(self.client.get(path, params=params, headers=headers))

        def fake_post(url, params=None, json=None, headers=None, timeout=None):
            path = "/ziya" + url.split("/ziya", 1)[1]
            return _TestClientResponseAdapter(
                self.client.post(path, params=params, json=json, headers=headers)
            )

        return (
            patch("ziya.tools.http_client.requests.get", side_effect=fake_get),
            patch("ziya.tools.http_client.requests.post", side_effect=fake_post),
        )

    def test_01_to_11_tools_integrated_with_fastapi_and_db(self):
        p_get, p_post = self._bridge_requests()
        with p_get, p_post:
            # 1. Samsung smartphones
            r1 = filter_products.invoke({"brand": "Samsung", "category": "Smartphone"})
            self.assertEqual(len(r1), 2)

            # 2. Gaming laptops (category Laptop + search gaming)
            r2 = filter_products.invoke({"category": "Laptop", "search": "gaming"})
            self.assertEqual([x["product_name"] for x in r2], ["HP Victus Gaming"])

            # 3. Under 30,000
            r3 = filter_products.invoke({"max_price": 30000})
            self.assertEqual({x["product_name"] for x in r3}, {"Samsung Galaxy M35 5G", "OnePlus Nord CE 4"})

            # 4. Above 4.5 rating
            r4 = filter_products.invoke({"min_rating": 4.5})
            self.assertEqual({x["product_name"] for x in r4}, {"Samsung Galaxy M35 5G", "Samsung Galaxy S24"})

            # 5. Samsung phones under 30,000 with rating > 4
            r5 = filter_products.invoke(
                {"brand": "Samsung", "category": "Smartphone", "max_price": 30000, "min_rating": 4.0}
            )
            self.assertEqual([x["product_name"] for x in r5], ["Samsung Galaxy M35 5G"])

            # 6. Category & brand discovery + filtering
            self.assertIn("Smartphone", get_all_categories.invoke({}))
            self.assertIn("Samsung", get_all_brands.invoke({}))

            # 7 & 8. First and second product details from r1
            d1 = one_product_details.invoke({"product_id": r1[0]["product_id"]})
            d2 = one_product_details.invoke({"product_id": r1[1]["product_id"]})
            self.assertEqual(d1["product_name"], "Samsung Galaxy M35 5G")
            self.assertEqual(d2["product_name"], "Samsung Galaxy S24")

            # 9 & 10. Reviews for comparison
            revs = get_product_reviews.invoke({"product_ids": [r1[0]["product_id"], r1[1]["product_id"]]})
            self.assertEqual(len(revs), 2)

    def test_12_to_20_cart_tools_integrated_with_fastapi_and_db(self):
        p_get, p_post = self._bridge_requests()
        tok = set_request_token(self.token)
        try:
            with p_get, p_post:
                # 12 & 13. Add 2 units
                add_res = manage_cart_items.invoke({"action": "add", "product_id": self.p1.id, "quantity": 2})
                self.assertEqual(add_res["status"], 1)
                cart_item_id = add_res["cart_item_id"]

                # 14 & 15. Increase to 3, decrease to 2
                inc_res = manage_cart_items.invoke(
                    {"action": "update", "cart_item_id": cart_item_id, "quantity": 3}
                )
                self.assertEqual(inc_res["quantity"], 3)
                dec_res = manage_cart_items.invoke(
                    {"action": "update", "cart_item_id": cart_item_id, "quantity": 2}
                )
                self.assertEqual(dec_res["quantity"], 2)

                # 17 & 18. View cart & verify total = 2 * 18999
                cart_view = show_cart.invoke({})
                self.assertEqual(cart_view["total_items"], 2)
                self.assertEqual(cart_view["total_cart_value"], 37998.0)

                # 19. Unavailable / out-of-stock product
                oos_res = manage_cart_items.invoke({"action": "add", "product_id": self.p4.id, "quantity": 1})
                self.assertTrue(oos_res["error"])
                self.assertEqual(oos_res["status_code"], 400)

                # 20. Invalid quantity
                bad_qty = manage_cart_items.invoke({"action": "add", "product_id": self.p2.id, "quantity": 0})
                self.assertTrue(bad_qty["error"])

                # 16. Remove item
                rem_res = manage_cart_items.invoke({"action": "remove", "cart_item_id": cart_item_id})
                self.assertEqual(rem_res["status"], 1)
                empty_cart = show_cart.invoke({})
                self.assertEqual(empty_cart["products"], [])
        finally:
            reset_request_token(tok)

    def test_27_to_35_chat_agent_reliability_and_auth_failures(self):
        # Expired token sent to /chat -> 401
        expired = create_jwt_token({"user_id": self.user.id}, expires_delta=timedelta(seconds=-5))
        resp_exp = self.client.post(
            "/ziya/chat",
            json={"message": "view my cart", "thread_id": "exp-thread", "access_token": expired},
        )
        self.assertEqual(resp_exp.status_code, 401)

        # Follow-up & repeated requests preserve thread_id and pass message list
        mock_agent = MagicMock()
        m1 = MagicMock(content="1. Samsung Galaxy M35 5G (₹18,999)\n2. Samsung Galaxy S24 (₹74,999)")
        m2 = MagicMock(content="Here are the details for Samsung Galaxy S24...")
        m3 = MagicMock(
            content="I'm Ziya, your AI Shopping Assistant. I can't assist with non-shopping topics."
        )
        mock_agent.invoke.side_effect = [
            {"messages": [m1]},
            {"messages": [m2]},
            {"messages": [m2]},
            {"messages": [m3]},
            TimeoutError("Groq provider timed out"),
        ]

        with patch("app.api.chat.get_agent", return_value=mock_agent):
            # Anonymous browse -> then login on same thread preserves thread ownership
            r1 = self.client.post("/ziya/chat", json={"message": "Show Samsung phones", "thread_id": "demo-t1"})
            self.assertEqual(r1.status_code, 200)

            # Follow-up (28)
            r2 = self.client.post(
                "/ziya/chat",
                json={"message": "Show me the second one's details", "thread_id": "demo-t1", "access_token": self.token},
            )
            self.assertEqual(r2.status_code, 200)

            # Repeated request (34)
            r3 = self.client.post(
                "/ziya/chat",
                json={"message": "Show me the second one's details", "thread_id": "demo-t1", "access_token": self.token},
            )
            self.assertEqual(r3.status_code, 200)

            # Unsupported question (35)
            r4 = self.client.post(
                "/ziya/chat",
                json={"message": "Write a Python quicksort", "thread_id": "demo-t1", "access_token": self.token},
            )
            self.assertEqual(r4.status_code, 200)
            self.assertIn("Ziya", r4.json()["reply"])

            # LLM provider timeout (33) -> clean 503 without internal stack leak
            r5 = self.client.post(
                "/ziya/chat",
                json={"message": "Show laptops", "thread_id": "demo-t1", "access_token": self.token},
            )
            self.assertEqual(r5.status_code, 503)
            self.assertNotIn("Groq provider timed out", r5.json()["detail"])


if __name__ == "__main__":
    unittest.main()
