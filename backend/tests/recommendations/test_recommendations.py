import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.core.db import get_connection
from backend.app.recommendations import service


def bundle(directory):
    (directory / "config.json").write_text(json.dumps({
        "model_name": "LightGCN", "n_users": 2, "n_items": 4, "embedding_dim": 2,
    }))
    np.save(directory / "user_emb.npy", np.array([[1, 0], [0, 1]], dtype=np.float32))
    np.save(directory / "item_emb.npy", np.array([[10, 0], [3, 1], [3, 2], [1, 3]], dtype=np.float32))
    pq.write_table(pa.table({"user_idx": [1, 0], "user_id": ["other", "known"]}), directory / "user_mapping.parquet")
    pq.write_table(pa.table({"item_idx": [2, 0, 3, 1], "parent_asin": ["C", "A", "D", "B"], "asin": ["child-C", "child-A", "child-D", "child-B"]}), directory / "item_mapping.parquet")
    pq.write_table(pa.table({"user_idx": [1, 0], "item_idx": [3, 0]}), directory / "train_interactions.parquet")
    # Deliberately invalid held-out files: serving must never read either split.
    (directory / "test_interactions.parquet").write_text("do not read")
    (directory / "val_interactions.parquet").write_text("do not read")


class RankingTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        bundle(self.directory)

    def test_explicit_mapping_train_exclusion_stable_ties_and_no_split_leakage(self):
        model = service.LightGCN(self.directory)
        self.assertEqual(model.rank("known"), ["B", "C", "D"])
        self.assertEqual(model.rank("other"), ["C", "B", "A"])
        self.assertIsNone(model.rank("new"))
        self.assertEqual(model.seen_parent_asins("known"), ["A"])
        self.assertEqual(model.seen_parent_asins("other"), ["D"])

    def test_bad_dimensions_nonfinite_values_and_duplicate_mappings_are_rejected(self):
        for invalid in (np.zeros((4, 3)), np.full((4, 2), np.nan)):
            np.save(self.directory / "item_emb.npy", invalid)
            with self.assertRaises(ValueError):
                service.LightGCN(self.directory)
        bundle(self.directory)
        pq.write_table(pa.table({"item_idx": [0, 0, 2, 3], "parent_asin": ["A", "B", "C", "D"]}), self.directory / "item_mapping.parquet")
        with self.assertRaises(ValueError):
            service.LightGCN(self.directory)

    def test_train_out_of_range_is_rejected(self):
        pq.write_table(pa.table({"user_idx": [0], "item_idx": [4]}), self.directory / "train_interactions.parquet")
        with self.assertRaises(ValueError):
            service.LightGCN(self.directory)


class RecommendationApiTests(unittest.TestCase):
    def setUp(self):
        app.dependency_overrides[get_connection] = lambda: None
        self.addCleanup(app.dependency_overrides.clear)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def test_validation_and_demo_disabled(self):
        with patch.dict(os.environ, {"RECOMMENDATION_DEMO_ENABLED": "false"}):
            self.assertFalse(self.client.get('/api/recommendations/demo-settings').json()['enabled'])
            self.assertEqual(self.client.get('/api/recommendations?user_id=known').status_code, 403)
            self.assertEqual(self.client.get('/api/recommendations/demo-users').status_code, 403)
        for query in ('limit=0', 'limit=51', 'page=0', 'page=1000001', 'page=abc', 'user_id=', 'user_id=a%00b', 'user_id=a%20b'):
            self.assertEqual(self.client.get('/api/recommendations?' + query).status_code, 422)

    def test_demo_users_pagination_and_validation(self):
        with patch.dict(os.environ, {"RECOMMENDATION_DEMO_ENABLED": "true"}), patch(
            'backend.app.recommendations.router.get_model'
        ) as loader:
            loader.return_value.user_indices = {f'USER{i:03}': i for i in range(73)}
            first = self.client.get('/api/recommendations/demo-users').json()
            self.assertEqual(len(first['users']), 50)
            self.assertEqual(first['next_offset'], 50)
            second = self.client.get('/api/recommendations/demo-users?offset=50').json()
            self.assertEqual(len(second['users']), 23)
            self.assertIsNone(second['next_offset'])
            self.assertFalse(set(first['users']) & set(second['users']))
            self.assertEqual(self.client.get('/api/recommendations/demo-users?offset=-1').status_code, 422)

    def test_model_failure_returns_generic_503(self):
        with patch.dict(os.environ, {"RECOMMENDATION_DEMO_ENABLED": "true"}), patch(
            'backend.app.recommendations.router.recommend', side_effect=service.ModelUnavailable('private path')
        ), self.assertLogs('backend.app.recommendations.router', level='ERROR'):
            response = self.client.get('/api/recommendations?user_id=known')
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()['detail'], 'Recommendation model unavailable')


@unittest.skipUnless(os.getenv('TEST_DATABASE_URL'), 'Set TEST_DATABASE_URL')
class RecommendationDatabaseTests(unittest.TestCase):
    def test_missing_catalog_items_backfill_without_losing_rank_and_guest_skips_model(self):
        import psycopg
        from psycopg.rows import dict_row
        with psycopg.connect(os.environ['TEST_DATABASE_URL'], row_factory=dict_row) as connection:
            connection.execute((Path(__file__).resolve().parents[2] / 'schema.sql').read_text().replace('CREATE TABLE IF NOT EXISTS', 'CREATE TEMP TABLE IF NOT EXISTS'))
            for parent_asin, category, count in [('B', 'Video Games', 1), ('D', 'Video Games', 10), ('E', 'Books', 100)]:
                connection.execute(
                    "INSERT INTO products (parent_asin,title,main_category,rating_number,average_rating,"
                    "categories,features,description,images,details) "
                    "VALUES (%s,%s,%s,%s,4.5,'[]','[]','[]','[]','{}')",
                    (parent_asin, parent_asin, category, count),
                )
            with patch.object(service, 'get_model') as loader:
                loader.return_value.rank.return_value = ['MISSING', 'B', 'C', 'D']
                result = service.recommend(connection, 'known', 2)
                self.assertEqual([p['parent_asin'] for p in result['items']], ['B', 'D'])
                self.assertEqual(result['strategy'], 'lightgcn')
                first = service.recommend(connection, 'known', 1)
                second = service.recommend(connection, 'known', 1, offset=1)
                self.assertEqual([p['parent_asin'] for p in first['items']], ['B'])
                self.assertEqual([p['parent_asin'] for p in second['items']], ['D'])
                self.assertTrue(first['has_more'])
                self.assertFalse(second['has_more'])
                self.assertEqual(service.recommend(connection, 'known', 1, offset=2)['items'], [])
                loader.reset_mock()
                result = service.recommend(connection, None, 2)
                loader.assert_not_called()
                self.assertEqual(result['items'], [])
                self.assertEqual(result['reason'], 'guest')
                loader.return_value.rank.return_value = None
                self.assertEqual(service.recommend(connection, 'new', 2)['reason'], 'unknown_user')
                loader.return_value.rank.return_value = []
                self.assertEqual(service.recommend(connection, 'known', 2)['items'], [])
            connection.rollback()

class NoFallbackTests(unittest.TestCase):
    def test_guest_and_unknown_profile_have_no_fallback(self):
        """Đầu vào: khách hoặc ID lạ. Đầu ra: danh sách rỗng, không truy vấn sản phẩm phổ biến."""
        for user in (None, 'new'):
            connection = Mock()
            with patch.object(service, 'get_model') as loader:
                loader.return_value.rank.return_value = None
                result = service.recommend(connection, user, 8)
                if user is None:
                    loader.assert_not_called()
            self.assertEqual(result['items'], [])
            self.assertIsNone(result['strategy'])
            self.assertFalse(result['has_more'])
            connection.execute.assert_not_called()
