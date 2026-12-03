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
from backend.app.products.catalog_groups import GROUP_TITLES, CatalogGroup
from backend.app.products.repository import list_products
from backend.app.home.service import home_feed


class HomeSelectionTests(unittest.TestCase):
    def test_same_game_can_appear_in_personal_and_category_rows(self):
        """Kiểm tra các vùng chọn item độc lập.

        Đầu vào: một game hợp lệ đứng đầu xếp hạng mô hình và chất lượng.
        Đầu ra: cùng game xuất hiện ở hàng cá nhân và hàng Switch.
        """
        connection = Mock()
        connection.execute.return_value.fetchall.return_value = [{
            'parent_asin': 'game', 'title': 'Game', 'images': [],
            'catalog_group': 'switch',
            'rating_number': 100, 'model_position': 1,
        }]
        with patch('backend.app.home.service.get_model') as loader:
            loader.return_value.rank.return_value = ['game']
            loader.return_value.seen_parent_asins.return_value = []
            feed = home_feed(connection, 'known')
        self.assertNotIn('featured', feed)
        self.assertEqual([s['id'] for s in feed['sections']], ['for-you', 'switch'])
        self.assertTrue(all(s['items'][0]['parent_asin'] == 'game' for s in feed['sections']))

    def test_all_categories_have_rows_for_guests_and_known_users(self):
        """Đầu vào: chín nhóm có sản phẩm. Đầu ra: hồ sơ demo có đủ hàng; khách nhận danh sách rỗng."""
        rows = [
            {'parent_asin': key, 'title': key, 'images': [], 'catalog_group': key,
              'rating_number': 100, 'model_position': position}
            for position, key in enumerate(GROUP_TITLES, 1)
        ]
        for user in (None, 'known'):
            with self.subTest(user=user), patch('backend.app.home.service.repository') as repo, patch('backend.app.home.service.get_model') as loader:
                repo.fetch_candidates.return_value = rows
                loader.return_value.rank.return_value = list(GROUP_TITLES)
                loader.return_value.seen_parent_asins.return_value = []
                feed = home_feed(Mock(), user)
            expected = ['for-you', *GROUP_TITLES] if user else []
            self.assertEqual([section['id'] for section in feed['sections']], expected)
            self.assertTrue(all(section['items'] for section in feed['sections']))

    def test_home_user_is_gated_and_invalid_group_rejected(self):
        app.dependency_overrides[get_connection] = lambda: None
        try:
            with patch.dict(os.environ, {'RECOMMENDATION_DEMO_ENABLED': 'false'}), TestClient(app) as client:
                self.assertEqual(client.get('/api/recommendations/home?user_id=known').status_code, 403)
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
        with patch('backend.app.home.service.get_model') as model:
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
        with patch('backend.app.home.service.get_model') as loader:
            loader.return_value.rank.return_value = ranking
            loader.return_value.seen_parent_asins.return_value = seen
            feed = home_feed(self.connection, 'known')
        self.assertEqual([s['id'] for s in feed['sections']], ['for-you', 'switch', 'headsets'])
        self.assertEqual([p['parent_asin'] for p in feed['sections'][0]['items']], ranking[:8])
        ids = [p['parent_asin'] for s in feed['sections'] for p in s['items']]
        for section in feed['sections']:
            section_ids = [p['parent_asin'] for p in section['items']]
            self.assertEqual(len(section_ids), len(set(section_ids)))
        self.assertFalse(set(ids) & set(seen))

    def test_unknown_user_and_empty_catalog(self):
        with patch('backend.app.home.service.get_model') as loader:
            loader.return_value.rank.return_value = None
            loader.return_value.seen_parent_asins.return_value = []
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
