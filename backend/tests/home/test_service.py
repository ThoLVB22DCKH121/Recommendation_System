import os
from collections import Counter
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.migrate_catalog import migrate_catalog
from backend.app.core.db import get_connection
from backend.app.products.catalog_groups import GROUP_SQL, CatalogGroup
from backend.app.products.repository import list_products
from backend.app.home.service import home_feed
from backend.app.home.sections import choose_groups


class HomeSelectionTests(unittest.TestCase):
    def test_same_game_can_appear_in_banner_personal_and_category_rows(self):
        """Kiểm tra các vùng chọn item độc lập.

        Đầu vào: một game hợp lệ đứng đầu xếp hạng mô hình và chất lượng.
        Đầu ra: cùng game xuất hiện ở banner, hàng cá nhân và hàng Switch.
        """
        connection = Mock()
        connection.execute.return_value.fetchall.return_value = [{
            'parent_asin': 'game', 'title': 'Game', 'images': [],
            'catalog_group': 'switch', 'quality_score': 4.8,
            'rating_number': 100, 'model_position': 1,
        }]
        with patch('backend.app.home.service.get_model') as loader:
            loader.return_value.rank.return_value = ['game']
            loader.return_value.seen_asins.return_value = []
            feed = home_feed(connection, 'known')
        self.assertEqual(feed['featured'][0]['parent_asin'], 'game')
        self.assertEqual([s['id'] for s in feed['sections']], ['for-you', 'switch'])
        self.assertTrue(all(s['items'][0]['parent_asin'] == 'game' for s in feed['sections']))

    def test_affinity_and_discovery_slots_are_bounded(self):
        groups = {'switch', 'playstation', 'xbox', 'pc', 'controllers', 'headsets', 'keyboard_mouse', 'vr', 'retro'}
        self.assertEqual(choose_groups(Counter(pc=4, keyboard_mouse=3, retro=2), groups, True),
                         ['pc', 'controllers', 'keyboard_mouse', 'retro'])
        self.assertEqual(len(choose_groups(Counter(), groups, False)), 5)
        self.assertEqual(choose_groups(Counter(), {'headsets'}, True), ['headsets'])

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
        self.connection.execute((Path(__file__).resolve().parents[2] / 'schema.sql').read_text().replace('CREATE TABLE IF NOT EXISTS products', 'CREATE TEMP TABLE products'))
        migrate_catalog(self.connection)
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

    def insert(self, asin, categories, main='Computers', images=None, rating=4.5, count=100, title=None):
        self.connection.execute(
            "INSERT INTO products VALUES (%s,%s,NULL,%s,%s,%s,NULL,%s,'[]','[]',%s,'{}')",
            (asin, title or asin, main, rating, count, Jsonb(categories),
             Jsonb([{'large': 'https://example.com/product.jpg'}] if images is None else images)),
        )

    def test_taxonomy_quality_independent_feed_and_group_links(self):
        classified = self.connection.execute(f'SELECT parent_asin, {GROUP_SQL} AS g FROM products').fetchall()
        groups = {row['parent_asin']: row['g'] for row in classified}
        self.assertEqual(groups['vr-00'], 'vr')
        self.assertEqual(groups['pc-00'], 'pc')
        for asin in ('book', 'wrong-title', 'unclassified'):
            self.assertIsNone(groups[asin])
        self.connection.rollback()
        with patch('backend.app.home.service.get_model') as model:
            feed = home_feed(self.connection)
            model.assert_not_called()
        cards = feed['featured'] + [p for s in feed['sections'] for p in s['items']]
        ids = [p['parent_asin'] for p in cards]
        self.assertLess(len(set(ids)), len(ids))
        self.assertEqual(len(feed['sections']), 5)
        self.assertTrue(all(len(s['items']) == 8 for s in feed['sections']))
        self.assertFalse(set(ids) & {'book', 'no-image', 'low-rating', 'few-reviews', 'unclassified', 'wrong-title'})
        self.connection.rollback()
        rows, total = list_products(self.connection, group=CatalogGroup.switch, page_size=100)
        self.assertEqual(total, 30)
        self.assertTrue(all(row['parent_asin'].startswith('switch-') for row in rows))
        self.assertEqual(rows[0]['parent_asin'], 'switch-29')

    def test_personal_ranking_train_affinity_and_seen_exclusion(self):
        seen = ['pc-00', 'pc-01', 'keyboard_mouse-00', 'retro-00']
        ranking = ['book', 'few-reviews', 'no-image'] + [f'headsets-{i:02}' for i in range(12)]
        with patch('backend.app.home.service.get_model') as loader:
            loader.return_value.rank.return_value = ranking
            loader.return_value.seen_asins.return_value = seen
            feed = home_feed(self.connection, 'known')
        self.assertEqual([s['id'] for s in feed['sections']], ['for-you', 'pc', 'controllers', 'keyboard_mouse', 'retro'])
        self.assertEqual([p['parent_asin'] for p in feed['sections'][0]['items']], [f'headsets-{i:02}' for i in range(8)])
        ids = [p['parent_asin'] for p in feed['featured']] + [p['parent_asin'] for s in feed['sections'] for p in s['items']]
        for section in feed['sections']:
            section_ids = [p['parent_asin'] for p in section['items']]
            self.assertEqual(len(section_ids), len(set(section_ids)))
        self.assertFalse(set(ids) & set(seen))

    def test_unknown_user_and_empty_catalog(self):
        with patch('backend.app.home.service.get_model') as loader:
            loader.return_value.rank.return_value = None
            loader.return_value.seen_asins.return_value = []
            self.assertEqual(home_feed(self.connection, 'unknown')['reason'], 'unknown_user')
        self.connection.rollback()
        self.connection.execute('DELETE FROM products')
        self.connection.commit()
        feed = home_feed(self.connection)
        self.assertEqual(feed['featured'], [])
        self.assertEqual(feed['sections'], [])

    def test_generated_fields_follow_metadata_updates_and_migration_is_repeatable(self):
        """Đầu vào: sửa nhóm, số đánh giá và ảnh của item. Đầu ra: cột tính sẵn tự đổi, migration chạy lại an toàn."""
        self.connection.execute("UPDATE products SET categories = %s, rating_number = 999 WHERE parent_asin = 'switch-00'",
                                (Jsonb(self.paths['pc']),))
        row = self.connection.execute("SELECT catalog_group, quality_score, home_eligible FROM products WHERE parent_asin = 'switch-00'").fetchone()
        self.assertEqual(row['catalog_group'], 'pc')
        self.assertTrue(row['home_eligible'])
        self.assertAlmostEqual(float(row['quality_score']), (4.5 * 999 + 400) / 1099)
        self.connection.execute("UPDATE products SET images = '[]' WHERE parent_asin = 'switch-00'")
        self.assertFalse(self.connection.execute("SELECT home_eligible FROM products WHERE parent_asin = 'switch-00'").fetchone()['home_eligible'])
        self.connection.commit()
        migrate_catalog(self.connection)
        self.connection.commit()
        with patch('backend.app.home.service.get_model') as loader:
            home_feed(self.connection)
            loader.assert_not_called()

    def test_banner_only_top_games_even_when_model_prefers_other_items(self):
        """Kiểm tra banner xếp game theo chất lượng, không lấy phụ kiện hay ép đa hệ máy.

        Đầu vào: catalog giả lập có phụ kiện điểm cao và game ngoài top 24 của mô hình.
        Đầu ra: ba game tốt nhất cùng hệ Switch vẫn xuất hiện đúng thứ tự.
        """
        for i in range(3):
            self.insert(f'top-game-{i}', self.paths['switch'], rating=4.9, count=1000 + i)
        self.insert('top-accessory', self.paths['controllers'], rating=5, count=10000)
        self.connection.commit()
        ranking = [f'switch-{i:02}' for i in range(30)] + ['top-game-0', 'top-game-1', 'top-game-2']
        with patch('backend.app.home.service.get_model') as loader:
            loader.return_value.rank.return_value = ranking
            loader.return_value.seen_asins.return_value = []
            feed = home_feed(self.connection, 'known')
        self.assertEqual([p['parent_asin'] for p in feed['featured']],
                         ['top-game-2', 'top-game-1', 'top-game-0'])
