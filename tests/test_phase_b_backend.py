import unittest
from datetime import date

from fastapi.testclient import TestClient

from tests.db_helper import create_test_session_factory, override_app_db
from app.models import Cart, Product, Review, User
from app.utils import hash_password
from main import app


class TestPhaseBBackend(unittest.TestCase):
    def setUp(self):
        self.engine, self.SessionLocal = create_test_session_factory()
        override_app_db(self.SessionLocal)
        self.client = TestClient(app)

        db = self.SessionLocal()
        try:
            self.user = User(
                first_name="Raj",
                last_name="Buyer",
                date_of_birth=date(1998, 2, 2),
                email="raj@example.com",
                password=hash_password("BuyerPass1"),
                phone_number="9876500001",
                status=1,
            )
            db.add(self.user)
            db.flush()

            self.p_samsung = Product(
                product_name="Samsung Galaxy M35 5G",
                brand="Samsung",
                category="Smartphone",
                description="6.6-inch AMOLED display, 6000mAh battery",
                price=18999.0,
                stock_quantity=5,
                average_rating=4.6,
                status=1,
            )
            self.p_gaming = Product(
                product_name="ASUS ROG Strix G16",
                brand="Asus",
                category="Laptop",
                description="Gaming laptop with Intel Core i7 and RTX 4060",
                price=134999.0,
                stock_quantity=3,
                average_rating=4.7,
                status=1,
            )
            self.p_ultrabook = Product(
                product_name="ASUS Zenbook 14 OLED",
                brand="Asus",
                category="Laptop",
                description="Lightweight ultrabook with OLED display",
                price=89999.0,
                stock_quantity=4,
                average_rating=4.2,
                status=1,
            )
            self.p_oos = Product(
                product_name="Boat Rockerz 450",
                brand="Boat",
                category="Headphones",
                description="Wireless headphones with deep bass",
                price=1499.0,
                stock_quantity=0,
                average_rating=4.0,
                status=1,
            )
            self.p_inactive = Product(
                product_name="Discontinued Phone",
                brand="GhostBrand",
                category="Pager",
                description="Old inactive device",
                price=999.0,
                stock_quantity=10,
                average_rating=4.9,
                status=0,
            )
            db.add_all([self.p_samsung, self.p_gaming, self.p_ultrabook, self.p_oos, self.p_inactive])
            db.flush()

            db.add_all([
                Review(
                    product_id=self.p_samsung.id,
                    user_id=self.user.id,
                    rating=4.6,
                    review_text="Great battery life.",
                ),
                Review(
                    product_id=self.p_inactive.id,
                    user_id=self.user.id,
                    rating=5.0,
                    review_text="Should not leak for inactive product.",
                ),
            ])
            db.commit()
            for obj in (self.user, self.p_samsung, self.p_gaming, self.p_ultrabook, self.p_oos, self.p_inactive):
                db.refresh(obj)
        finally:
            db.close()

        login_resp = self.client.post(
            "/ziya/login",
            data={"username": "raj@example.com", "password": "BuyerPass1"},
        )
        self.assertEqual(login_resp.status_code, 200)
        self.headers = {"Authorization": f"Bearer {login_resp.json()['access_token']}"}

    def tearDown(self):
        app.dependency_overrides.clear()
        self.engine.dispose()

    def test_01_to_06_product_discovery_and_boundary_filters(self):
        # 1. Samsung smartphones
        r1 = self.client.get("/ziya/filter_products/", params={"brand": "samsung", "category": "smartphone"})
        self.assertEqual(r1.status_code, 200)
        self.assertEqual([p["product_name"] for p in r1.json()], ["Samsung Galaxy M35 5G"])

        # 2. Gaming laptops via keyword search
        r2 = self.client.get("/ziya/filter_products/", params={"search": "gaming laptop"})
        self.assertEqual(r2.status_code, 200)
        self.assertEqual([p["product_name"] for p in r2.json()], ["ASUS ROG Strix G16"])

        # 3 & 4 & 5. Price <= 30000 and min_rating >= 4.5
        r5 = self.client.get(
            "/ziya/filter_products/",
            params={"brand": "Samsung", "category": "Smartphone", "max_price": 30000, "min_rating": 4.5},
        )
        self.assertEqual(r5.status_code, 200)
        self.assertEqual(len(r5.json()), 1)

        # Boundary: min_price=0, max_price=2000 should include 1499 and respect 0 lower bound
        r_zero_min = self.client.get("/ziya/filter_products/", params={"min_price": 0, "max_price": 2000})
        self.assertEqual(r_zero_min.status_code, 200)
        self.assertEqual([p["product_name"] for p in r_zero_min.json()], ["Boat Rockerz 450"])

        # Boundary: max_price=0 should return 0 items (not ignore 0!)
        r_zero_max = self.client.get("/ziya/filter_products/", params={"min_price": 0, "max_price": 0})
        self.assertEqual(r_zero_max.status_code, 200)
        self.assertEqual(r_zero_max.json(), [])

        # Invalid range -> 400
        r_bad = self.client.get("/ziya/filter_products/", params={"min_price": 5000, "max_price": 1000})
        self.assertEqual(r_bad.status_code, 400)

    def test_categories_brands_all_and_top_rated_exclude_inactive(self):
        cats = self.client.get("/ziya/categories").json()
        self.assertNotIn("Pager", cats)
        self.assertIn("Smartphone", cats)

        brands = self.client.get("/ziya/brands").json()
        self.assertNotIn("GhostBrand", brands)
        self.assertIn("Samsung", brands)

        all_prods = self.client.get("/ziya/get_all_products").json()
        self.assertTrue(all("product_id" in p for p in all_prods))
        self.assertFalse(any(p["product_name"] == "Discontinued Phone" for p in all_prods))

        top = self.client.get("/ziya/top_rated").json()
        self.assertTrue(all("product_id" in p for p in top))
        self.assertFalse(any(p["product_name"] == "Discontinued Phone" for p in top))

    def test_07_and_10_product_details_and_reviews(self):
        ok = self.client.get(f"/ziya/get_one_product/{self.p_samsung.id}")
        self.assertEqual(ok.status_code, 200)
        body = ok.json()
        self.assertEqual(body["product_id"], self.p_samsung.id)
        self.assertEqual(body["stock_quantity"], 5)
        self.assertTrue(body["in_stock"])
        self.assertEqual(len(body["user_reviews"]), 1)

        # Out of stock keeps numeric stock_quantity=0
        oos = self.client.get(f"/ziya/get_one_product/{self.p_oos.id}")
        self.assertEqual(oos.status_code, 200)
        self.assertEqual(oos.json()["stock_quantity"], 0)
        self.assertFalse(oos.json()["in_stock"])

        # Inactive product -> 404
        missing = self.client.get(f"/ziya/get_one_product/{self.p_inactive.id}")
        self.assertEqual(missing.status_code, 404)

        # get_reviews skips inactive product reviews
        revs = self.client.post("/ziya/get_reviews", json=[self.p_samsung.id, self.p_inactive.id])
        self.assertEqual(revs.status_code, 200)
        self.assertEqual(len(revs.json()), 1)
        self.assertEqual(revs.json()[0]["product_id"], self.p_samsung.id)

    def test_12_to_20_cart_crud_totals_and_validation(self):
        # Add 2 units of Samsung
        add1 = self.client.post(f"/ziya/cart?product_id={self.p_samsung.id}&quantity=2", headers=self.headers)
        self.assertEqual(add1.status_code, 201)
        cart_item_id = add1.json()["cart_item_id"]

        # Duplicate add -> 409
        dup = self.client.post(f"/ziya/cart?product_id={self.p_samsung.id}&quantity=1", headers=self.headers)
        self.assertEqual(dup.status_code, 409)

        # Add 1 unit of Zenbook
        add2 = self.client.post(f"/ziya/cart?product_id={self.p_ultrabook.id}&quantity=1", headers=self.headers)
        self.assertEqual(add2.status_code, 201)

        # View cart: verify quantities and 2*18999 + 89999 = 127997
        cart = self.client.get("/ziya/get_cart", headers=self.headers).json()
        self.assertEqual(cart["total_items"], 3)
        self.assertEqual(cart["total_cart_value"], 2 * 18999.0 + 89999.0)
        samsung_row = next(item for item in cart["products"] if item["product_id"] == self.p_samsung.id)
        self.assertEqual(samsung_row["quantity"], 2)
        self.assertEqual(samsung_row["line_total"], 2 * 18999.0)

        # Increase quantity to 4
        upd_inc = self.client.post(f"/ziya/cart_update?cart_item_id={cart_item_id}&quantity=4", headers=self.headers)
        self.assertEqual(upd_inc.status_code, 200)
        cart_after_inc = self.client.get("/ziya/get_cart", headers=self.headers).json()
        self.assertEqual(cart_after_inc["total_cart_value"], 4 * 18999.0 + 89999.0)

        # Decrease quantity to 1
        upd_dec = self.client.post(f"/ziya/cart_update?cart_item_id={cart_item_id}&quantity=1", headers=self.headers)
        self.assertEqual(upd_dec.status_code, 200)

        # Out-of-stock product -> 400
        add_oos = self.client.post(f"/ziya/cart?product_id={self.p_oos.id}&quantity=1", headers=self.headers)
        self.assertEqual(add_oos.status_code, 400)

        # Invalid quantities: 0, negative, > stock
        self.assertEqual(
            self.client.post(f"/ziya/cart?product_id={self.p_gaming.id}&quantity=0", headers=self.headers).status_code,
            400,
        )
        self.assertEqual(
            self.client.post(f"/ziya/cart?product_id={self.p_gaming.id}&quantity=-2", headers=self.headers).status_code,
            400,
        )
        self.assertEqual(
            self.client.post(f"/ziya/cart?product_id={self.p_gaming.id}&quantity=99", headers=self.headers).status_code,
            400,
        )
        self.assertEqual(
            self.client.post(f"/ziya/cart_update?cart_item_id={cart_item_id}&quantity=-1", headers=self.headers).status_code,
            400,
        )
        self.assertEqual(
            self.client.post(f"/ziya/cart_update?cart_item_id={cart_item_id}&quantity=99", headers=self.headers).status_code,
            400,
        )

        # Remove item with quantity=0
        rem = self.client.post(f"/ziya/cart_update?cart_item_id={cart_item_id}&quantity=0", headers=self.headers)
        self.assertEqual(rem.status_code, 200)

        # Missing / deleted / inactive product already in cart does not crash get_cart (no 500!)
        db = self.SessionLocal()
        try:
            db.add(Cart(user_id=self.user.id, product_id=self.p_inactive.id, quantity=1))
            db.add(Cart(user_id=self.user.id, product_id=999999, quantity=1))
            db.commit()
        finally:
            db.close()

        cart_safe = self.client.get("/ziya/get_cart", headers=self.headers)
        self.assertEqual(cart_safe.status_code, 200)
        self.assertEqual(len(cart_safe.json()["un_available_products"]), 2)


if __name__ == "__main__":
    unittest.main()
