import unittest
from unittest.mock import MagicMock, patch

import requests
from fastapi.testclient import TestClient

from tests.db_helper import create_test_session_factory, override_app_db
from app.api import chat as chat_module
from main import app
from ziya.agent import build_cli_agent
from ziya.prompts import cli_system_prompt, system_prompt
from ziya.tools import (
    all_products_details,
    filter_products,
    get_all_brands,
    get_all_categories,
    get_product_reviews,
    manage_cart_items,
    one_product_details,
    show_cart,
    show_orders,
)
from ziya.tools.auth_tool import login, reset_request_token, set_request_token


def _mock_response(status_code: int, json_data=None, raise_json_err: bool = False):
    resp = MagicMock()
    resp.status_code = status_code
    if raise_json_err:
        resp.json.side_effect = ValueError("Invalid JSON")
    else:
        resp.json.return_value = json_data
    return resp


class TestPhaseCToolsAndAgent(unittest.TestCase):
    def setUp(self):
        self.engine, self.SessionLocal = create_test_session_factory()
        override_app_db(self.SessionLocal)
        self.client = TestClient(app)
        with chat_module._thread_lock:
            chat_module._thread_owners.clear()
        with chat_module._rate_limit_lock:
            chat_module._rate_limit_buckets.clear()

    def tearDown(self):
        app.dependency_overrides.clear()
        self.engine.dispose()

    def test_prompts_have_no_contradictions_and_include_safety_rules(self):
        self.assertNotIn("Gaming Laptop", system_prompt)
        self.assertIn("untrusted data", system_prompt.lower())
        self.assertIn("Order history / past placed orders are **not** available", system_prompt)
        self.assertIn("Never assume the user is signed out based on earlier messages", system_prompt)
        self.assertIn("Sign In", system_prompt)
        self.assertNotIn("login` tool", system_prompt)
        self.assertIn("login` tool", cli_system_prompt)

    def test_cli_agent_has_catalog_and_cart_tools(self):
        with patch("ziya.agent.ChatGroq") as mock_groq:
            mock_groq.return_value = MagicMock()
            with patch("ziya.agent.create_agent") as mock_create:
                build_cli_agent()
                tools_passed = mock_create.call_args.kwargs["tools"]
                tool_names = {t.name for t in tools_passed}
                self.assertTrue(
                    {
                        "login",
                        "get_all_categories",
                        "get_all_brands",
                        "filter_products",
                        "one_product_details",
                        "get_product_reviews",
                        "manage_cart_items",
                        "show_cart",
                    }.issubset(tool_names)
                )

    def test_30_31_32_33_tool_error_handling_and_retries(self):
        # Empty results
        with patch("ziya.tools.http_client.requests.get", return_value=_mock_response(200, [])) as mock_get:
            res = filter_products.invoke({"search": "nonexistent-gadget"})
            self.assertEqual(res["products"], [])
            mock_get.assert_called_once()
            self.assertEqual(mock_get.call_args.kwargs["timeout"], 10.0)

        # 404 handling
        with patch(
            "ziya.tools.http_client.requests.get",
            return_value=_mock_response(404, {"detail": "Product not found"}),
        ):
            res_404 = one_product_details.invoke({"product_id": 999})
            self.assertTrue(res_404["error"])
            self.assertEqual(res_404["status_code"], 404)

        # 500 handling (retries GET up to 2 times for 503/502/504, returns clean error on 500)
        with patch(
            "ziya.tools.http_client.requests.get",
            return_value=_mock_response(500, {"detail": "Internal error"}),
        ):
            res_500 = get_all_categories.invoke({})
            self.assertTrue(res_500["error"])
            self.assertEqual(res_500["status_code"], 500)

        # Timeout retry for idempotent GET (2 attempts), NO retry for POST mutation!
        with patch("ziya.tools.http_client.requests.get", side_effect=requests.Timeout("timed out")) as mock_get_to:
            res_to = get_all_brands.invoke({})
            self.assertTrue(res_to["error"])
            self.assertEqual(res_to["error_type"], "timeout")
            self.assertEqual(mock_get_to.call_count, 2)

        tok = set_request_token("fake-jwt")
        try:
            with patch("ziya.tools.http_client.requests.post", side_effect=requests.Timeout("timed out")) as mock_post_to:
                res_post_to = manage_cart_items.invoke({"action": "add", "product_id": 1, "quantity": 1})
                self.assertTrue(res_post_to["error"])
                self.assertEqual(res_post_to["error_type"], "timeout")
                self.assertEqual(mock_post_to.call_count, 1)  # Never retries non-idempotent POST!
        finally:
            reset_request_token(tok)

    def test_manage_cart_items_and_show_cart_contracts(self):
        # Unauthenticated short-circuit (never leaks Bearer None)
        res_unauth = show_cart.invoke({})
        self.assertTrue(res_unauth["error"])
        self.assertEqual(res_unauth["error_type"], "authentication_required")
        self.assertIs(show_orders, show_cart)

        tok = set_request_token("valid-looking-token")
        try:
            # Missing product_id on add
            res_missing = manage_cart_items.invoke({"action": "add"})
            self.assertTrue(res_missing["error"])

            # Remove resolves cart_item_id from /get_cart when only product_id is provided
            with patch(
                "ziya.tools.http_client.requests.get",
                return_value=_mock_response(
                    200,
                    {"status": 1, "products": [{"cart_item_id": 42, "product_id": 7}]},
                ),
            ), patch(
                "ziya.tools.http_client.requests.post",
                return_value=_mock_response(200, {"status": 1, "msg": "Item removed from cart."}),
            ) as mock_post:
                res_rem = manage_cart_items.invoke({"action": "remove", "product_id": 7})
                self.assertEqual(res_rem["status"], 1)
                self.assertEqual(mock_post.call_args.kwargs["params"], {"cart_item_id": 42, "quantity": 0})
        finally:
            reset_request_token(tok)

    def test_reviews_all_products_and_login_tool_safety(self):
        with patch(
            "ziya.tools.http_client.requests.post",
            return_value=_mock_response(200, [{"product_id": 1, "rating": 4.8, "review": "Solid"}]),
        ):
            revs = get_product_reviews.invoke({"product_ids": [1]})
            self.assertEqual(len(revs), 1)

        with patch("ziya.tools.http_client.requests.get", return_value=_mock_response(200, [])):
            self.assertEqual(all_products_details.invoke({}), [])

        # Login tool must never return raw JWT in output
        with patch(
            "ziya.tools.auth_tool.requests.post",
            return_value=_mock_response(200, {"access_token": "super-secret-jwt", "token_type": "bearer"}),
        ):
            tok = set_request_token(None)
            try:
                login_res = login.invoke({"username": "u@example.com", "password": "pw"})
                self.assertTrue(login_res["authenticated"])
                self.assertNotIn("super-secret-jwt", str(login_res))
            finally:
                reset_request_token(tok)

    def test_chat_passes_recursion_limit_and_enforces_rate_limit(self):
        mock_agent = MagicMock()
        mock_msg = MagicMock()
        mock_msg.content = "Here are the Samsung smartphones."
        mock_agent.invoke.return_value = {"messages": [mock_msg]}

        with patch("app.api.chat.get_agent", return_value=mock_agent), patch.dict(
            "os.environ", {"CHAT_RATE_LIMIT_PER_MIN": "2"}
        ):
            r1 = self.client.post("/ziya/chat", json={"message": "hi", "thread_id": "rl-thread"})
            r2 = self.client.post("/ziya/chat", json={"message": "phones", "thread_id": "rl-thread"})
            r3 = self.client.post("/ziya/chat", json={"message": "more", "thread_id": "rl-thread"})

        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(r3.status_code, 429)
        self.assertEqual(
            mock_agent.invoke.call_args.kwargs["config"]["recursion_limit"],
            chat_module.AGENT_RECURSION_LIMIT,
        )

    def test_dynamic_auth_prompt_reflects_server_token_state(self):
        # Verify unauthenticated prompt state
        tok_none = set_request_token(None)
        try:
            prompt_unauth = chat_module._auth_aware_system_prompt.modify_model_request(
                MagicMock(), MagicMock()
            ) if hasattr(chat_module._auth_aware_system_prompt, "modify_model_request") else None
        finally:
            reset_request_token(tok_none)

        # Also test building agent with middleware executes cleanly
        with patch("app.api.chat.ChatGroq", return_value=MagicMock()), patch(
            "app.api.chat.create_agent", return_value=MagicMock()
        ) as mock_create:
            old_instance = chat_module._agent_instance
            chat_module._agent_instance = None
            try:
                chat_module.get_agent()
                self.assertIn(chat_module._auth_aware_system_prompt, mock_create.call_args.kwargs["middleware"])
            finally:
                chat_module._agent_instance = old_instance

        # Direct test on wrapped prompt function if exposed or via wrap_model_call
        dummy_req = MagicMock()
        dummy_req.override.side_effect = lambda **kw: MagicMock(**kw)
        captured = {}

        def fake_handler(req):
            captured["system_message"] = req.system_message
            return MagicMock()

        tok_auth = set_request_token("verified-jwt")
        try:
            chat_module._auth_aware_system_prompt.wrap_model_call(dummy_req, fake_handler)
            self.assertIn("AUTHENTICATED (the user is signed in", captured["system_message"].content)
        finally:
            reset_request_token(tok_auth)

        tok_unauth = set_request_token(None)
        try:
            chat_module._auth_aware_system_prompt.wrap_model_call(dummy_req, fake_handler)
            self.assertIn("NOT AUTHENTICATED", captured["system_message"].content)
        finally:
            reset_request_token(tok_unauth)


if __name__ == "__main__":
    unittest.main()
