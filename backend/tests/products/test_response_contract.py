"""Kiểm tra response HTTP từ bản ghi repository, không cần PostgreSQL."""
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.core.db import get_connection
from backend.app.recommendations.client import Ranking


@pytest.mark.parametrize('images', [[], [{'variant': 'MAIN', 'large': 'https://example.com/a.jpg'}]])
@pytest.mark.parametrize('strategy', ['lightgcn', 'sasrectext'])
def test_raw_images_work_for_catalog_detail_and_recommendations(images, strategy):
    """Đầu vào: bản ghi chỉ có images gốc. Đầu ra: ba API trả 200 và giữ nguyên ảnh."""
    row = dict(parent_asin='A', title='Game', store=None, main_category='Video Games',
               average_rating=4.5, rating_number=1, price=None, images=images,
               categories=[], features=[], description=[], details={})
    app.dependency_overrides[get_connection] = lambda: None
    with TestClient(app) as client, \
         patch('backend.app.products.repository.list_products', return_value=([row], 1)), \
         patch('backend.app.products.repository.get_product', return_value=row), \
         patch('backend.app.recommendations.router.recommendation_demo_enabled', return_value=True), \
         patch('backend.app.recommendations.service.get_ranking', return_value=Ranking(parent_asins=['A'], strategy=strategy)), \
         patch('backend.app.recommendations.repository.fetch_ranked', return_value=[row]):
        for path in ['/api/products', '/api/products/A', '/api/recommendations?user_id=known']:
            response = client.get(path)
            assert response.status_code == 200
            body = response.json()
            product = body['items'][0] if 'items' in body else body
            assert product['images'] == images
            assert 'image_url' not in product
            assert 'image_urls' not in product
            if path.startswith('/api/recommendations'):
                assert body['strategy'] == strategy


def test_known_user_with_no_results_is_successful():
    """Đầu vào: hồ sơ hợp lệ có ranking rỗng. Đầu ra: 200, không nhầm với ID không tồn tại."""
    app.dependency_overrides[get_connection] = lambda: None
    with TestClient(app) as client, \
         patch('backend.app.recommendations.router.recommendation_demo_enabled', return_value=True), \
         patch('backend.app.recommendations.service.get_ranking', return_value=Ranking(parent_asins=[])), \
         patch('backend.app.recommendations.repository.fetch_ranked', return_value=[]):
        response = client.get('/api/recommendations?user_id=known')
    assert response.status_code == 200
    assert response.json() == dict(items=[], strategy='lightgcn', reason='known_user', has_more=False)
