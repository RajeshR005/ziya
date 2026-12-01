import threading
import time
import unittest
from datetime import date, timedelta
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from tests.db_helper import create_test_session_factory, override_app_db
from app.api import chat as chat_module
from app.deps import create_jwt_token
from app.models import Product, User
from app.utils import hash_password
from main import app
from ziya.tools.auth_tool import auth_headers, get_request_token


class TestPhaseASecurity(unittest.TestCase):
    def setUp(self):
        self.engine, self.SessionLocal = create_test_session_factory()
        override_app_db(self.SessionLocal)
        self.client = TestClient(app)

        # Reset in-memory thread ownership state per test
        with chat_module._thread_lock:
            chat_module._thread_owners.clear()

        db = self.SessionLocal()
        try:
            self.user_a = User(
                first_name="Alice",
                last_name="Tester",
                date_of_birth=date(1998, 1, 1),
                email="alice@example.com",
                password=hash_password("Secret123"),
                phone_number="9876543210",
                status=1,
            )
            self.user_b = User(
                first_name="Bob",
                last_name="Tester",
                date_of_birth=date(1997, 5, 5),
                email="bob@example.com",
                password=hash_password("Secret456"),
                phone_number="9876543211",
                status=1,
            )
            self.inactive_user = User(
                first_name="Inactive",
                last_name="User",
                date_of_birth=date(1995, 3, 3),
                email="inactive@example.com",
                password=hash_password("Secret789"),
                phone_number="9876543212",
                status=0,
            )
            self.product = Product(
                product_name="Samsung Galaxy M35",
                brand="Samsung",
                category="Smartphone",
                description="5G smartphone",
                price=18999.0,
                stock_quantity=10,
                average_rating=4.5,
                status=1,
            )
            db.add_all([self.user_a, self.user_b, self.inactive_user, self.product])
            db.commit()
            db.refresh(self.user_a)
            db.refresh(self.user_b)
            db.refresh(self.inactive_user)
            db.refresh(self.product)
        finally:
            db.close()

    def tearDown(self):
        app.dependency_overrides.clear()
        self.engine.dispose()

    def _login(self, email: str, password: str) -> str:
        resp = self.client.post(
            "/ziya/login",
            data={"username": email, "password": password},
        )
        self.assertEqual(resp.status_code, 200)
        return resp.json()["access_token"]

    def test_21_unauthenticated_cart_access_rejected(self):
        resp = self.client.get("/ziya/get_cart")
        self.assertEqual(resp.status_code, 401)

    def test_22_authenticated_cart_access_allowed(self):
        token = self._login("alice@example.com", "Secret123")
        resp = self.client.get(
            "/ziya/get_cart",
            headers={"Authorization": f"Bearer {token}"},
        )
        self.assertEqual(resp.status_code, 200)

    def test_23_invalid_jwt_rejected(self):
        resp = self.client.get(
            "/ziya/get_cart",
            headers={"Authorization": "Bearer invalid.jwt.token"},
        )
        self.assertEqual(resp.status_code, 401)

    def test_24_expired_jwt_rejected(self):
        expired_token = create_jwt_token(
            {"user_id": self.user_a.id},
            expires_delta=timedelta(seconds=-10),
        )
        resp = self.client.get(
            "/ziya/get_cart",
            headers={"Authorization": f"Bearer {expired_token}"},
        )
        self.assertEqual(resp.status_code, 401)

    def test_inactive_and_deleted_users_rejected(self):
        # Inactive user cannot log in
        login_resp = self.client.post(
            "/ziya/login",
            data={"username": "inactive@example.com", "password": "Secret789"},
        )
        self.assertEqual(login_resp.status_code, 401)

        # Inactive user token rejected on protected endpoint
        inactive_token = create_jwt_token({"user_id": self.inactive_user.id})
        resp = self.client.get(
            "/ziya/get_cart",
            headers={"Authorization": f"Bearer {inactive_token}"},
        )
        self.assertEqual(resp.status_code, 401)

        # Deleted user token rejected cleanly with 401 (not 500)
        deleted_token = create_jwt_token({"user_id": 999999})
        resp_deleted = self.client.get(
            "/ziya/get_cart",
            headers={"Authorization": f"Bearer {deleted_token}"},
        )
        self.assertEqual(resp_deleted.status_code, 401)

        # Legacy user with status=None is allowed to log in and access cart
        db = self.SessionLocal()
        try:
            legacy_user = User(
                first_name="Legacy",
                last_name="Admin",
                date_of_birth=date(1995, 1, 1),
                email="legacy@example.com",
                password=hash_password("LegacyPass1"),
                phone_number="9876543299",
                status=None,
            )
            db.add(legacy_user)
            db.commit()
        finally:
            db.close()

        legacy_login = self.client.post(
            "/ziya/login",
            data={"username": "legacy@example.com", "password": "LegacyPass1"},
        )
        self.assertEqual(legacy_login.status_code, 200)

    def test_registration_validation_and_duplicate_conflict(self):
        # Duplicate email -> 409
        dup = self.client.post(
            "/ziya/user_registration",
            json={
                "first_name": "Alice",
                "last_name": "Dup",
                "date_of_birth": "1998-01-01",
                "email": "ALICE@example.com",
                "password": "Password1",
                "confirm_password": "Password1",
                "phone_number": "9876543210",
            },
        )
        self.assertEqual(dup.status_code, 409)

        # Non-digit 10-char phone -> 400
        bad_phone = self.client.post(
            "/ziya/user_registration",
            json={
                "first_name": "New",
                "last_name": "User",
                "date_of_birth": "1998-01-01",
                "email": "newuser@example.com",
                "password": "Password1",
                "confirm_password": "Password1",
                "phone_number": "abcdefghij",
            },
        )
        self.assertEqual(bad_phone.status_code, 400)

        # Valid registration -> 201
        ok = self.client.post(
            "/ziya/user_registration",
            json={
                "first_name": "New",
                "last_name": "User",
                "date_of_birth": "1998-01-01",
                "email": "newuser@example.com",
                "password": "Password1",
                "confirm_password": "Password1",
                "phone_number": "9123456789",
            },
        )
        self.assertEqual(ok.status_code, 201)

    def test_25_user_a_cannot_access_user_b_cart(self):
        token_a = self._login("alice@example.com", "Secret123")
        token_b = self._login("bob@example.com", "Secret456")

        add_resp = self.client.post(
            f"/ziya/cart?product_id={self.product.id}&quantity=1",
            headers={"Authorization": f"Bearer {token_a}"},
        )
        self.assertIn(add_resp.status_code, (200, 201))

        cart_b = self.client.get(
            "/ziya/get_cart",
            headers={"Authorization": f"Bearer {token_b}"},
        )
        self.assertEqual(cart_b.status_code, 200)
        self.assertEqual(cart_b.json().get("products", []), [])

    def test_26_user_a_cannot_access_user_b_conversation_thread(self):
        token_a = self._login("alice@example.com", "Secret123")
        token_b = self._login("bob@example.com", "Secret456")

        mock_agent = MagicMock()
        mock_msg = MagicMock()
        mock_msg.content = "Hello Alice"
        mock_agent.invoke.return_value = {"messages": [mock_msg]}

        with patch("app.api.chat.get_agent", return_value=mock_agent):
            resp_a = self.client.post(
                "/ziya/chat",
                json={
                    "message": "Hi Ziya",
                    "thread_id": "thread-secret-a",
                    "access_token": token_a,
                },
            )
            self.assertEqual(resp_a.status_code, 200)

            # User B tries same thread_id -> 403
            resp_b = self.client.post(
                "/ziya/chat",
                json={
                    "message": "Show previous messages",
                    "thread_id": "thread-secret-a",
                    "access_token": token_b,
                },
            )
            self.assertEqual(resp_b.status_code, 403)

            # Anonymous user tries same thread_id -> 403
            resp_anon = self.client.post(
                "/ziya/chat",
                json={
                    "message": "Show previous messages",
                    "thread_id": "thread-secret-a",
                },
            )
            self.assertEqual(resp_anon.status_code, 403)

    def test_concurrent_chat_requests_isolate_tokens(self):
        token_a = self._login("alice@example.com", "Secret123")
        token_b = self._login("bob@example.com", "Secret456")

        observed_tokens = {}
        barrier = threading.Barrier(2)

        def fake_invoke(payload, config=None):
            tid = config["configurable"]["thread_id"]
            tok_before = get_request_token()
            barrier.wait(timeout=3)
            time.sleep(0.02)
            tok_after = get_request_token()
            observed_tokens[tid] = (tok_before, tok_after, auth_headers())
            msg = MagicMock()
            msg.content = f"ok-{tid}"
            return {"messages": [msg]}

        mock_agent = MagicMock()
        mock_agent.invoke.side_effect = fake_invoke

        results = {}

        def send_chat(thread_id, token):
            with TestClient(app) as thread_client:
                results[thread_id] = thread_client.post(
                    "/ziya/chat",
                    json={"message": "check cart", "thread_id": thread_id, "access_token": token},
                )

        with patch("app.api.chat.get_agent", return_value=mock_agent):
            t1 = threading.Thread(target=send_chat, args=("t-a", token_a))
            t2 = threading.Thread(target=send_chat, args=("t-b", token_b))
            t1.start()
            t2.start()
            t1.join(timeout=5)
            t2.join(timeout=5)

        self.assertEqual(results["t-a"].status_code, 200)
        self.assertEqual(results["t-b"].status_code, 200)
        self.assertEqual(observed_tokens["t-a"][0], token_a)
        self.assertEqual(observed_tokens["t-a"][1], token_a)
        self.assertEqual(observed_tokens["t-b"][0], token_b)
        self.assertEqual(observed_tokens["t-b"][1], token_b)
        self.assertIsNone(get_request_token())

    def test_chat_sanitizes_internal_errors(self):
        mock_agent = MagicMock()
        mock_agent.invoke.side_effect = RuntimeError("internal-secret-db-detail")
        with patch("app.api.chat.get_agent", return_value=mock_agent):
            resp = self.client.post(
                "/ziya/chat",
                json={"message": "hello", "thread_id": "t-err"},
            )
        self.assertEqual(resp.status_code, 503)
        self.assertNotIn("internal-secret-db-detail", resp.json()["detail"])


if __name__ == "__main__":
    unittest.main()
