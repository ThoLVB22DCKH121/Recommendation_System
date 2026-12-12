import os
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.core.db import get_connection
from backend.app.recommendations import service
from backend.app.recommendations.client import ModelUnavailable


class RecommendationApiTests(unittest.TestCase):
    def setUp(self):
        app.dependency_overrides[get_connection] = lambda: None
        self.addCleanup(app.dependency_overrides.clear)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def test_validation_and_demo_disabled(self):
        with patch.dict(os.environ, {"RECOMMENDATION_DEMO_ENABLED": "false"}):
            self.assertEqual(self.client.get('/api/recommendations?user_id=known').status_code, 403)
        for query in ('user_id=known&limit=0', 'user_id=known&limit=51', 'user_id=known&page=0', 'user_id=known&page=1000001', 'user_id=known&page=abc', 'user_id=', 'user_id=a%00b', 'user_id=a%20b'):
            self.assertEqual(self.client.get('/api/recommendations?' + query).status_code, 422)

    def test_missing_user_is_rejected_without_calling_model(self):
        """Đầu vào: request thiếu user_id. Đầu ra: 422 và không gọi model."""
        with patch.object(service, 'get_ranked_products') as model:
            response = self.client.get('/api/recommendations')
        self.assertEqual(response.status_code, 422)
        model.assert_not_called()

    def test_unknown_user_returns_404(self):
        """Đầu vào: model trả None. Đầu ra: HTTP 404 thay vì lỗi cắt danh sách."""
        with patch('backend.app.recommendations.router.recommendation_demo_enabled', return_value=True), patch.object(service, 'get_ranked_products', return_value=None):
            response = self.client.get('/api/recommendations?user_id=unknown')
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()['detail'], 'Recommendation user not found')

    def test_model_failure_returns_generic_503(self):
        with patch.dict(os.environ, {"RECOMMENDATION_DEMO_ENABLED": "true"}), patch(
            'backend.app.recommendations.router.recommend', side_effect=ModelUnavailable('private path')
        ), self.assertLogs('backend.app.recommendations.router', level='ERROR'):
            response = self.client.get('/api/recommendations?user_id=known')
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()['detail'], 'Recommendation model unavailable')


@unittest.skipUnless(os.getenv('TEST_DATABASE_URL'), 'Set TEST_DATABASE_URL')
class RecommendationDatabaseTests(unittest.TestCase):
    def test_pagination_preserves_model_order(self):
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
                loader.return_value = []
                self.assertEqual(service.recommend(connection, 'known', 2)['items'], [])
            connection.rollback()

class NoFallbackTests(unittest.TestCase):
    def test_unknown_profile_does_not_query_catalog(self):
        """Đầu vào: ID không tồn tại. Đầu ra: UnknownUser, không truy vấn catalog."""
        connection = Mock()
        with patch.object(service, 'get_ranked_products', return_value=None):
            with self.assertRaises(service.UnknownUser):
                service.recommend(connection, 'new', 8)
        connection.execute.assert_not_called()


class ModelSelectionTests(unittest.TestCase):
    def test_selected_model_reaches_service_and_response(self):
        """Đầu vào: model ở query; đầu ra: chuyển đúng model và strategy, model lạ trả 422."""
        app.dependency_overrides[get_connection] = lambda: None
        self.addCleanup(app.dependency_overrides.clear)
        with TestClient(app) as client, patch('backend.app.recommendations.router.recommendation_demo_enabled', return_value=True), patch.object(service, 'get_ranked_products', return_value=['B', 'A']) as ranking, patch.object(service.repository, 'fetch_products_in_order', return_value=[]) as fetch:
            response = client.get('/api/recommendations?user_id=known&model=sasrectext&limit=1&page=2')
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()['strategy'], 'sasrectext')
            self.assertFalse(response.json()['has_more'])
            ranking.assert_called_once_with('known', 'sasrectext')
            fetch.assert_called_once_with(None, ['B', 'A'], 1, 1)
            ranking.reset_mock()
            response = client.get('/api/recommendations?user_id=known&model=gru4rec&limit=1&page=2')
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()['strategy'], 'gru4rec')
            ranking.assert_called_once_with('known', 'gru4rec')
            self.assertEqual(client.get('/api/recommendations?user_id=known&model=invalid').status_code, 422)
