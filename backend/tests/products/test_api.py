import os
from pathlib import Path
import unittest

from fastapi.testclient import TestClient
import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from backend.app.main import app
from backend.migrate_catalog import migrate_catalog
from backend.app.core.db import get_connection
from backend.app.products.schemas import present_product


class ProductPresentationTests(unittest.TestCase):
    def test_banner_image_prefers_third_then_second_then_first(self):
        """Kiểm tra ảnh nền theo thứ tự gốc, không theo ảnh MAIN.

        Đầu vào: metadata có 0–4 ảnh và ảnh thứ ba có URL không hợp lệ.
        Đầu ra: URL ảnh 3, 2, 1 hoặc None theo ảnh hợp lệ sẵn có.
        """
        images = [{'large': f'https://example.com/{i}', 'variant': 'MAIN' if i == 1 else 'OTHER'}
                  for i in range(1, 5)]
        for count, expected in ((0, None), (1, 1), (2, 2), (3, 3), (4, 3)):
            result = present_product({'parent_asin': 'A', 'title': 'Game', 'images': images[:count]})
            self.assertEqual(result['banner_image_url'], None if expected is None else f'https://example.com/{expected}')
        images[2] = {'large': 'javascript:invalid'}
        result = present_product({'parent_asin': 'A', 'title': 'Game', 'images': images})
        self.assertEqual(result['banner_image_url'], 'https://example.com/2')

    def test_main_image_preferred_and_empty_title_falls_back(self):
        result = present_product({"parent_asin": "A", "title": " ", "images": [
            {"variant": "OTHER", "hi_res": "https://example.com/other"},
            {"variant": "MAIN", "hi_res": None, "large": "https://example.com/main"},
        ]})
        self.assertEqual(result["title"], "A")
        self.assertEqual(result["image_url"], "https://example.com/main")

    def test_missing_image_is_null(self):
        result = present_product({"parent_asin": "A", "title": "Game", "images": []})
        self.assertIsNone(result["image_url"])

    def test_invalid_pagination_is_rejected(self):
        app.dependency_overrides[get_connection] = lambda: None
        try:
            with TestClient(app) as client:
                for query in ("page=0", "page_size=101", "page_size=0", "page=abc"):
                    self.assertEqual(client.get("/api/products?" + query).status_code, 422)
        finally:
            app.dependency_overrides.clear()

    def test_database_error_hides_internal_details(self):
        def unavailable():
            raise psycopg.OperationalError("private database error")

        app.dependency_overrides[get_connection] = unavailable
        try:
            with self.assertLogs("backend.app.core.errors", level="ERROR"):
                with TestClient(app) as client:
                    response = client.get("/api/products")
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json(), {"detail": "Product service unavailable"})
        finally:
            app.dependency_overrides.clear()


@unittest.skipUnless(os.getenv("TEST_DATABASE_URL"), "Set TEST_DATABASE_URL")
class ProductApiDatabaseTests(unittest.TestCase):
    def setUp(self):
        self.connection = psycopg.connect(os.environ["TEST_DATABASE_URL"],
                                          row_factory=dict_row, connect_timeout=5)
        self.addCleanup(self.connection.close)
        schema = (Path(__file__).resolve().parents[2] / "schema.sql").read_text().replace(
            "CREATE TABLE IF NOT EXISTS products", "CREATE TEMP TABLE products"
        )
        self.connection.execute(schema)
        migrate_catalog(self.connection)
        for asin, title, category, price in (
            ("A", "Game 100%", "Video Games", None),
            ("B", "Game 1000", "Video Games", 12.50),
            ("C", "Controller", "Electronics", 20),
        ):
            self.connection.execute(
                "INSERT INTO products VALUES (%s,%s,NULL,%s,4.5,10,%s,%s,%s,%s,%s,%s)",
                (asin, title, category, price, Jsonb([category]), Jsonb([]),
                 Jsonb(["Description"]), Jsonb([]), Jsonb({"Brand": "Example"})),
            )
        self.connection.commit()

        def connection_override():
            try:
                yield self.connection
            finally:
                self.connection.rollback()

        app.dependency_overrides[get_connection] = connection_override
        self.addCleanup(app.dependency_overrides.clear)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def test_pagination_is_stable_and_empty_page_retains_total(self):
        first = self.client.get("/api/products?page_size=2").json()
        second = self.client.get("/api/products?page_size=2&page=2").json()
        self.assertEqual([p["parent_asin"] for p in first["items"]], ["A", "B"])
        self.assertEqual([p["parent_asin"] for p in second["items"]], ["C"])
        self.assertEqual((first["total"], first["total_pages"]), (3, 2))
        empty = self.client.get("/api/products?page=9").json()
        self.assertEqual((empty["items"], empty["total"]), ([], 3))
        self.assertNotIn("description", first["items"][0])
        self.assertIsNone(first["items"][0]["price"])

    def test_filters_literal_wildcards_and_injection(self):
        response = self.client.get("/api/products", params={"q": "game", "category": "Video Games"})
        self.assertEqual(response.json()["total"], 2)
        response = self.client.get("/api/products", params={"q": "100%"})
        self.assertEqual(response.json()["total"], 1)
        response = self.client.get("/api/products", params={"q": "' OR 1=1 --"})
        self.assertEqual(response.json()["total"], 0)

    def test_detail_and_not_found(self):
        response = self.client.get("/api/products/B")
        self.assertEqual(response.status_code, 200)
        product = response.json()
        self.assertEqual(product["price"], "12.5")
        self.assertEqual(product["details"], {"Brand": "Example"})
        self.assertEqual(product["rating_number"], 10)
        self.assertNotIn("videos", product)
        self.assertEqual(self.client.get("/api/products/missing").status_code, 404)

    def test_categories_are_real_sorted_and_distinct(self):
        response = self.client.get("/api/products/categories")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), ["Electronics", "Video Games"])


if __name__ == "__main__":
    unittest.main()
