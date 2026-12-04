import os
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.core.db import get_connection
from backend.app.products.catalog_groups import CatalogGroup
from backend.app.products.repository import list_products
from backend.app.home.service import home_feed


class HomeSelectionTests(unittest.TestCase):
    def test_home_uses_recommendations_without_filtering(self):
        """Đầu vào: item khác nhóm, điểm thấp, lặp ID. Đầu ra: giữ nguyên danh sách trả về."""
        items = [{'parent_asin': 'B'}, {'parent_asin': 'A'}, {'parent_asin': 'B'}]
        connection = Mock()
        with patch('backend.app.home.service.recommend') as recommend:
            recommend.return_value = {'items': items, 'reason': 'known_user'}
            feed = home_feed(connection, 'known')
            recommend.assert_called_once_with(connection, 'known', 8)
        self.assertEqual([s['id'] for s in feed['sections']], ['for-you'])
        self.assertEqual(feed['sections'][0]['items'], items)

    def test_guest_does_not_request_recommendations(self):
        """Đầu vào: khách. Đầu ra: không gọi khuyến nghị; frontend dùng catalog."""
        with patch('backend.app.home.service.recommend') as recommend:
            self.assertEqual(home_feed(Mock()), {'sections': [], 'reason': 'guest'})
            recommend.assert_not_called()

    def test_home_user_is_gated_and_invalid_group_rejected(self):
        app.dependency_overrides[get_connection] = lambda: None
        try:
            with patch.dict(os.environ, {'RECOMMENDATION_DEMO_ENABLED': 'false'}), TestClient(app) as client:
                self.assertEqual(client.get('/api/home?user_id=known').status_code, 403)
                self.assertEqual(client.get('/api/products?group=invalid').status_code, 422)
        finally:
            app.dependency_overrides.clear()


@unittest.skipUnless(os.getenv('TEST_DATABASE_URL'), 'Set TEST_DATABASE_URL')
class HomeDatabaseTests(unittest.TestCase):
    def setUp(self):
        self.connection = psycopg.connect(os.environ['TEST_DATABASE_URL'], row_factory=dict_row)
        self.addCleanup(self.connection.close)
        self.connection.execute((Path(__file__).resolve().parents[2] / 'schema.sql').read_text().replace('CREATE TABLE IF NOT EXISTS', 'CREATE TEMP TABLE IF NOT EXISTS'))
        self.paths = {
            'switch': ['Video Games', 'Nintendo Switch', 'Games'],
            'playstation': ['Video Games', 'PlayStation 5', 'Games'],
            'xbox': ['Video Games', 'Xbox One', 'Games'],
            'pc': ['Video Games', 'PC', 'Games'],
            'controllers': ['Video Games', 'PC', 'Accessories', 'Controllers'],
            'headsets': ['Video Games', 'PC', 'Accessories', 'Headsets'],
            'keyboard_mouse': ['Video Games', 'PC', 'Accessories', 'Gaming Mice'],
            'vr': ['Video Games', 'PC', 'Virtual Reality', 'Headsets'],
            'retro': ['Video Games', 'Legacy Systems', 'Nintendo Systems', 'Games'],
        }
        for group, categories in self.paths.items():
            for i in range(30):
                self.insert(f'{group}-{i:02}', categories, count=100 + i)
        self.insert('book', self.paths['switch'], main='Books')
        self.insert('no-image', self.paths['switch'], images=[])
        self.insert('low-rating', self.paths['switch'], rating=3.9)
        self.insert('few-reviews', self.paths['switch'], count=2, rating=5)
        self.insert('unclassified', [])
        self.insert('wrong-title', self.paths['switch'], title='A Blu-ray movie')
        self.connection.commit()

    def insert(self, parent_asin, categories, main='Computers', images=None, rating=4.5, count=100, title=None):
        self.connection.execute(
            "INSERT INTO products VALUES (%s,%s,NULL,%s,%s,%s,NULL,%s,'[]','[]',%s,'{}')",
            (parent_asin, title or parent_asin, main, rating, count, Jsonb(categories),
             Jsonb([{'large': 'https://example.com/product.jpg'}] if images is None else images)),
        )

    def test_category_catalog_includes_low_ratings_and_missing_images(self):
        classified = self.connection.execute('SELECT parent_asin, catalog_group AS g FROM products').fetchall()
        groups = {row['parent_asin']: row['g'] for row in classified}
        self.assertEqual(groups['vr-00'], 'vr')
        self.assertEqual(groups['pc-00'], 'pc')
        for parent_asin in ('book', 'wrong-title', 'unclassified'):
            self.assertIsNone(groups[parent_asin])
        self.connection.rollback()
        with patch('backend.app.recommendations.service.get_ranked_products') as model:
            feed = home_feed(self.connection)
            model.assert_not_called()
        self.assertEqual(feed['sections'], [])
        self.connection.rollback()
        rows, total = list_products(self.connection, group=CatalogGroup.switch, page_size=100)
        self.assertEqual(total, 33)
        self.assertTrue({'no-image', 'low-rating', 'few-reviews'} <= {row['parent_asin'] for row in rows})
        self.assertEqual([row['parent_asin'] for row in rows], sorted(row['parent_asin'] for row in rows))

    def test_personal_ranking_train_affinity_and_seen_exclusion(self):
        seen = ['pc-00', 'pc-01', 'keyboard_mouse-00', 'retro-00']
        ranking = ['book', 'few-reviews', 'no-image'] + [f'headsets-{i:02}' for i in range(12)]
        with patch('backend.app.recommendations.service.get_ranked_products') as loader:
            loader.return_value = ranking
            feed = home_feed(self.connection, 'known')
        self.assertEqual([s['id'] for s in feed['sections']], ['for-you'])
        self.assertEqual([p['parent_asin'] for p in feed['sections'][0]['items']], ranking[:8])
        ids = [p['parent_asin'] for s in feed['sections'] for p in s['items']]
        for section in feed['sections']:
            section_ids = [p['parent_asin'] for p in section['items']]
            self.assertEqual(len(section_ids), len(set(section_ids)))
        self.assertFalse(set(ids) & set(seen))

    def test_unknown_user_and_empty_catalog(self):
        with patch('backend.app.recommendations.service.get_ranked_products') as loader:
            loader.return_value = None
            self.assertEqual(home_feed(self.connection, 'unknown')['reason'], 'unknown_user')
        self.connection.rollback()
        self.connection.execute('DELETE FROM products')
        self.connection.commit()
        feed = home_feed(self.connection)
        self.assertEqual(feed['sections'], [])

    def test_schema_has_only_category_and_updates_it_from_metadata(self):
        """Đầu vào: schema mới và metadata đổi nhóm. Đầu ra: nhóm tự cập nhật, không có cột điểm chất lượng."""
        self.connection.execute("UPDATE products SET categories = %s WHERE parent_asin = 'switch-00'", (Jsonb(self.paths['pc']),))
        row = self.connection.execute("SELECT * FROM products WHERE parent_asin = 'switch-00'").fetchone()
        self.assertEqual(row['catalog_group'], 'pc')
        self.assertNotIn('quality_score', row)
        self.assertNotIn('home_eligible', row)
