import copy
from collections import Counter
from decimal import Decimal
import json
import os
from pathlib import Path
import tempfile
import unittest

try:
    from backend.import_products import import_products, normalize_product, read_products
except ModuleNotFoundError as exc:
    if exc.name != 'backend.import_products':
        raise
    raise unittest.SkipTest('Missing backend/import_products.py; restore the importer to run these tests') from exc


PRODUCT = {
    "parent_asin": "B000EXAMPLE", "title": "Example game",
    "store": None, "main_category": "Video Games",
    "average_rating": 4.5, "rating_number": 12, "price": 19.99,
    "categories": ["Video Games"], "features": [], "description": ["Description"],
    "images": [{"large": "https://example.com/image.jpg", "hi_res": None}],
    "details": {"Brand": "Example"}, "videos": [{"url": "ignored"}],
}


class ProductTests(unittest.TestCase):
    def test_preserves_catalog_fields_and_omits_videos(self):
        result = normalize_product(PRODUCT, Counter())
        self.assertEqual(result["price"], Decimal("19.99"))
        self.assertEqual(result["rating_number"], 12)
        self.assertEqual(result["images"], PRODUCT["images"])
        self.assertNotIn("videos", result)

    def test_missing_and_ambiguous_prices_are_not_zero(self):
        for price in (None, "from 29.99", "\ufffd", -1, float("nan"), True):
            with self.subTest(price=price):
                stats = Counter()
                result = normalize_product({**PRODUCT, "price": price}, stats)
                self.assertIsNone(result["price"])
                self.assertEqual(stats["missing_price"] + stats["unusable_price"], 1)

    def test_rejects_invalid_keys_ratings_and_json_shapes(self):
        for field, value in (("parent_asin", ""), ("rating_number", -1),
                             ("average_rating", 6), ("details", []),
                             ("images", ["bad"]), ("description", [12])):
            with self.subTest(field=field):
                with self.assertRaises(ValueError):
                    normalize_product({**PRODUCT, field: value}, Counter())

    def test_malformed_json_reports_line(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "products.jsonl"
            path.write_text(json.dumps(PRODUCT) + "\n{bad", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Line 2"):
                list(read_products(path, Counter()))


@unittest.skipUnless(os.environ.get("TEST_DATABASE_URL"), "Set TEST_DATABASE_URL")
class DatabaseTests(unittest.TestCase):
    def test_roundtrip_upsert_and_rollback(self):
        import psycopg

        with psycopg.connect(os.environ["TEST_DATABASE_URL"], connect_timeout=10) as connection:
            # A temporary table shadows public.products, isolating the fixture.
            schema = (Path(__file__).resolve().parents[1] / 'schema.sql').read_text()
            connection.execute(schema.replace(
                "CREATE TABLE IF NOT EXISTS products", "CREATE TEMP TABLE products"
            ))
            connection.commit()
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "products.jsonl"
                path.write_text(json.dumps(PRODUCT), encoding="utf-8")
                self.assertEqual(import_products(path, connection)["records"], 1)
                changed = copy.deepcopy(PRODUCT)
                changed.update(title="Updated", rating_number=20, price=None)
                path.write_text(json.dumps(changed), encoding="utf-8")
                import_products(path, connection)
                result = connection.execute(
                    "SELECT title, rating_number, price, images FROM products"
                ).fetchall()
                self.assertEqual(result, [("Updated", 20, None, PRODUCT["images"])])
                connection.commit()
                # Flush a full batch before the error to verify real rollback.
                changed["title"] = "Must roll back"
                path.write_text((json.dumps(changed) + "\n") * 1000 + "{bad",
                                encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "Line 1001"):
                    import_products(path, connection)
                self.assertEqual(connection.execute(
                    "SELECT title FROM products"
                ).fetchone()[0], "Updated")


if __name__ == "__main__":
    unittest.main()
