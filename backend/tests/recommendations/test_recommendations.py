import os
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.core.db import get_connection
from backend.app.recommendations import service


class RecommendationApiTests(unittest.TestCase):
    def setUp(self):
        app.dependency_overrides[get_connection] = lambda: None
        self.addCleanup(app.dependency_overrides.clear)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def test_validation_and_demo_disabled(self):
        with patch.dict(os.environ, {"RECOMMENDATION_DEMO_ENABLED": "false"}):
            self.assertEqual(self.client.get('/api/recommendations?user_id=known').status_code, 403)
        for query in ('limit=0', 'limit=51', 'page=0', 'page=1000001', 'page=abc', 'user_id=', 'user_id=a%00b', 'user_id=a%20b'):
            self.assertEqual(self.client.get('/api/recommendations?' + query).status_code, 422)

    def test_model_failure_returns_generic_503(self):
        with patch.dict(os.environ, {"RECOMMENDATION_DEMO_ENABLED": "true"}), patch(
            'backend.app.recommendations.router.recommend', side_effect=service.ModelUnavailable('private path')
        ), self.assertLogs('backend.app.recommendations.router', level='ERROR'):
            response = self.client.get('/api/recommendations?user_id=known')
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()['detail'], 'Recommendation model unavailable')


@unittest.skipUnless(os.getenv('TEST_DATABASE_URL'), 'Set TEST_DATABASE_URL')
class RecommendationDatabaseTests(unittest.TestCase):
    def test_pagination_preserves_model_order_and_guest_skips_model(self):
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
            with patch.object(service, 'get_ranked_products') as loader:
                loader.return_value = ['D', 'B']
                result = service.recommend(connection, 'known', 2)
                self.assertEqual([p['parent_asin'] for p in result['items']], ['D', 'B'])
                self.assertEqual(result['strategy'], 'lightgcn')
                first = service.recommend(connection, 'known', 1)
                second = service.recommend(connection, 'known', 1, offset=1)
                self.assertEqual([p['parent_asin'] for p in first['items']], ['D'])
                self.assertEqual([p['parent_asin'] for p in second['items']], ['B'])
                self.assertTrue(first['has_more'])
                self.assertFalse(second['has_more'])
                self.assertEqual(service.recommend(connection, 'known', 1, offset=2)['items'], [])
                loader.reset_mock()
                loader.return_value = None
                result = service.recommend(connection, None, 2)
                loader.assert_called_once_with(None)
                self.assertEqual(result['items'], [])
                self.assertEqual(result['reason'], 'guest')
                loader.return_value = None
                self.assertEqual(service.recommend(connection, 'new', 2)['reason'], 'unknown_user')
                loader.return_value = []
                self.assertEqual(service.recommend(connection, 'known', 2)['items'], [])
            connection.rollback()

class NoFallbackTests(unittest.TestCase):
    def test_guest_and_unknown_profile_have_no_fallback(self):
        """Đầu vào: khách hoặc ID lạ. Đầu ra: danh sách rỗng, không truy vấn sản phẩm phổ biến."""
        for user in (None, 'new'):
            connection = Mock()
            with patch.object(service, 'get_ranked_products') as loader:
                loader.return_value = None
                result = service.recommend(connection, user, 8)
                if user is None:
                    loader.assert_called_once_with(None)
            self.assertEqual(result['items'], [])
            self.assertIsNone(result['strategy'])
            self.assertFalse(result['has_more'])
            connection.execute.assert_not_called()
